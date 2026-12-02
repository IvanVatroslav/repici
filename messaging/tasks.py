"""Background tasks for messaging (registered with the Postgres job queue)."""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from adapters.email import send_templated
from core.links import absolute
from jobs.queue import enqueue, periodic, task

from . import services
from .models import BlockedEmail, Participant, Role

# A delayed job may start a moment before its due time.
DUE_TOLERANCE = timedelta(seconds=5)


def _thread_url(participant: Participant, token: str) -> str:
    return absolute(
        reverse("messaging:thread_token", args=[participant.conversation.public_id, token])
    )


def _report_label(participant: Participant) -> str:
    """A short public description of the report (never a private field)."""
    report = participant.conversation.report
    if report is None:
        return ""
    label = f"{report.get_report_type_display()}: {report.get_species_display()}"
    return f"{label} ({report.name})" if report.name else label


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
        with translation.override(participant.language or settings.LANGUAGE_CODE):
            send_templated(
                participant.email,
                "emails/sender_link_subject.txt",
                "emails/sender_link.txt",
                {
                    "thread_url": _thread_url(participant, token),
                    "report_label": _report_label(participant),
                    "first_message": first.body if first else "",
                },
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
    with translation.override(participant.language or settings.LANGUAGE_CODE):
        send_templated(
            participant.email,
            "emails/sender_relink_subject.txt",
            "emails/sender_relink.txt",
            {
                "thread_url": _thread_url(participant, token),
                "report_label": _report_label(participant),
            },
        )


@task("messaging.notify")
def notify(participant_id: int) -> None:
    """Send one email with every message the recipient has not been told about."""
    now = timezone.now()
    with transaction.atomic():
        participant = (
            Participant.objects.select_for_update(skip_locked=True, of=("self",))
            .select_related("conversation__report", "contact")
            .filter(pk=participant_id, notify_due_at__lte=now + DUE_TOLERANCE)
            .first()
        )
        if participant is None:
            return  # not due yet (the periodic sweep sends it later) or taken
        participant.notify_due_at = None
        fields = ["notify_due_at"]
        address = participant.address
        new = list(
            participant.conversation.messages.filter(pk__gt=participant.last_notified_message_id)
            .exclude(author_role=participant.role)
            .order_by("id")
        )
        if new and address and participant.is_verified and not BlockedEmail.is_blocked(address):
            token = participant.rotate_token()
            language = participant.language or settings.LANGUAGE_CODE
            if participant.role == Role.POSTER and participant.conversation.report:
                language = participant.conversation.report.language or language
            with translation.override(language):
                send_templated(
                    address,
                    "emails/new_message_subject.txt",
                    "emails/new_message.txt",
                    {
                        "thread_url": _thread_url(participant, token),
                        "report_label": _report_label(participant),
                        "ask_secret_mark": _ask_secret_mark(participant),
                        "messages": [
                            {
                                "author": _author_label(participant, m.author_role),
                                "created_at": m.created_at,
                                "body": m.body,
                            }
                            for m in new
                        ],
                        "any_risky": any(m.is_risky for m in new),
                    },
                )
            participant.last_notified_at = now
            participant.last_notified_message_id = new[-1].pk
            fields += ["last_notified_at", "last_notified_message_id"]
        participant.save(update_fields=fields)


@periodic("messaging.send_due_notifications", every_seconds=60)
def send_due_notifications() -> None:
    """Pick up coalesced notifications whose interval has passed."""
    due = Participant.objects.filter(notify_due_at__lte=timezone.now()).values_list("pk", flat=True)
    for pk in due[:500]:
        enqueue("messaging.notify", participant_id=pk)


@periodic("messaging.purge_old_conversations", every_seconds=24 * 3600)
def purge_old_conversations() -> None:
    services.purge_old_conversations()
