"""Storing a visitor's flag, and what a moderator does with flags.

The rules are in flags/decision.py; why they are these, in docs/DECISIONS.md.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from core import ratelimit
from messaging.services import close_for_hidden_reports
from reports import services as report_services
from reports.models import NOT_PUBLIC_STATUSES, Report, Status
from reports.retention import ended_before

from .decision import restored_status, should_hide
from .models import FlagStatus, ReportFlag
from .network import network_key


class TooManyFlags(Exception):
    """This network has used up its flags for the day."""


def submit(report: Report, reason: str, note: str, ip: str) -> None:
    """Store one flag and take the report off public pages if that is due.

    A second flag on the same report from the same network within a day
    does nothing and raises nothing, so the answer never says whether the
    report was flagged before.
    """
    network = network_key(ip)
    window = settings.FLAG_WINDOW
    if ratelimit.is_limited("flag-ip", network, settings.FLAG_IP_LIMIT, window):
        raise TooManyFlags
    pair = f"{network}:{report.pk}"
    if ratelimit.is_limited("flag-report", pair, 1, window):
        return
    ratelimit.record("flag-ip", network, window)
    ratelimit.record("flag-report", pair, window)
    with transaction.atomic():
        # Locked, so two flags at once cannot both miss the threshold.
        locked = Report.objects.select_for_update().filter(pk=report.pk).first()
        if locked is None:
            return
        flags = ReportFlag.objects.filter(report=locked)
        if flags.filter(status=FlagStatus.OPEN, network_key=network).exists():
            return
        ReportFlag.objects.create(report=locked, reason=reason, note=note, network_key=network)
        _hide_if_due(locked)


def _hide_if_due(report: Report) -> None:
    if not report.is_public:
        return
    flags = ReportFlag.objects.filter(report=report)
    open_keys = flags.filter(status=FlagStatus.OPEN).values_list("network_key", flat=True)
    cleared = flags.filter(status=FlagStatus.DISMISSED).exists()
    if should_hide(open_keys, cleared, settings.FLAGS_TO_HIDE):
        report_services.put_in_review(report)


def _decide(report_ids: list[int], from_statuses: list[str], to_status: str) -> None:
    # The network key is only needed to count open flags; a decided flag drops it.
    ReportFlag.objects.filter(report_id__in=report_ids, status__in=from_statuses).update(
        status=to_status, decided_at=timezone.now(), network_key=""
    )


def keep_reports(reports) -> int:
    """A moderator's "nothing wrong here": dismiss every flag on these
    reports and put the ones that were off public pages back. Returns how
    many reports were put back; their owners are told.

    The dismissed flags stay as the mark that a moderator has cleared the
    report, so later flags no longer hide it by themselves.
    """
    restored = 0
    with transaction.atomic():
        locked = list(Report.objects.select_for_update().filter(pk__in=_ids(reports)))
        _decide([r.pk for r in locked], [FlagStatus.OPEN, FlagStatus.UPHELD], FlagStatus.DISMISSED)
        for report in locked:
            if report.status in NOT_PUBLIC_STATUSES:
                report.status = restored_status(report.resolved_at)
                report.save(update_fields=["status", "updated_at"])
                report_services.tell_owner(report.pk, report_services.KEPT)
                restored += 1
    return restored


def hide_reports(reports) -> int:
    """A moderator's "this must go": hide these reports, mark their open
    flags as accepted and close their conversations as closed by a
    moderator. Returns how many reports were hidden. The owners of reports
    that were not hidden before are told."""
    with transaction.atomic():
        ids = _ids(reports)
        newly_hidden = list(
            Report.objects.filter(pk__in=ids)
            .exclude(status=Status.HIDDEN)
            .values_list("pk", flat=True)
        )
        _decide(ids, [FlagStatus.OPEN], FlagStatus.UPHELD)
        now = timezone.now()
        hidden = Report.objects.filter(pk__in=ids).update(
            status=Status.HIDDEN,
            updated_at=now,
            # A report already being checked keeps the day it went off public pages.
            taken_down_at=Coalesce("taken_down_at", Value(now)),
        )
        close_for_hidden_reports(ids)
        for report_id in newly_hidden:
            report_services.tell_owner(report_id, report_services.HIDDEN)
        return hidden


def _ids(reports) -> list[int]:
    return [report.pk for report in reports]


def purge_old_flags(now=None) -> int:
    """Delete flags FLAG_RETENTION_DAYS after their report ended
    (reports/retention.py), whatever its status. Deleting a report deletes
    its flags at once (the foreign key).

    A report still being checked then becomes hidden: the moderators' list
    is a list of flags, so without them nobody would ever find it again, and
    nobody decided that it may go back on public pages.
    """
    now = now or timezone.now()
    cutoff = now - timedelta(days=settings.FLAG_RETENTION_DAYS)
    ended = Report.objects.filter(ended_before(cutoff))
    with transaction.atomic():
        ended.filter(status=Status.REVIEW).update(status=Status.HIDDEN, updated_at=now)
        deleted, _ = ReportFlag.objects.filter(report__in=ended.values("pk")).delete()
    return deleted
