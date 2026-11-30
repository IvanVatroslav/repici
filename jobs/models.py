from django.db import models


class Job(models.Model):
    """A unit of background work stored in Postgres.

    Workers claim rows with SELECT ... FOR UPDATE SKIP LOCKED, so any number of
    worker containers can run against the same database.
    """

    class Status(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        DONE = "done"
        FAILED = "failed"

    task = models.CharField(max_length=100)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    run_after = models.DateTimeField()
    locked_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["run_after"],
                name="job_queued_run_after",
                condition=models.Q(status="queued"),
            ),
        ]

    def __str__(self):
        return f"{self.task} #{self.pk} ({self.status})"
