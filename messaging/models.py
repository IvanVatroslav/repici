"""Conversations between the person who posted a report and someone who writes
to them through the site.

Privacy rules this module relies on (see docs/ARCHITECTURE.md):

* The poster's address is never copied here: the poster participant points at
  ``contacts.PosterContact`` by id. The sender's address is stored only on the
  sender's ``Participant`` row.
* ``Report`` and ``PosterContact`` have no reverse accessor to these models
  (``related_name="+"``).
* Templates never receive ``Participant`` or ``Conversation`` instances; views
  build the frozen view objects in ``messaging/views.py`` from explicit fields.
* Access tokens are stored only as SHA-256 hashes; sending a new link rotates
  the token.
"""

import hashlib
import hmac
import secrets

from django.contrib.postgres.fields import ArrayField
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from adapters.storage import private_storage
from contacts.models import EMAIL_MAX_LENGTH, LINK_TOKEN_BYTES, PosterContact, hash_token
from operations.notice import tell_operator
from reports.models import (
    CHOICE_MAX_LENGTH,
    FILE_PATH_MAX_LENGTH,
    LANGUAGE_MAX_LENGTH,
    PUBLIC_ID_ALPHABET,
    SHA256_HEX_LENGTH,
    Report,
)

CONVERSATION_ID_LENGTH = 16
FLAG_REASON_MAX_LENGTH = 1000
MESSAGE_BODY_MAX_LENGTH = 2000
FIRST_NAME_MAX_LENGTH = 40
RISK_CATEGORY_MAX_LENGTH = 20
BLOCK_NOTE_MAX_LENGTH = 200
# Random bytes in a message photo's file name, so names cannot be guessed.
PHOTO_NAME_RANDOM_BYTES = 32
# Hex digits of a blocked address's hash shown in the admin.
BLOCKED_HASH_SHOWN = 12
# What Conversation.flag() writes.
FLAG_FIELDS = [
    "is_flagged",
    "flagged_at",
    "flagged_by",
    "flag_reason",
    "other_side_flagged_at",
    "other_side_flag_reason",
]
GMAIL_DOMAINS = {"gmail.com", "googlemail.com"}


def new_conversation_id() -> str:
    return "".join(secrets.choice(PUBLIC_ID_ALPHABET) for _ in range(CONVERSATION_ID_LENGTH))


def normalise_email(address: str) -> str:
    """Lower-case, drop a "+tag" and, for Gmail, dots in the local part.

    Used for "same sender" checks, rate limits and the blocklist, so that
    trivial variants of one address count as the same address. Mail is always
    sent to the address exactly as the person typed it.
    """
    address = (address or "").strip().lower()
    local, at, domain = address.rpartition("@")
    if not at or not local:
        return address
    local = local.split("+", 1)[0]
    if domain in GMAIL_DOMAINS:
        local = local.replace(".", "")
        domain = "gmail.com"
    return f"{local}@{domain}"


def email_hash(address: str) -> str:
    return hashlib.sha256(normalise_email(address).encode()).hexdigest()


def message_photo_path(conversation_public_id: str) -> str:
    """Where a message's photo is stored in the private storage. Never shown.

    The private storage (adapters/storage.py) is apart from the public
    photos, and the photo is served only by the view that checks the
    conversation's rights (messaging/views.py, ``message_photo``). The name
    is still a 256-bit secret, so a mistake in where the folder or bucket
    is put does not hand anyone a list of names to try.
    """
    return f"messages/{conversation_public_id}/{secrets.token_hex(PHOTO_NAME_RANDOM_BYTES)}.jpg"


class Role(models.TextChoices):
    POSTER = "poster", _("Poster")
    SENDER = "sender", _("Sender")


class ConversationStatus(models.TextChoices):
    OPEN = "open", _("Open")
    CLOSED = "closed", _("Closed")


class ClosedBy(models.TextChoices):
    POSTER = "poster", _("Poster")
    SENDER = "sender", _("Sender")
    ADMIN = "admin", _("Moderator")
    SYSTEM = "system", _("System")


class Conversation(models.Model):
    public_id = models.CharField(
        _("public id"),
        max_length=CONVERSATION_ID_LENGTH,
        unique=True,
        default=new_conversation_id,
        editable=False,
    )
    # SET_NULL: when a report is deleted its conversations are closed and kept
    # for MESSAGE_RETENTION_DAYS (abuse handling), then purged.
    report = models.ForeignKey(
        Report,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("report"),
    )
    # email_hash() of the sender, for "one conversation per report and sender".
    sender_key = models.CharField(_("sender key"), max_length=SHA256_HEX_LENGTH)
    status = models.CharField(
        _("status"),
        max_length=CHOICE_MAX_LENGTH,
        choices=ConversationStatus.choices,
        default=ConversationStatus.OPEN,
    )
    closed_at = models.DateTimeField(_("closed"), null=True, blank=True)
    closed_by = models.CharField(
        _("closed by"), max_length=CHOICE_MAX_LENGTH, choices=ClosedBy.choices, blank=True
    )
    report_gone_at = models.DateTimeField(_("report deleted"), null=True, blank=True)

    # Waiting for a moderator: set by the first report, cleared only by a
    # moderator (messaging.services.clear_reports).
    is_flagged = models.BooleanField(_("reported by a participant"), default=False)
    # The first report (who, when, why), never overwritten while it waits.
    flagged_at = models.DateTimeField(_("reported"), null=True, blank=True)
    flagged_by = models.CharField(
        _("reported by"), max_length=CHOICE_MAX_LENGTH, choices=Role.choices, blank=True
    )
    flag_reason = models.TextField(_("reason given"), blank=True, max_length=FLAG_REASON_MAX_LENGTH)
    # A report from the other side, recorded beside the first one.
    other_side_flagged_at = models.DateTimeField(
        _("reported back by the other side"), null=True, blank=True
    )
    other_side_flag_reason = models.TextField(
        _("the other side's reason"), blank=True, max_length=FLAG_REASON_MAX_LENGTH
    )
    has_risky = models.BooleanField(_("has risky messages"), default=False)

    created_at = models.DateTimeField(_("started"), auto_now_add=True)
    last_message_at = models.DateTimeField(_("last message"), null=True, blank=True)

    class Meta:
        verbose_name = _("conversation")
        verbose_name_plural = _("conversations")
        ordering = ["-last_message_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["report", "sender_key"], name="conversation_unique_report_sender"
            ),
        ]
        indexes = [
            models.Index(fields=["is_flagged"]),
            models.Index(fields=["report_gone_at"]),
        ]

    def __str__(self):
        return f"Conversation {self.public_id}"

    @property
    def is_open(self) -> bool:
        return self.status == ConversationStatus.OPEN

    def close(self, by: str) -> None:
        if not self.is_open:
            return
        self.status = ConversationStatus.CLOSED
        self.closed_at = timezone.now()
        self.closed_by = by
        self.save(update_fields=["status", "closed_at", "closed_by"])

    @property
    def reporters(self) -> frozenset[str]:
        """The roles whose report waits for a moderator."""
        if not self.is_flagged:
            return frozenset()
        if self.other_side_flagged_at is None:
            return frozenset({self.flagged_by})
        return frozenset({Role.POSTER, Role.SENDER})

    def flag(self, by: str, reason: str = "") -> None:
        """Record ``by``'s report. The first report waiting for a moderator
        is never overwritten: the other side's is recorded beside it, and a
        second press by the same side changes nothing. After a moderator
        cleared the reports, a new report starts afresh."""
        with transaction.atomic():
            row = Conversation.objects.select_for_update().get(pk=self.pk)
            now = timezone.now()
            if not row.is_flagged:
                row.is_flagged, row.flagged_at, row.flagged_by = True, now, by
                row.flag_reason = reason[:FLAG_REASON_MAX_LENGTH]
                row.other_side_flagged_at, row.other_side_flag_reason = None, ""
            elif by != row.flagged_by and row.other_side_flagged_at is None:
                row.other_side_flagged_at = now
                row.other_side_flag_reason = reason[:FLAG_REASON_MAX_LENGTH]
            else:
                return
            row.save(update_fields=FLAG_FIELDS)
            tell_operator()
        for name in FLAG_FIELDS:
            setattr(self, name, getattr(row, name))


class Participant(models.Model):
    """One side of a conversation. Exactly one poster and one sender per conversation."""

    public_id = models.CharField(
        _("public id"),
        max_length=CONVERSATION_ID_LENGTH,
        unique=True,
        default=new_conversation_id,
        editable=False,
    )
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="participants",
        verbose_name=_("conversation"),
    )
    role = models.CharField(_("role"), max_length=CHOICE_MAX_LENGTH, choices=Role.choices)
    # Poster only: the report's contact record (its address and verification).
    contact = models.ForeignKey(
        PosterContact,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("poster's contact details"),
    )
    # Sender only: the address as typed, its verification and an optional name.
    email = models.EmailField(_("email address"), max_length=EMAIL_MAX_LENGTH, blank=True)
    email_verified_at = models.DateTimeField(_("email address confirmed"), null=True, blank=True)
    first_name = models.CharField(_("first name"), max_length=FIRST_NAME_MAX_LENGTH, blank=True)
    language = models.CharField(_("language"), max_length=LANGUAGE_MAX_LENGTH, default="hr")
    consent_at = models.DateTimeField(_("agreed on"), null=True, blank=True)

    token_hash = models.CharField(
        _("link hash"), max_length=SHA256_HEX_LENGTH, blank=True, db_index=True
    )
    link_sent_at = models.DateTimeField(_("last link sent"), null=True, blank=True)
    last_seen_at = models.DateTimeField(_("last seen"), null=True, blank=True)

    # Coalesced notifications: at most one email per MESSAGE_NOTIFY_INTERVAL.
    notify_due_at = models.DateTimeField(_("email due"), null=True, blank=True, db_index=True)
    last_notified_at = models.DateTimeField(_("last emailed"), null=True, blank=True)
    last_notified_message_id = models.BigIntegerField(_("last message emailed"), default=0)

    created_at = models.DateTimeField(_("created"), auto_now_add=True)

    class Meta:
        verbose_name = _("participant")
        verbose_name_plural = _("participants")
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "role"], name="participant_one_per_role"
            ),
            models.CheckConstraint(
                condition=Q(role="sender", contact__isnull=True)
                | Q(role="poster", email="", email_verified_at__isnull=True),
                name="participant_fields_match_role",
            ),
        ]

    def __str__(self):
        return f"{self.get_role_display()} in {self.conversation_id}"

    @property
    def address(self) -> str:
        """Where to send mail. Empty when the poster's contact record is gone."""
        if self.role == Role.POSTER:
            return self.contact.email if self.contact_id else ""
        return self.email

    @property
    def is_verified(self) -> bool:
        """Whether the address is confirmed; only contacts/confirmation.py sets it."""
        if self.role == Role.POSTER:
            return bool(self.contact_id and self.contact.email_confirmed_at)
        return self.email_verified_at is not None

    def new_token(self) -> str:
        """A fresh link token, set on this object but not saved: the caller
        saves ``token_hash`` and ``link_sent_at`` once its email is sent."""
        raw = secrets.token_urlsafe(LINK_TOKEN_BYTES)
        self.token_hash = hash_token(raw)
        self.link_sent_at = timezone.now()
        return raw

    def rotate_token(self) -> str:
        raw = self.new_token()
        self.save(update_fields=["token_hash", "link_sent_at"])
        return raw

    def token_matches(self, raw: str | None) -> bool:
        if not raw or not self.token_hash:
            return False
        return hmac.compare_digest(self.token_hash, hash_token(raw))


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name=_("conversation"),
    )
    author_role = models.CharField(
        _("written by"), max_length=CHOICE_MAX_LENGTH, choices=Role.choices
    )
    body = models.TextField(_("message text"), max_length=MESSAGE_BODY_MAX_LENGTH)
    # Categories from messaging.safety.RISK_RULES found in the body.
    risk_categories = ArrayField(
        models.CharField(max_length=RISK_CATEGORY_MAX_LENGTH),
        verbose_name=_("risk categories"),
        default=list,
        blank=True,
    )
    is_risky = models.BooleanField(_("risky"), default=False)
    # Sent from the report page's contact form (as opposed to the private
    # conversation page). Anyone who knows the sender's address can do that.
    via_contact_form = models.BooleanField(_("sent from the contact form"), default=False)
    # Written by the other side after one side reported the conversation:
    # neither shown to nor emailed to the one who reported it until a
    # moderator clears the report (messaging.services.clear_reports).
    held = models.BooleanField(_("held until a moderator decides"), default=False)
    # One optional photo, processed like a report photo (re-encoded, no
    # metadata), kept in the private storage. Its file is deleted with the
    # row (messaging/signals.py).
    photo = models.FileField(
        _("photo"), max_length=FILE_PATH_MAX_LENGTH, blank=True, storage=private_storage
    )
    photo_width = models.PositiveIntegerField(_("photo width"), null=True, blank=True)
    photo_height = models.PositiveIntegerField(_("photo height"), null=True, blank=True)
    created_at = models.DateTimeField(_("sent"), auto_now_add=True)

    class Meta:
        verbose_name = _("message")
        verbose_name_plural = _("messages")
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["is_risky"])]

    def __str__(self):
        return f"Message {self.pk} in {self.conversation_id}"


class FirstMessageNotice(models.Model):
    """The one email an unconfirmed poster gets about messages, per report.

    A poster who never confirmed their address is told once that someone
    wrote (messaging/tasks.py). The row is what makes it once: it is created
    in the transaction that sends the email, and the report can have one.
    """

    report = models.OneToOneField(
        Report, on_delete=models.CASCADE, related_name="+", primary_key=True
    )
    sent_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"First-message notice for report {self.report_id}"


class PosterDigest(models.Model):
    """The grouped new-message email to a report's poster, one per report.

    Every conversation about a report has its own poster participant, so
    grouping per participant let 26 new conversations send 26 emails. The
    poster's emails are grouped here instead (jobs/grouped.py): one email per
    interval carries the new messages of every conversation about the report.
    """

    report = models.OneToOneField(
        Report,
        on_delete=models.CASCADE,
        related_name="+",
        primary_key=True,
        verbose_name=_("report"),
    )
    notify_due_at = models.DateTimeField(_("email due"), null=True, blank=True, db_index=True)
    last_notified_at = models.DateTimeField(_("last emailed"), null=True, blank=True)

    class Meta:
        verbose_name = _("grouped email to a poster")
        verbose_name_plural = _("grouped emails to posters")

    def __str__(self):
        return f"Grouped email to the poster of report {self.report_id}"


class BlockedEmail(models.Model):
    """An address that may not start conversations or send messages.

    Only the SHA-256 of the normalised address is stored (see email_hash()).
    """

    email_hash = models.CharField(_("address hash"), max_length=SHA256_HEX_LENGTH, unique=True)
    note = models.CharField(_("note"), max_length=BLOCK_NOTE_MAX_LENGTH, blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)

    class Meta:
        verbose_name = _("blocked email address")
        verbose_name_plural = _("blocked email addresses")

    def __str__(self):
        return f"Blocked {self.email_hash[:BLOCKED_HASH_SHOWN]}…"

    @classmethod
    def is_blocked(cls, address: str) -> bool:
        return bool(address) and cls.objects.filter(email_hash=email_hash(address)).exists()

    @classmethod
    def block(cls, address: str, note: str = "") -> "BlockedEmail":
        obj, _created = cls.objects.get_or_create(
            email_hash=email_hash(address), defaults={"note": note[:BLOCK_NOTE_MAX_LENGTH]}
        )
        return obj
