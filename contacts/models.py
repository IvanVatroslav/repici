"""Poster contact details, kept apart from reports.

This is the privacy boundary of the app. Rules:

* ``Report`` has no reverse accessor to this model (``related_name="+"``), so
  ``report.<anything>`` can never reach an email or phone number from a
  template or serializer.
* Public views (reports/views_public.py) and the public data builder
  (reports/public.py) must never import this module. The one exception is
  contacts/disclosure.py, which hands public views an opted-in phone number
  and nothing else.
* Only owner-facing code (reports/views_owner.py, reports/tasks.py) and the
  admin read it.
"""

import hashlib
import hmac
import secrets

from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from reports.models import SHA256_HEX_LENGTH, Report

# Django's EmailField default, kept explicit because other apps share it.
EMAIL_MAX_LENGTH = 254
PHONE_MAX_LENGTH = 32
# Random bytes in an emailed link's token.
LINK_TOKEN_BYTES = 32


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class PosterContact(models.Model):
    report = models.OneToOneField(
        Report,
        on_delete=models.CASCADE,
        related_name="+",
        primary_key=True,
        verbose_name=_("report"),
    )
    email = models.EmailField(_("email address"), max_length=EMAIL_MAX_LENGTH)
    # E.164 for numbers entered since contacts/phones.py; older rows may hold
    # free text, which is read the same way and never shown if unreadable.
    phone = models.CharField(_("phone"), max_length=PHONE_MAX_LENGTH, blank=True)
    # The poster's choice to show the phone on the report page and the poster
    # (contacts/disclosure.py). Off unless they tick it.
    phone_public = models.BooleanField(_("phone shown on the report"), default=False)
    phone_public_at = models.DateTimeField(_("phone shown since"), null=True, blank=True)

    # Consent: publishing the report and photos (required to post) and being
    # contacted by other people through the site (used by a later phase).
    consent_publish = models.BooleanField(_("agreed to publishing"), default=False)
    consent_publish_at = models.DateTimeField(_("agreed to publishing on"), null=True, blank=True)
    consent_contact = models.BooleanField(_("agreed to be contacted"), default=False)
    consent_contact_at = models.DateTimeField(_("agreed to be contacted on"), null=True, blank=True)

    # Only a SHA-256 of the owner token is stored; the raw token exists only
    # in the email we send. Sending a new link rotates the token.
    owner_token_hash = models.CharField(
        _("owner link hash"), max_length=SHA256_HEX_LENGTH, blank=True, db_index=True
    )
    last_link_sent_at = models.DateTimeField(_("last link sent"), null=True, blank=True)
    email_confirmed_at = models.DateTimeField(_("email address confirmed"), null=True, blank=True)
    # How many reminder emails (reports.tasks.send_nudge) have gone out, so a
    # job that runs twice does not send the same reminder twice.
    nudges_sent = models.PositiveSmallIntegerField(_("reminders sent"), default=0)

    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("changed"), auto_now=True)

    class Meta:
        verbose_name = _("poster's contact details")
        verbose_name_plural = _("posters' contact details")
        indexes = [models.Index(Lower("email"), name="contact_email_lower")]

    def __str__(self):
        return f"Contact for report {self.report_id}"

    def rotate_token(self) -> str:
        raw = secrets.token_urlsafe(LINK_TOKEN_BYTES)
        self.owner_token_hash = hash_token(raw)
        self.last_link_sent_at = timezone.now()
        self.save(update_fields=["owner_token_hash", "last_link_sent_at", "updated_at"])
        return raw

    def token_matches(self, raw: str | None) -> bool:
        if not raw or not self.owner_token_hash:
            return False
        return hmac.compare_digest(self.owner_token_hash, hash_token(raw))
