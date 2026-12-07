"""Postgres-backed job queue.

Usage::

    from jobs.queue import task, enqueue

    @task("reports.send_owner_link")
    def send_owner_link(report_id: int) -> None: ...

    enqueue("reports.send_owner_link", report_id=42)

Task modules named ``tasks.py`` in installed apps are imported on start-up.
Payloads must be JSON-serialisable. Tasks must be idempotent: a job can run
more than once if a worker dies mid-way.

Periodic work (for example expiring reports) is registered with
``periodic(seconds)`` and run by the worker loop; see run_worker.
"""

import logging
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone

from core.dates import SECONDS_PER_HOUR

from .models import Job

logger = logging.getLogger(__name__)

_registry: dict[str, Callable[..., None]] = {}
# Tasks that take seconds of CPU (photo embedding). A worker takes them only
# when no other job is due, so a backlog of them never holds up an email.
_slow: set[str] = set()


@dataclass
class Periodic:
    name: str
    every_seconds: int
    func: Callable[[], None]


_periodic: list[Periodic] = []

STALE_LOCK = timedelta(minutes=15)
# Retries wait 30 s, then twice as long each time, at most an hour.
FIRST_RETRY_SECONDS = 30
RETRY_GROWTH = 2
LONGEST_RETRY_SECONDS = SECONDS_PER_HOUR
# The end of a failed job's traceback kept in last_error, in characters.
ERROR_TEXT_KEPT = 4000
FINISHED_JOBS_KEPT_DAYS = 14


def task(name: str, *, slow: bool = False):
    """Register a task. ``slow=True`` runs it only when no other job is due."""

    def decorator(func):
        if name in _registry and _registry[name] is not func:
            raise ValueError(f"Task {name!r} registered twice")
        _registry[name] = func
        if slow:
            _slow.add(name)
        return func

    return decorator


def periodic(name: str, every_seconds: int):
    def decorator(func):
        if not any(p.name == name for p in _periodic):
            _periodic.append(Periodic(name, every_seconds, func))
        return func

    return decorator


def registered_tasks() -> dict[str, Callable[..., None]]:
    return dict(_registry)


def periodic_tasks() -> list[Periodic]:
    return list(_periodic)


def enqueue(name: str, *, delay_seconds: int = 0, **payload) -> Job | None:
    """Queue a job. With JOBS_RUN_INLINE the task runs immediately instead."""
    if name not in _registry:
        raise KeyError(f"Unknown task {name!r}")
    if settings.JOBS_RUN_INLINE:
        _registry[name](**payload)
        return None
    return Job.objects.create(
        task=name,
        payload=payload,
        run_after=timezone.now() + timedelta(seconds=delay_seconds),
    )


def _backoff(attempts: int) -> timedelta:
    """The wait before the next attempt: 30 s, then doubling, at most an hour.
    A mail server's hiccup is over quickly; one that stays down is not hammered."""
    return timedelta(
        seconds=min(FIRST_RETRY_SECONDS * (RETRY_GROWTH ** (attempts - 1)), LONGEST_RETRY_SECONDS)
    )


def claim_next() -> Job | None:
    """Atomically move one due job to RUNNING and return it.

    Due jobs run in the order they became due, except that slow tasks wait
    until no other job is due. Each group keeps its own order.
    """
    now = timezone.now()
    with transaction.atomic():
        slow = Case(
            When(task__in=sorted(_slow) or [""], then=Value(1)),
            default=Value(0),
            output_field=IntegerField(),
        )
        job = (
            Job.objects.select_for_update(skip_locked=True)
            .filter(status=Job.Status.QUEUED, run_after__lte=now)
            .order_by(slow, "run_after", "id")
            .first()
        )
        if job is None:
            return None
        job.status = Job.Status.RUNNING
        job.locked_at = now
        job.attempts += 1
        job.save(update_fields=["status", "locked_at", "attempts"])
        return job


def execute(job: Job) -> None:
    func = _registry.get(job.task)
    try:
        if func is None:
            raise KeyError(f"Unknown task {job.task!r}")
        func(**job.payload)
    except Exception:
        job.last_error = traceback.format_exc()[-ERROR_TEXT_KEPT:]
        if job.attempts >= job.max_attempts:
            job.status = Job.Status.FAILED
            job.finished_at = timezone.now()
            # alert_source: emailed to OPERATOR_EMAIL (operations/error_alerts.py).
            logger.error(
                "Job %s failed permanently",
                job,
                exc_info=True,
                extra={"alert_source": f"job {job.task}"},
            )
        else:
            job.status = Job.Status.QUEUED
            job.run_after = timezone.now() + _backoff(job.attempts)
            logger.warning("Job %s failed, will retry", job)
        job.locked_at = None
        job.save(update_fields=["status", "run_after", "last_error", "locked_at", "finished_at"])
        return
    job.status = Job.Status.DONE
    job.finished_at = timezone.now()
    job.locked_at = None
    # Payloads may contain identifiers of personal data; keep finished rows lean.
    job.payload = {}
    job.save(update_fields=["status", "finished_at", "locked_at", "payload"])


def run_once() -> bool:
    """Run one due job. Returns True if a job was processed."""
    job = claim_next()
    if job is None:
        return False
    execute(job)
    return True


def status_after_worker_died(attempts: int, max_attempts: int) -> str:
    """A job whose worker died while running it goes back to the queue while it
    has attempts left. Each claim counts as an attempt, so a job that kills its
    worker (out of memory on one photo) cannot run for ever."""
    return Job.Status.QUEUED if attempts < max_attempts else Job.Status.FAILED


def requeue_stale() -> int:
    """Put back jobs whose worker died while running them, and fail the ones
    that have used their attempts. Returns how many were put back."""
    now = timezone.now()
    requeued = 0
    with transaction.atomic():
        stale = Job.objects.select_for_update(skip_locked=True).filter(
            status=Job.Status.RUNNING, locked_at__lt=now - STALE_LOCK
        )
        for job in stale:
            job.status = status_after_worker_died(job.attempts, job.max_attempts)
            job.locked_at = None
            if job.status == Job.Status.QUEUED:
                requeued += 1
            else:
                job.finished_at = now
                job.last_error = f"The worker stopped while running it, {job.attempts} times."
                logger.error(
                    "Job %s (id %s) failed permanently: the worker stopped while running it, "
                    "%s times",
                    job.task,
                    job.pk,
                    job.attempts,
                    extra={"alert_source": f"job {job.task} (the worker stopped)"},
                )
            job.save(update_fields=["status", "locked_at", "finished_at", "last_error"])
    return requeued


def purge_finished(older_than_days: int = FINISHED_JOBS_KEPT_DAYS) -> int:
    cutoff = timezone.now() - timedelta(days=older_than_days)
    deleted, _ = Job.objects.filter(
        status__in=[Job.Status.DONE, Job.Status.FAILED], finished_at__lt=cutoff
    ).delete()
    return deleted
