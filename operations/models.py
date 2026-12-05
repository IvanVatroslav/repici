"""Two one-row tables for the person who runs the site (OPERATOR_EMAIL).

Both rows are created by the migration and never deleted.
"""

from django.db import models
from django.utils.translation import gettext_lazy as _

# The primary key of the one row each table has.
ONLY_ROW = 1


class OperatorNotice(models.Model):
    """The grouped "something waits for you" email (jobs/grouped.py)."""

    notify_due_at = models.DateTimeField(_("email due at"), null=True, blank=True)
    last_sent_at = models.DateTimeField(_("last email sent"), null=True, blank=True)
    # The last time something started to wait, so the job can tell whether
    # something arrived while it was sending.
    last_event_at = models.DateTimeField(_("last thing to wait"), null=True, blank=True)

    class Meta:
        verbose_name = _("email to the operator")
        verbose_name_plural = _("emails to the operator")

    def __str__(self):
        return f"due {self.notify_due_at}, last sent {self.last_sent_at}"


class WorkerHeartbeat(models.Model):
    """When a worker last ran its periodic tasks; read by the health address."""

    beat_at = models.DateTimeField(_("periodic tasks last run"), null=True, blank=True)

    class Meta:
        verbose_name = _("worker heartbeat")
        verbose_name_plural = _("worker heartbeats")

    def __str__(self):
        return f"periodic tasks last run {self.beat_at}"
