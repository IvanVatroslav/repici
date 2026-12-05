"""Storing a visitor's flag, and what a moderator does with flags.

The rules are in flags/decision.py; why they are these, in docs/DECISIONS.md.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext as _

from core import ratelimit
from messaging.services import close_for_hidden_reports
from reports import home_count, photo_names
from reports import services as report_services
from reports.models import NOT_PUBLIC_STATUSES, Report, Status
from reports.retention import ended_before

from . import screening
from .decision import restored_status, should_hide
from .models import SITE_REASONS, FlagStatus, Reason, ReportFlag
from .network import network_key

# FLAG_HOLDS_PER_HOUR counts the reports flags took down within this window.
HOLDS_WINDOW_SECONDS = 3600
HOLDS_WINDOW = timedelta(seconds=HOLDS_WINDOW_SECONDS)

logger = logging.getLogger(__name__)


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
    visitors_open = flags.filter(status=FlagStatus.OPEN).exclude(reason__in=SITE_REASONS)
    open_keys = visitors_open.values_list("network_key", flat=True)
    cleared = flags.filter(status=FlagStatus.DISMISSED).exists()
    if not should_hide(open_keys, cleared, settings.FLAGS_TO_HIDE):
        return
    if _visitor_holds_last_hour() >= settings.FLAG_HOLDS_PER_HOUR:
        _log_ceiling_reached()
        return
    report_services.put_in_review(report)


def _visitor_holds_last_hour() -> int:
    """How many reports visitors' flags have sent to "being checked" in the
    last hour and no moderator has decided yet: read from the reports
    themselves (status and ``taken_down_at``), so every process counts the
    same. Reports the site holds itself (an open flag of its own) are left
    out."""
    since = timezone.now() - HOLDS_WINDOW
    held_by_site_flag = ReportFlag.objects.filter(
        report=OuterRef("pk"), status=FlagStatus.OPEN, reason__in=SITE_REASONS
    )
    return (
        Report.objects.filter(status=Status.REVIEW, taken_down_at__gte=since)
        .exclude(Exists(held_by_site_flag))
        .count()
    )


def _log_ceiling_reached() -> None:
    # Once per window, through the shared counters, not once per flag.
    if ratelimit.is_limited("flag-ceiling-log", "site", 1, HOLDS_WINDOW_SECONDS):
        return
    ratelimit.record("flag-ceiling-log", "site", HOLDS_WINDOW_SECONDS)
    logger.error(
        "Visitors' flags have taken %s reports off public pages within the last hour "
        "(FLAG_HOLDS_PER_HOUR): further flags are stored and listed for moderators but "
        "hide nothing until the hour has passed. Look at the flags in the admin.",
        settings.FLAG_HOLDS_PER_HOUR,
    )


def hold_for_review(report: Report, reason: str, note: str = "") -> bool:
    """The site's own flag (flags/screening.py): store it and take a public
    report off public pages until a moderator decides, like visitors' flags.
    Returns whether a flag was stored.

    Nothing happens when a moderator has already kept the report for this
    reason (a dismissed flag with it), when one is still open, or when the
    report is hidden. ``report.status`` is brought up to date.
    """
    with transaction.atomic():
        locked = Report.objects.select_for_update().filter(pk=report.pk).first()
        if locked is None or locked.status == Status.HIDDEN:
            return False
        same = ReportFlag.objects.filter(report=locked, reason=reason)
        if same.filter(status__in=[FlagStatus.OPEN, FlagStatus.DISMISSED]).exists():
            return False
        ReportFlag.objects.create(report=locked, reason=reason, note=note)
        if locked.is_public:
            # Tells the owner too, at a confirmed address only: at posting
            # it is not confirmed yet, so only the manage page says it.
            report_services.put_in_review(locked)
    report.status = locked.status
    report.taken_down_at = locked.taken_down_at
    return True


def hold_reactivated(report: Report) -> bool:
    """Its poster has just made ``report`` active again (reports.services,
    on the row it locked): if it ever met a flag, in any state, the site's
    or visitors', it goes back to "being checked" with a flag of the site's
    own, so a moderator decides again. Returns whether it was held.

    Every reactivation holds again, even one a moderator kept before: the
    check that kept an ended report never saw it active again."""
    if not ReportFlag.objects.filter(report=report).exists():
        return False
    ReportFlag.objects.create(report=report, reason=Reason.REACTIVATED)
    report_services.put_in_review(report)
    return True


def screen_photos(report: Report, hashes: list[tuple[str, str]]) -> None:
    """Hold a report whose new photos, given as (sha256, phash), are already
    on another active report. Only new photos: a report kept by a moderator
    must not hold the original when its owner changes something."""
    twin = screening.photo_twin(report, hashes)
    if twin is not None:
        note = _("The same photo as in report %(id)s.") % {"id": twin.public_id}
        hold_for_review(report, Reason.SAME_PHOTO, note)


def screen_text(report: Report) -> None:
    """Hold a found or spotted report whose public text asks for money or a code."""
    if screening.text_asks_for_money(report.report_type, screening.public_texts(report)):
        hold_for_review(report, Reason.ASKS_MONEY)


def held_by_site(report: Report) -> bool:
    """Whether the site's own open flag keeps the report off public pages, so
    its poster is told it is being checked without the visitors' wording."""
    return ReportFlag.objects.filter(
        report=report, status=FlagStatus.OPEN, reason__in=SITE_REASONS
    ).exists()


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
        locked = _locked(_ids(reports))
        _decide([r.pk for r in locked], [FlagStatus.OPEN, FlagStatus.UPHELD], FlagStatus.DISMISSED)
        for report in locked:
            if report.status in NOT_PUBLIC_STATUSES:
                report.status = restored_status(report.resolved_at)
                report.save(update_fields=["status", "updated_at"])
                report_services.tell_owner(report.pk, report_services.KEPT)
                restored += 1
        home_count.settle([r.pk for r in locked])
    return restored


def hide_reports(reports) -> int:
    """A moderator's "this must go": hide these reports, mark their open
    flags as accepted and close their conversations as closed by a
    moderator. Returns how many reports were hidden. The owners of reports
    that were not hidden before are told."""
    with transaction.atomic():
        # Locked like every status change (reports.services.change_status):
        # an owner's button pressed meanwhile waits, then finds it hidden.
        locked = _locked(_ids(reports))
        ids = [report.pk for report in locked]
        newly_hidden = [report.pk for report in locked if report.status != Status.HIDDEN]
        _decide(ids, [FlagStatus.OPEN], FlagStatus.UPHELD)
        now = timezone.now()
        hidden = Report.objects.filter(pk__in=ids).update(
            status=Status.HIDDEN,
            updated_at=now,
            hidden_at=now,
            # A report already being checked keeps the day it went off public pages.
            taken_down_at=Coalesce("taken_down_at", Value(now)),
        )
        close_for_hidden_reports(ids)
        home_count.settle(ids)
        for report_id in newly_hidden:
            report_services.tell_owner(report_id, report_services.HIDDEN)
        # Addresses handed out before stop working, once this is committed.
        photo_names.renew_after_commit(newly_hidden)
        return hidden


def _ids(reports) -> list[int]:
    return [report.pk for report in reports]


def _locked(ids: list[int]) -> list[Report]:
    """These reports read afresh and locked, in one order so that two
    moderators' actions over the same reports cannot deadlock."""
    return list(Report.objects.select_for_update().filter(pk__in=ids).order_by("pk"))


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
        checked = ended.filter(status=Status.REVIEW)
        checked_ids = list(checked.values_list("pk", flat=True))
        photo_names.renew_after_commit(checked_ids)
        checked.update(status=Status.HIDDEN, updated_at=now, hidden_at=now)
        home_count.settle(checked_ids)
        deleted, _ = ReportFlag.objects.filter(report__in=ended.values("pk")).delete()
    return deleted
