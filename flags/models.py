"""Flags that visitors put on a report ("Sumnjiv oglas? Javi nam").

Only moderators read them. A flag holds no address and no name: who sent it
is known only as a keyed hash of their network (flags/network.py), and that
is emptied as soon as a moderator has decided the flag.
"""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from reports.models import CHOICE_MAX_LENGTH, SHA256_HEX_LENGTH, Report

# Room for the longest Reason value.
REASON_MAX_LENGTH = 12


class Reason(models.TextChoices):
    SCAM = "scam", _("A scam or asking for money")
    OFFENSIVE = "offensive", _("Offensive or false content")
    NOT_ANIMAL = "not_animal", _("Not a report about an animal")
    # Written by the site itself (flags/screening.py), never offered to visitors.
    SAME_PHOTO = "same_photo", _("The same photo as in another report")
    ASKS_MONEY = "asks_money", _("The text asks for money or a code")
    # Its poster made it active again after it had been checked (flags/services.py).
    REACTIVATED = "reactivated", _("Made active again after a check")


SITE_REASONS = (Reason.SAME_PHOTO, Reason.ASKS_MONEY, Reason.REACTIVATED)
VISITOR_REASONS = [(value, label) for value, label in Reason.choices if value not in SITE_REASONS]


class FlagStatus(models.TextChoices):
    OPEN = "open", _("Waiting for a decision")
    DISMISSED = "dismissed", _("Dismissed, report kept")
    UPHELD = "upheld", _("Accepted, report hidden")


class ReportFlag(models.Model):
    report = models.ForeignKey(
        Report, on_delete=models.CASCADE, related_name="flags", verbose_name=_("report")
    )
    reason = models.CharField(_("reason"), max_length=REASON_MAX_LENGTH, choices=Reason.choices)
    # The visitor's words, or which report the site found the same photo on.
    note = models.TextField(_("note"), blank=True)
    network_key = models.CharField(max_length=SHA256_HEX_LENGTH, blank=True, editable=False)
    status = models.CharField(
        _("state"),
        max_length=CHOICE_MAX_LENGTH,
        choices=FlagStatus.choices,
        default=FlagStatus.OPEN,
    )
    created_at = models.DateTimeField(_("sent"), auto_now_add=True)
    decided_at = models.DateTimeField(_("decided"), null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "-created_at"])]
        verbose_name = _("flag on a report")
        verbose_name_plural = _("flags on reports")

    def __str__(self):
        return f"{self.get_reason_display()} ({self.report.public_id})"

    def save(self, *args, **kwargs):
        self.note = self.note[: settings.FLAG_NOTE_MAX_LENGTH]
        super().save(*args, **kwargs)
