"""Messaging rules and write operations, kept out of the views.

The verification rule (see docs/ARCHITECTURE.md):

* A poster's address is verified (PosterContact.email_confirmed_at) and a
  sender's (Participant.email_verified_at) only by contacts/confirmation.py:
  an emailed link opened in the browser that posted the report or started
  the conversation, or the confirmation button on the page a link opens.
* Starting a conversation sends the sender exactly one email, with the link to
  the conversation. The only other email an unverified sender can get is a
  fresh copy of that link, when the contact form is used again with the
  address from a browser that neither opened nor started the conversation;
  those count against the same daily limit as starting conversations.
* The contact form adds a message to an existing conversation only from a
  browser that has opened that conversation's private link, or from the
  browser that started it (messaging/starters.py). From any other browser
  the message is dropped and the address is sent a fresh link (once per
  browser), so knowing someone's address is not enough to write in their
  name.
* New-message notifications go only to verified addresses, at most one per
  conversation and recipient per MESSAGE_NOTIFY_INTERVAL_SECONDS.
* The one exception (the owner's decision of 4 December 2026): a poster who
  has not confirmed their address is told once per report, ever, that someone
  wrote, with a link to the conversation and nothing of the message
  (``FirstMessageNotice``, messaging.send_first_message_notice).
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from adapters.storage import delete_private_quietly, save_private_bytes
from contacts.models import PosterContact
from core import ratelimit
from jobs import grouped
from jobs.queue import enqueue
from reports.images import ProcessedPhoto
from reports.models import Report, Status
from reports.retention import ended_before

from . import risk, safety
from .models import (
    BlockedEmail,
    ClosedBy,
    Conversation,
    ConversationStatus,
    FirstMessageNotice,
    Message,
    Participant,
    Role,
    email_hash,
    message_photo_path,
)

logger = logging.getLogger(__name__)


class MessagingError(Exception):
    """A message or conversation that the rules do not allow."""


class NotAccepting(MessagingError):
    pass


class Blocked(MessagingError):
    pass


class RateLimited(MessagingError):
    pass


class Closed(MessagingError):
    pass


class BlockedContent(MessagingError):
    pass


def accepts_messages(report: Report) -> bool:
    """Whether the report page may offer the contact form.

    Only active reports whose poster agreed to be contacted through the site.
    Returns a plain bool so public views never touch contact data.
    """
    if report.effective_status != Status.ACTIVE:
        return False
    return PosterContact.objects.filter(report_id=report.pk, consent_contact=True).exists()


def _other(conversation: Conversation, role: str) -> Participant:
    return (
        conversation.participants.select_related("contact")
        .exclude(role=role)
        .get(conversation=conversation)
    )


def add_message(
    conversation: Conversation,
    author: Participant,
    body: str,
    *,
    via_contact_form: bool = False,
    photo: ProcessedPhoto | None = None,
) -> Message:
    """Store a message, with its photo if it has one, after checking every rule.

    Does not notify. The photo's GPS, which the upload pipeline reads for
    report pins, is not kept anywhere.
    """
    body = body.strip()
    if not conversation.is_open:
        raise Closed
    if safety.blocked_reasons(body):
        raise BlockedContent
    if BlockedEmail.is_blocked(author.address):
        raise Blocked
    scope, ident = "msg-conv", conversation.public_id
    if ratelimit.is_limited(
        scope, ident, settings.MESSAGE_RATE_LIMIT, settings.MESSAGE_RATE_WINDOW
    ):
        raise RateLimited
    categories = safety.risk_categories(body)
    photo_name = (
        save_private_bytes(message_photo_path(conversation.public_id), photo.image_bytes)
        if photo
        else ""
    )
    try:
        message = Message.objects.create(
            conversation=conversation,
            author_role=author.role,
            body=body,
            risk_categories=categories,
            is_risky=bool(categories),
            via_contact_form=via_contact_form,
            photo=photo_name,
            photo_width=photo.width if photo else None,
            photo_height=photo.height if photo else None,
        )
    except Exception:
        delete_private_quietly(photo_name)  # no row will ever point at the file
        raise
    ratelimit.record(scope, ident, settings.MESSAGE_RATE_WINDOW)
    conversation.last_message_at = message.created_at
    fields = ["last_message_at"]
    if categories and not conversation.has_risky:
        conversation.has_risky = True
        fields.append("has_risky")
    conversation.save(update_fields=fields)
    return message


def schedule_notification(recipient: Participant) -> None:
    """Queue a coalesced new-message email for a verified recipient.

    If a notification is already pending for this recipient, the new message
    is simply included in it. Otherwise the email is due now, or when the
    interval since the last one has passed (jobs/grouped.py).
    """
    if not recipient.address:
        return
    if not recipient.is_verified:
        if recipient.role == Role.POSTER:
            _queue_first_message_notice(recipient)
        return
    interval = timedelta(seconds=settings.MESSAGE_NOTIFY_INTERVAL_SECONDS)
    due = grouped.due_after_interval(recipient.last_notified_at, timezone.now(), interval)
    grouped.schedule(recipient, due, "messaging.notify", participant_id=recipient.pk)


def _queue_first_message_notice(poster: Participant) -> None:
    """Tell an unconfirmed poster, once per report, that someone wrote.

    Queued only while the report has had no such notice; the job checks
    again under a lock and records the notice as it sends (messaging/tasks.py).
    """
    report_id = poster.conversation.report_id
    if report_id is None or FirstMessageNotice.objects.filter(report_id=report_id).exists():
        return
    enqueue("messaging.send_first_message_notice", participant_id=poster.pk)


def post_reply(
    conversation: Conversation,
    author: Participant,
    body: str,
    photo: ProcessedPhoto | None = None,
) -> Message:
    with transaction.atomic():
        Conversation.objects.select_for_update().filter(pk=conversation.pk).first()
        message = add_message(conversation, author, body, photo=photo)
    schedule_notification(_other(conversation, author.role))
    return message


@dataclass
class StartResult:
    """What the contact form did. ``conversation`` is None when nothing was stored.

    ``opened_here``: the browser holds the conversation's private page, so it
    may be taken there. ``sender_id``: the sender participant's public id when
    this browser started the conversation or continued it, for the starter
    cookie (messaging/starters.py); else None.
    """

    conversation: Conversation | None
    created: bool
    opened_here: bool = False
    sender_id: str | None = None


def _check_start_allowance(ip: str, key: str) -> None:
    """Refuse when this connection or address has used up today's contact-form starts.

    Every answer of the contact form that is not a message from the sender's
    own browser goes through these limits in the same way (a first message,
    a fresh link, writing to your own report), so a refusal never reveals
    whether an address posted a report or has written about it.
    """
    day = settings.CONTACT_START_WINDOW
    if ratelimit.is_limited(
        "contact-ip", ip, settings.CONTACT_START_IP_LIMIT, day
    ) or ratelimit.is_limited("contact-email", key, settings.CONTACT_START_EMAIL_LIMIT, day):
        raise RateLimited


def _record_start(ip: str, key: str) -> None:
    day = settings.CONTACT_START_WINDOW
    ratelimit.record("contact-ip", ip, day)
    ratelimit.record("contact-email", key, day)


def _spend_start_allowance(ip: str, key: str) -> None:
    _check_start_allowance(ip, key)
    _record_start(ip, key)


def _spend_decoy_allowance(decoy: str) -> None:
    """The per-conversation message limit of add_message, for a decoy entry.

    A browser writing again under a decoy meets the same hourly limit at the
    same count as a starter writing again into its conversation.
    """
    if ratelimit.is_limited(
        "msg-decoy", decoy, settings.MESSAGE_RATE_LIMIT, settings.MESSAGE_RATE_WINDOW
    ):
        raise RateLimited
    ratelimit.record("msg-decoy", decoy, settings.MESSAGE_RATE_WINDOW)


def _answer_without_storing(ip: str, key: str, decoy: str, started: frozenset[str]) -> bool:
    """Spend what a stored message would spend, store nothing. True on a first try.

    The first time this browser sends this report and address, that is the
    daily start allowance, as for a first message. After that the browser
    holds the decoy and is treated like a starter writing again: only the
    hourly per-conversation limit, and nothing is sent to anyone.
    """
    if decoy in started:
        _spend_decoy_allowance(decoy)
        return False
    _spend_start_allowance(ip, key)
    ratelimit.record("msg-decoy", decoy, settings.MESSAGE_RATE_WINDOW)
    return True


def start_or_continue(
    report: Report,
    *,
    email: str,
    first_name: str,
    body: str,
    ip: str,
    language: str,
    decoy: str,
    remembered: frozenset[str] = frozenset(),
    started: frozenset[str] = frozenset(),
    photo: ProcessedPhoto | None = None,
) -> StartResult:
    """Handle the report page's contact form.

    One conversation per report and sender address. Writing again with the
    same address adds the message to the existing conversation only from a
    browser known to that conversation: one that opened its private link
    (``remembered``, the participant ids from the conversation cookie) or
    the one that started it (``started``, from the starter cookie).
    Otherwise the message is not stored and, the first time this browser
    tries (it does not hold ``decoy`` yet), the address is sent a fresh link
    to the conversation.

    The limits and answers are the same for an address that posted the
    report, one that has written about it and a fresh one, so the form
    cannot tell them apart (docs/ARCHITECTURE.md, "Starting").
    """
    if not accepts_messages(report):
        raise NotAccepting
    if BlockedEmail.is_blocked(email):
        raise Blocked
    if safety.blocked_reasons(body.strip()):
        # Before anything else, so a refused message reads the same on every path.
        raise BlockedContent
    key = email_hash(email)
    contact = PosterContact.objects.get(report_id=report.pk)
    if email_hash(contact.email) == key:
        # Writing to your own report. Do nothing, and look the same as a
        # message from an unknown browser (limits included).
        _answer_without_storing(ip, key, decoy, started)
        return StartResult(None, False)

    created = False
    first_try = False
    with transaction.atomic():
        conversation = (
            Conversation.objects.select_for_update().filter(report=report, sender_key=key).first()
        )
        if conversation is None:
            _check_start_allowance(ip, key)
            try:
                with transaction.atomic():
                    conversation = Conversation.objects.create(report=report, sender_key=key)
            except IntegrityError:
                # Someone posted with the same address at the same moment.
                conversation = Conversation.objects.select_for_update().get(
                    report=report, sender_key=key
                )
            else:
                created = True
                Participant.objects.create(
                    conversation=conversation,
                    role=Role.POSTER,
                    contact=contact,
                    language=report.language or settings.LANGUAGE_CODE,
                )
                Participant.objects.create(
                    conversation=conversation,
                    role=Role.SENDER,
                    email=email.strip(),
                    first_name=first_name.strip(),
                    language=(language or settings.LANGUAGE_CODE)[:8],
                    consent_at=timezone.now(),
                )
                _record_start(ip, key)
        sender = conversation.participants.get(role=Role.SENDER)
        opened_here = sender.public_id in remembered
        known = created or opened_here or sender.public_id in started
        if known:
            if first_name.strip() and not sender.first_name:
                sender.first_name = first_name.strip()
                sender.save(update_fields=["first_name"])
            add_message(conversation, sender, body, via_contact_form=True, photo=photo)
        else:
            # Same address, unknown browser: this may be the sender on another
            # device, or someone else who knows the address. Store nothing.
            first_try = _answer_without_storing(ip, key, decoy, started)

    if not known:
        if first_try:
            enqueue("messaging.resend_sender_link", participant_id=sender.pk)
        return StartResult(None, False)
    if created:
        # The first email a sender gets: the link to the thread.
        enqueue("messaging.send_sender_link", participant_id=sender.pk)
    schedule_notification(_other(conversation, Role.SENDER))
    return StartResult(conversation, created, opened_here, sender.public_id)


def close(conversation: Conversation, by: str) -> None:
    conversation.close(by)


def close_for_hidden_reports(report_ids: list[int]) -> int:
    """Close the open conversations of reports a moderator hid, as closed by a
    moderator. Every path that hides a report calls this (flags/services.py,
    reports/admin.py), so a hidden scam report cannot go on writing to the
    people it reached. Returns how many were closed."""
    return Conversation.objects.filter(
        report_id__in=report_ids, status=ConversationStatus.OPEN
    ).update(status=ConversationStatus.CLOSED, closed_at=timezone.now(), closed_by=ClosedBy.ADMIN)


def block_sender(conversation: Conversation, note: str = "") -> None:
    """Admin action: block the sender's address and close the conversation."""
    sender = conversation.participants.filter(role=Role.SENDER).first()
    if sender and sender.email:
        BlockedEmail.block(sender.email, note or f"conversation {conversation.public_id}")
    conversation.close(ClosedBy.ADMIN)


# --- Summaries for the owner's manage page ----------------------------------


@dataclass(frozen=True)
class ConversationSummary:
    public_id: str
    other_label: str
    is_open: bool
    message_count: int
    unread_count: int
    last_message_at: datetime | None
    last_excerpt: str
    last_from_me: bool
    has_risky: bool
    sender_unverified: bool


def _leads_off_site(conversation: Conversation, sender: Participant | None) -> bool:
    """Whether an unconfirmed sender gave a phone number or named a chat app."""
    if sender is None or sender.is_verified:
        return False
    bodies = conversation.messages.filter(author_role=Role.SENDER).values_list("body", flat=True)
    return any(risk.leaving_site_signs(body) for body in bodies)


def confirmed_open_conversations(address: str, limit: int) -> list[Participant]:
    """The participants, on either side, through which ``address`` takes part
    in open conversations about existing reports, newest first, for the
    "send me my links" email. Only where the address is confirmed: an
    unconfirmed one may have been typed by somebody else."""
    address = address.strip()
    if BlockedEmail.is_blocked(address):
        return []
    as_sender = Q(role=Role.SENDER, email__iexact=address, email_verified_at__isnull=False)
    as_poster = Q(
        role=Role.POSTER,
        contact__email__iexact=address,
        contact__email_confirmed_at__isnull=False,
    )
    return list(
        Participant.objects.filter(as_sender | as_poster)
        .filter(conversation__status=ConversationStatus.OPEN, conversation__report__isnull=False)
        .select_related("conversation__report", "contact")
        .order_by("-conversation__last_message_at", "-conversation_id")[:limit]
    )


def owner_summaries(report: Report, other_label_default: str) -> list[ConversationSummary]:
    conversations = (
        Conversation.objects.filter(report=report)
        .annotate(n=Count("messages"))
        .order_by("-last_message_at", "-id")
    )
    out = []
    for conv in conversations:
        parts = {p.role: p for p in conv.participants.all()}
        poster, sender = parts.get(Role.POSTER), parts.get(Role.SENDER)
        last = conv.messages.order_by("-created_at", "-id").first()
        unread = conv.messages.filter(author_role=Role.SENDER)
        if poster and poster.last_seen_at:
            unread = unread.filter(created_at__gt=poster.last_seen_at)
        out.append(
            ConversationSummary(
                public_id=conv.public_id,
                other_label=(sender.first_name if sender and sender.first_name else "")
                or other_label_default,
                is_open=conv.is_open,
                message_count=conv.n,
                unread_count=unread.count(),
                last_message_at=conv.last_message_at,
                last_excerpt=(last.body[:140] + ("…" if len(last.body) > 140 else ""))
                if last
                else "",
                last_from_me=bool(last and last.author_role == Role.POSTER),
                has_risky=conv.has_risky or _leads_off_site(conv, sender),
                sender_unverified=bool(sender and not sender.is_verified),
            )
        )
    return out


# --- Retention ----------------------------------------------------------------


def purge_old_conversations(now=None) -> int:
    """Delete conversations (and their messages, photos and participants)
    MESSAGE_RETENTION_DAYS after their report ended (reports/retention.py:
    resolved, past its date or taken off public pages, whatever its status)
    or was deleted."""
    now = now or timezone.now()
    cutoff = now - timedelta(days=settings.MESSAGE_RETENTION_DAYS)
    finished = (
        Q(report__isnull=True, report_gone_at__lte=cutoff)
        | Q(report__isnull=True, report_gone_at__isnull=True, created_at__lte=cutoff)
        | ended_before(cutoff, field_prefix="report__")
    )
    _total, per_model = Conversation.objects.filter(finished).delete()
    return per_model.get("messaging.Conversation", 0)
