from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from jobs import queue
from jobs.models import Job
from reports.models import Report

from .conftest import post_report

pytestmark = pytest.mark.django_db

calls = []


@queue.task("tests.record")
def record_task(value):
    calls.append(value)


@queue.task("tests.fail")
def failing_task():
    raise RuntimeError("nope")


@pytest.fixture
def queued(settings):
    settings.JOBS_RUN_INLINE = False
    calls.clear()


def test_enqueue_stores_job_and_worker_runs_it(queued):
    job = queue.enqueue("tests.record", value=7)
    assert Job.objects.get(pk=job.pk).status == "queued"
    assert calls == []
    assert queue.run_once() is True
    job.refresh_from_db()
    assert calls == [7]
    assert job.status == "done" and job.payload == {}
    assert queue.run_once() is False


def test_delayed_jobs_wait(queued):
    queue.enqueue("tests.record", value=1, delay_seconds=3600)
    assert queue.run_once() is False


def test_failures_retry_then_fail(queued):
    job = queue.enqueue("tests.fail")
    Job.objects.filter(pk=job.pk).update(max_attempts=2)
    assert queue.run_once()
    job.refresh_from_db()
    assert job.status == "queued" and job.attempts == 1 and "RuntimeError" in job.last_error
    Job.objects.filter(pk=job.pk).update(run_after=timezone.now())
    assert queue.run_once()
    job.refresh_from_db()
    assert job.status == "failed"


def test_unknown_task_name_is_rejected():
    with pytest.raises(KeyError):
        queue.enqueue("does.not.exist")


def test_stale_running_jobs_are_requeued(queued):
    job = queue.enqueue("tests.record", value=1)
    Job.objects.filter(pk=job.pk).update(
        status="running", locked_at=timezone.now() - timedelta(hours=1)
    )
    assert queue.requeue_stale() == 1


def test_owner_email_goes_through_the_queue(client, queued):
    assert post_report(client, "spotted").status_code == 302
    assert not mail.outbox
    job = Job.objects.get(task="reports.send_owner_link")
    call_command("run_worker", "--once")
    job.refresh_from_db()
    assert job.status == "done"
    assert len(mail.outbox) == 1


def test_worker_runs_periodic_expiry(queued):
    from reports.geo import make_point

    report = Report.objects.create(
        report_type="lost",
        species="cat",
        event_at=timezone.now(),
        location=make_point(45.81, 15.97),
    )
    Report.objects.filter(pk=report.pk).update(expires_at=timezone.now() - timedelta(days=1))
    call_command("run_worker", "--once")
    report.refresh_from_db()
    assert report.status == "expired"
