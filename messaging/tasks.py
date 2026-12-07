"""Background tasks for messaging (registered with the Postgres job queue)."""

from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from adapters.email import Email, send_in_language
from core.dates import SECONDS_PER_DAY, SECONDS_PER_MINUTE
from core.links import absolute
from jobs import grouped
from jobs.queue import enqueue, periodic, task
from reports.models import Status

from . import advice, risk, services
from .models import BlockedEmail, FirstMessageNotice, Participant, PosterDigest, Role

# Notification jobs queued per run; the rest wait for the next run.
NOTIFY_BATCH = 500


def _thread_url(participant: Participant, token: str) -> str:
    return absolute(
        reverse("messaging:thread_token", args=[participant.conversation.public_id, token])
    )


def _report_label(participant: Participant) -> str:
    """A short public description of the report (never a private field)."""
    report = participant.conversation.report
    if report is None:
        return ""
    return f"{report.headline} ({report.name})" if report.name else report.headline


def _author_label(participant: Participant, author_role: str) -> str:
    if author_role == participant.role:
        return _("You")
    if author_role == Role.POSTER:
        return _("The person who posted the report")
    sender = participant.conversation.participants.filter(role=Role.SENDER).first()
    return sender.first_name if sender and sender.first_name else _("The person who wrote to you")


def _ask_secret_mark(participant: Participant) -> bool:
    """Remind the owner to check the secret mark. Only a yes/no: the mark itself
    never appears in any email."""
    report = participant.conversation.report
    return bool(
        participant.role == Role.POSTER
        and report is not None
        and report.report_type == "lost"
        and report.secret_mark
    )


def _safety(participant: Participant) -> tuple:
    """The safety advice for this participant's side of the report (messaging/advice.py)."""
    report = participant.conversation.report
    return advice.safety_lines(participant.role, report.kind if report else None)


def _report_in_review(participant: Participant) -> bool:
    """Whether the email should say the report is being checked (after
    visitors' flags or the site's own checks, flags/screening.py).

    Only to the person who wrote about the report, never to its poster, and
    only while it waits for a moderator: keeping it ends the warning.
    """
    report = participant.conversation.report
    return bool(
        participant.role == Role.SENDER and report is not None and report.status == Status.REVIEW
    )


@task("messaging.send_sender_link")
def send_sender_link(participant_id: int) -> None:
    """The one email a sender gets before they open it: their conversation link.

    The token is stored in the same transaction as the email is sent, so if
    sending fails the "sent" mark is rolled back and the job's retry sends it.
    """
    with transaction.atomic():
        participant = (
            Participant.objects.select_for_update(of=("self",))
            .select_related("conversation__report")
            .filter(pk=participant_id, role=Role.SENDER)
            .first()
        )
        if participant is None or participant.link_sent_at is not None:
            return  # conversation deleted, or already sent (the job ran twice)
        if BlockedEmail.is_blocked(participant.email):
            return
        token = participant.rotate_token()
        first = participant.conversation.messages.order_by("id").first()
        send_in_language(
            participant.language,
            lambda: Email(
                participant.email,
                "emails/sender_link_subject.txt",
                "emails/sender_link.txt",
                {
                    "thread_url": _thread_url(participant, token),
                    "report_label": _report_label(participant),
                    "first_message": first.body if first else "",
                    "first_has_photo": bool(first and first.photo),
                    "safety": _safety(participant),
                },
            ),
        )


@task("messaging.send_first_message_notice")
def send_first_message_notice(participant_id: int) -> None:
    """The one email an unconfirmed poster gets about messages: someone wrote.

    Once per report, ever (``FirstMessageNotice``), whoever wrote and however
    many conversations follow. It carries the link to the conversation, whose
    page asks "is this your report?" (contacts/confirmation.py), and nothing
    of the message or its sender: the address may be mistyped and belong to
    somebody else. The notice row and
    the new token are stored in the transaction that sends the email, so a
    failed send leaves nothing behind and the job's retry sends it.
    """
    with transaction.atomic():
        participant = (
            Participant.objects.select_for_update(of=("self",))
            .select_related("conversation__report", "contact")
            .filter(pk=participant_id, role=Role.POSTER)
            .first()
        )
        if participant is None:
            return  # conversation deleted in the meantime
        report = participant.conversation.report
        address = participant.address
        if report is None or not address or participant.is_verified:
            return  # report or contact gone, or confirmed since: usual emails apply
        if BlockedEmail.is_blocked(address):
            return
        _notice, is_first = FirstMessageNotice.objects.get_or_create(report=report)
        if not is_first:
            return
        token = participant.rotate_token()
        send_in_language(
            report.language,
            lambda: Email(
                address,
                "emails/first_message_notice_subject.txt",
                "emails/first_message_notice.txt",
                {
                    "thread_url": _thread_url(participant, token),
                    "report_label": _report_label(participant),
                    "safety": _safety(participant),
                },
            ),
        )


@task("messaging.resend_sender_link")
def resend_sender_link(participant_id: int) -> None:
    """A fresh conversation link, after the contact form was used again with the
    sender's address from a browser that does not hold the conversation.

    The message typed into the form is never included: it may have been
    written by someone else who knows the address.
    """
    participant = (
        Participant.objects.select_related("conversation__report")
        .filter(pk=participant_id, role=Role.SENDER)
        .first()
    )
    if participant is None or BlockedEmail.is_blocked(participant.email):
        return
    token = participant.rotate_token()
    send_in_language(
        participant.language,
        lambda: Email(
            participant.email,
            "emails/sender_relink_subject.txt",
            "emails/sender_relink.txt",
            {
                "thread_url": _thread_url(participant, token),
                "report_label": _report_label(participant),
                "safety": _safety(participant),
            },
        ),
    )


def _messages_to(participant: Participant, after_id: int):
    """Messages for ``participant`` (written by the other side) newer than ``after_id``."""
    return (
        participant.conversation.messages.filter(pk__gt=after_id, held=False)
        .exclude(author_role=participant.role)
        .order_by("id")
    )


def _may_email(participant: Participant) -> bool:
    address = participant.address
    return bool(address and participant.is_verified) and not BlockedEmail.is_blocked(address)


def _section(participant: Participant, new: list) -> dict:
    """One conversation's part of a new-message email, with a fresh link.

    The token is set on the object but stored only after the send, so a
    failed send leaves the link in the previous email working.
    """
    token = participant.new_token()
    report = participant.conversation.report
    return {
        "thread_url": _thread_url(participant, token),
        # No "ask for a photo taken today" about an animal no longer alive.
        "no_longer_alive": bool(report and report.is_dead),
        "messages": [
            {
                "author": _author_label(participant, m.author_role),
                "created_at": m.created_at,
                "body": m.body,
                # The photo itself is never sent by email.
                "has_photo": bool(m.photo),
                # The conversation page's "Oprezno" box, in words.
                "signs": risk.warning_signs(m.body, m.author_role == Role.SENDER),
            }
            for m in new
        ],
    }


def _send_new_messages(participant: Participant, batches: list[tuple[Participant, list]]) -> None:
    """One email to ``participant``'s address with every conversation in
    ``batches`` ((participant, new messages) pairs of the same recipient),
    in the recipient's own language, whatever the other side reads."""
    send_in_language(
        _language(participant),
        lambda: Email(
            participant.address,
            "emails/new_message_subject.txt",
            "emails/new_message.txt",
            {
                "conversations": [_section(p, new) for p, new in batches],
                "several": len(batches) > 1,
                "report_label": _report_label(participant),
                "ask_secret_mark": _ask_secret_mark(participant),
                "report_in_review": _report_in_review(participant),
                # The recipient's side of the report (messaging/advice.py); the
                # grouped poster email is one report, so one side.
                "safety": _safety(participant),
                "any_risky": any(m.is_risky for _p, new in batches for m in new),
            },
        ),
    )


def _language(participant: Participant) -> str:
    """The poster reads the report's language (it follows their last edit,
    reports/views_owner.py); the person who wrote reads their own."""
    report = participant.conversation.report
    if participant.role == Role.POSTER and report is not None:
        return report.language
    return participant.language


def _mark_told(participant: Participant, new: list, now) -> list[str]:
    participant.last_notified_at = now
    participant.last_notified_message_id = new[-1].pk
    return ["token_hash", "link_sent_at", "last_notified_at", "last_notified_message_id"]


def _email_messages(participant: Participant, new: list, now) -> list[str]:
    """Email ``new`` to the participant if they may get it; returns the fields changed."""
    if not (new and _may_email(participant)):
        return []
    _send_new_messages(participant, [(participant, new)])
    return _mark_told(participant, new, now)


def _email_poster(digest: PosterDigest, batches: list[tuple[Participant, list]], now) -> list[str]:
    """Email the poster every conversation in ``batches`` at once; returns the
    digest's fields changed. Each conversation's participant row is saved
    here, after the send, with its new link and what it was told."""
    if not (batches and _may_email(batches[0][0])):
        return []
    _send_new_messages(batches[0][0], batches)
    for participant, new in batches:
        participant.save(update_fields=_mark_told(participant, new, now))
    digest.last_notified_at = now
    return ["last_notified_at"]


def _poster_batches(report_id: int) -> list[tuple[Participant, list]]:
    """(poster participant, new messages) for each conversation about the
    report that has messages its poster has not been told about, oldest first."""
    batches = [(p, list(_messages_to(p, p.last_notified_message_id))) for p in _posters(report_id)]
    return sorted([b for b in batches if b[1]], key=lambda b: b[1][0].pk)


def _posters(report_id: int):
    return Participant.objects.select_related("conversation__report", "contact").filter(
        role=Role.POSTER, conversation__report_id=report_id
    )


@task("messaging.notify_poster")
def notify_poster(report_id: int) -> None:
    """Send a report's poster one email with the new messages of every
    conversation about it (``PosterDigest``), grouped like ``notify``."""
    now = timezone.now()
    digest = grouped.take(PosterDigest.objects.filter(pk=report_id), now)
    if digest is None:
        return  # not due yet (the periodic sweep sends it later), being sent, or gone
    batches = _poster_batches(report_id)
    grouped.send_and_finish(digest, lambda: _email_poster(digest, batches, now))
    # Like notify: what this run looked at counts as seen even when nothing
    # could be sent (a blocked or unconfirmed address), so it never loops.
    looked_at = {p.pk: new[-1].pk for p, new in batches}
    for poster in _posters(report_id):
        after = max(poster.last_notified_message_id, looked_at.get(poster.pk, 0))
        if _messages_to(poster, after).exists():
            services.schedule_notification(poster)
            return


@task("messaging.notify")
def notify(participant_id: int) -> None:
    """Send one email with every message the recipient has not been told about.

    Grouped like alerts (jobs/grouped.py): no row lock is held while sending,
    and a message that arrived meanwhile is scheduled afterwards.
    """
    now = timezone.now()
    participant = grouped.take(
        Participant.objects.select_related("conversation__report", "contact").filter(
            pk=participant_id
        ),
        now,
    )
    if participant is None:
        return  # not due yet (the periodic sweep sends it later), being sent, or gone
    new = list(_messages_to(participant, participant.last_notified_message_id))
    grouped.send_and_finish(participant, lambda: _email_messages(participant, new, now))
    seen = new[-1].pk if new else participant.last_notified_message_id
    if _messages_to(participant, seen).exists():
        services.schedule_notification(participant)


@periodic("messaging.send_due_notifications", every_seconds=SECONDS_PER_MINUTE)
def send_due_notifications() -> None:
    """Pick up coalesced notifications whose interval has passed."""
    due = Participant.objects.filter(notify_due_at__lte=timezone.now()).values_list("pk", flat=True)
    for pk in due[:NOTIFY_BATCH]:
        enqueue("messaging.notify", participant_id=pk)
    reports = PosterDigest.objects.filter(notify_due_at__lte=timezone.now())
    for report_id in reports.values_list("pk", flat=True)[:NOTIFY_BATCH]:
        enqueue("messaging.notify_poster", report_id=report_id)


@periodic("messaging.purge_old_conversations", every_seconds=SECONDS_PER_DAY)
def purge_old_conversations() -> None:
    services.purge_old_conversations()
