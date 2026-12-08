"""Background tasks for reports (registered with the Postgres job queue)."""

import logging
from itertools import islice

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.urls import reverse

from adapters import vision
from adapters.email import Email, send_in_language
from contacts import recipients
from contacts.models import PosterContact
from core.dates import SECONDS_PER_HOUR
from core.links import absolute
from jobs.queue import periodic, task
from messaging import advice
from messaging import services as messaging_services
from messaging.models import Role

from . import matching, nudges, services
from .models import Report, ReportType, Status
from .ownership import owner_url
from .search_plan import nudge_steps
from .services import expire_due_reports

logger = logging.getLogger(__name__)

# At most this many report links and this many conversation links in one
# "send me my links" email.
LINKS_PER_EMAIL = 20


@task("reports.send_owner_link")
def send_owner_link(report_id: int, reason: str = "created") -> None:
    contact = PosterContact.objects.select_related("report").filter(report_id=report_id).first()
    if contact is None:
        return  # report deleted in the meantime
    report = contact.report
    token = contact.rotate_token()
    send_in_language(
        report.language,
        lambda: Email(
            contact.email,
            "emails/owner_link_subject.txt",
            "emails/owner_link.txt",
            {
                "reason": reason,
                "report": report,
                "manage_url": absolute(owner_url("manage", report.public_id, token)),
                "public_url": absolute(reverse("reports:detail", args=[report.public_id])),
                "expiry_days": settings.REPORT_EXPIRY_DAYS,
                # A finder or a person who saw an animal is never told "never pay".
                "safety": advice.safety_lines(Role.POSTER, report.kind),
            },
        ),
    )


@task("reports.send_owner_links_for_email")
def send_owner_links_for_email(email: str, language: str) -> None:
    """ "Send me my links": fresh links to every report posted with ``email``
    and to every open conversation in which it is a confirmed participant,
    in ``language``, the language of the page the form was sent from.

    Every link is a new token, so the links in older emails stop working
    (the email says so). Nothing is sent to an address with neither; the
    page answers the same either way. Each stored address gets one email
    with only its own links (contacts/recipients.py): the database's
    case-insensitive match is only a first net.
    """
    candidates = (
        PosterContact.objects.select_related("report")
        .filter(email__iexact=email.strip())
        .order_by("-report__created_at")
    )
    contacts = islice(
        (c for c in candidates.iterator() if recipients.is_typed_address(email, c.email)),
        LINKS_PER_EMAIL,
    )
    participants = messaging_services.confirmed_open_conversations(email, LINKS_PER_EMAIL)
    rows = [(c.email, c) for c in contacts] + [(p.address, p) for p in participants]
    for recipient in recipients.split_by_recipient(email, rows):
        _send_links(recipient, language)


def _send_links(recipient: recipients.Recipient, language: str) -> None:
    tokens = []
    for row in recipient.rows:
        tokens.append((row, row.rotate_token()))
        if isinstance(row, PosterContact):
            # Older reminder links stop working too, like the older manage links (nudges.py).
            Report.objects.filter(pk=row.report_id).update(
                reminder_links_run=F("reminder_links_run") + 1
            )

    def compose() -> Email:
        links = [
            {
                "report": row.report,
                "manage_url": absolute(owner_url("manage", row.report.public_id, token)),
            }
            for row, token in tokens
            if isinstance(row, PosterContact)
        ]
        conversations = [
            {
                "title": row.conversation.report.title,
                "is_own_report": row.role == Role.POSTER,
                "url": absolute(
                    reverse("messaging:thread_token", args=[row.conversation.public_id, token])
                ),
            }
            for row, token in tokens
            if not isinstance(row, PosterContact)
        ]
        return Email(
            recipient.address,
            "emails/owner_links_subject.txt",
            "emails/owner_links.txt",
            {"links": links, "conversations": conversations},
        )

    send_in_language(language, compose)


@task("reports.send_moderation_notice")
def send_moderation_notice(report_id: int, notice: str) -> None:
    """Tell the owner that their report is being checked, was hidden or was
    kept (reports/services.py, ``tell_owner``).

    Only to a confirmed address: an unconfirmed one may belong to somebody
    who never posted the report. It never says who flagged the report or
    how many did, and carries no link (a new owner link would make the one
    in the owner's earlier emails stop working).
    """
    if notice not in services.MODERATION_NOTICES:
        raise ValueError(f"Unknown moderation notice {notice!r} for report {report_id}")
    contact = PosterContact.objects.select_related("report").filter(report_id=report_id).first()
    if contact is None or contact.email_confirmed_at is None:
        return  # report or contact gone, or the address was never confirmed
    report = contact.report
    send_in_language(
        report.language,
        lambda: Email(
            contact.email,
            "emails/moderation_notice_subject.txt",
            "emails/moderation_notice.txt",
            {
                "notice": notice,
                "label": report.title,
                "public_url": absolute(reverse("reports:detail", args=[report.public_id])),
                # Kept after the owner ended it while it was checked: say how.
                "ending": report.outcome if report.status == Status.RESOLVED else "",
            },
        ),
    )


@task("reports.send_nudge")
def send_nudge(report_id: int, number: int) -> None:
    """Reminder ``number`` (1 to 4) to the poster of a lost report.

    Sent only while the report is active (not resolved, expired, hidden,
    being checked after flags (``review``) or deleted) and only to a
    confirmed address; a reminder that falls due while the report is being
    checked is skipped for good. An address whose owner has not confirmed
    it (contacts/confirmation.py) gets the "report published" email and one notice
    of a first message (messaging.send_first_message_notice), nothing else.
    """
    with transaction.atomic():
        contact = (
            PosterContact.objects.select_for_update(of=("self",))
            .select_related("report")
            .filter(report_id=report_id)
            .first()
        )
        if contact is None:
            return  # report deleted, or contact details deleted by retention
        report = contact.report
        if (
            report.report_type != ReportType.LOST
            or report.effective_status != Status.ACTIVE
            or contact.email_confirmed_at is None
            or contact.nudges_sent >= number
        ):
            return
        send_in_language(report.language, lambda: _nudge_email(contact, number))
        contact.nudges_sent = number
        contact.save(update_fields=["nudges_sent", "updated_at"])


def _nudge_reminder_url(name: str, report: Report, action: str) -> str:
    token = nudges.action_token(report.public_id, action, report.reminder_links_run)
    return absolute(reverse(name, args=[report.public_id, token]))


def _nudge_email(contact: PosterContact, number: int) -> Email:
    """Reminder ``number`` to the poster, built in the active language."""
    report = contact.report
    steps = [
        {
            "text": step.text,
            "link": (
                absolute(reverse("reports:poster", args=[report.public_id]))
                if step.link == "poster"
                else ""
            ),
        }
        for step in nudge_steps(report.species, number)
    ]
    return Email(
        contact.email,
        "emails/nudge_subject.txt",
        "emails/nudge.txt",
        {
            "number": number,
            "label": report.title,
            "public_url": absolute(reverse("reports:detail", args=[report.public_id])),
            "steps": steps,
            "extend_url": _nudge_reminder_url("reports:reminder_extend", report, nudges.EXTEND),
            "resolve_url": _nudge_reminder_url("reports:reminder_resolve", report, nudges.RESOLVE),
            "expiry_days": settings.REPORT_EXPIRY_DAYS,
        },
    )


_models_missing_logged = False


@task("reports.embed_photo", slow=True)
def embed_photo(photo_id: int) -> None:
    """Detect, crop and embed one photo, then rematch its report (reports/matching.py).

    Without the model files the job ends at once instead of failing and
    being retried: retrying cannot help until someone runs `make models`,
    and `manage.py embed_photos` catches up then. That is logged once per
    process, not once per photo.
    """
    global _models_missing_logged
    try:
        matching.embed_photo(photo_id)
    except vision.ModelsMissing as exc:
        if not _models_missing_logged:
            _models_missing_logged = True
            logger.warning("Photos are not compared with look-alikes: %s", exc)


@task("reports.match_report", slow=True)
def match_report(report_id: int) -> None:
    """Recompute a report's look-alike candidates after an edit or a removed photo."""
    report = Report.objects.filter(pk=report_id).first()
    if report is not None:
        matching.update_candidates(report)


@periodic("reports.expire_due", every_seconds=SECONDS_PER_HOUR)
def expire_due() -> None:
    expire_due_reports()
