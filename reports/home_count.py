"""How many pets their owners reported as home: the about and home pages.

All the site knows is that the person who posted a report ended it with
"Kod kuće je". A report counts while it is a lost or found report, resolved
as home, by a poster whose address is confirmed, and moderation never hid
it. ``settle`` keeps the tally in step after anything that can change one
of those: every status change through ``reports.services.change_status``,
``put_in_review``, the moderator's keep and hide, the flags' clean-up, a
save in the admin and the poster's confirmation.

The tally is one row per month with a number in it (``HomeTally``), so it
survives the reports that retention deletes; the report's own
``home_counted_in`` names the month it was added to, so a report counts
once and leaves that month's number when it stops counting.
"""

from datetime import date, datetime

from django.conf import settings
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from contacts.models import PosterContact

from .models import HomeTally, Outcome, Report, ReportType, Status

HOME_TYPES = (ReportType.LOST, ReportType.FOUND)


def counts_as_home(
    *,
    report_type: str,
    status: str,
    outcome: str,
    hidden_at: datetime | None,
    address_confirmed: bool,
) -> bool:
    """Whether a report with these values belongs in the count."""
    return (
        report_type in HOME_TYPES
        and status == Status.RESOLVED
        and outcome == Outcome.HOME
        and hidden_at is None
        and address_confirmed
    )


def month_of(day: date) -> date:
    """The tally row a day belongs to: the first of its month."""
    return day.replace(day=1)


def shown(total: int, shown_from: int) -> int | None:
    """The number to print, or None while it is too small to say much."""
    return total if total >= shown_from else None


def shown_total() -> int | None:
    total = HomeTally.objects.aggregate(total=Sum("count"))["total"] or 0
    return shown(total, settings.HOME_COUNT_SHOWN_FROM)


def _add(report_id: int) -> None:
    month = month_of(timezone.localdate())
    tally, _created = HomeTally.objects.get_or_create(month=month)
    HomeTally.objects.filter(pk=tally.pk).update(count=F("count") + 1)
    Report.objects.filter(pk=report_id).update(home_counted_in=month)


def _take_out(report_id: int, month: date) -> None:
    taken = HomeTally.objects.filter(month=month, count__gt=0).update(count=F("count") - 1)
    if not taken:
        raise RuntimeError(
            f"Report {report_id} was counted as home in {month:%Y-%m}, "
            "but that month's tally has nothing to take it from"
        )
    Report.objects.filter(pk=report_id).update(home_counted_in=None)


def settle(report_ids: list[int]) -> None:
    """Add or take out these reports so the tally matches the rule, on their
    rows read afresh and locked."""
    with transaction.atomic():
        rows = list(
            Report.objects.select_for_update()
            .filter(pk__in=report_ids)
            .order_by("pk")
            .only("report_type", "status", "outcome", "hidden_at", "home_counted_in")
        )
        confirmed = set(
            PosterContact.objects.filter(
                report_id__in=report_ids, email_confirmed_at__isnull=False
            ).values_list("report_id", flat=True)
        )
        for report in rows:
            belongs = counts_as_home(
                report_type=report.report_type,
                status=report.status,
                outcome=report.outcome,
                hidden_at=report.hidden_at,
                # Retention deletes the contact record of an ended report;
                # one counted with a confirmed address stays confirmed.
                address_confirmed=report.pk in confirmed or report.home_counted_in is not None,
            )
            if belongs and report.home_counted_in is None:
                _add(report.pk)
            elif not belongs and report.home_counted_in is not None:
                _take_out(report.pk, report.home_counted_in)
