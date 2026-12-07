from django.db import models
from django.utils.translation import gettext_lazy as _

TASK_NAME_MAX_LENGTH = 100
# Room for the longest Status value.
STATUS_MAX_LENGTH = 10
DEFAULT_MAX_ATTEMPTS = 5


class Job(models.Model):
    """A unit of background work stored in Postgres.

    Workers claim rows with SELECT ... FOR UPDATE SKIP LOCKED, so any number of
    worker containers can run against the same database.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", _("Queued")
        RUNNING = "running", _("Running")
        DONE = "done", _("Done")
        FAILED = "failed", _("Failed")

    task = models.CharField(_("task"), max_length=TASK_NAME_MAX_LENGTH)
    payload = models.JSONField(_("data"), default=dict)
    status = models.CharField(
        _("status"), max_length=STATUS_MAX_LENGTH, choices=Status.choices, default=Status.QUEUED
    )
    attempts = models.PositiveSmallIntegerField(_("attempts"), default=0)
    max_attempts = models.PositiveSmallIntegerField(
        _("attempts allowed"), default=DEFAULT_MAX_ATTEMPTS
    )
    run_after = models.DateTimeField(_("run after"))
    locked_at = models.DateTimeField(_("taken by a worker"), null=True, blank=True)
    last_error = models.TextField(_("last error"), blank=True)
    created_at = models.DateTimeField(_("created"), auto_now_add=True)
    finished_at = models.DateTimeField(_("finished"), null=True, blank=True)

    class Meta:
        verbose_name = _("background job")
        verbose_name_plural = _("background jobs")
        indexes = [
            models.Index(
                fields=["run_after"],
                name="job_queued_run_after",
                condition=models.Q(status="queued"),
            ),
        ]

    def __str__(self):
        return f"{self.task} #{self.pk} ({self.status})"
