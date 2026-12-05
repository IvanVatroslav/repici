"""jobs/queue.py: how long a failed job waits before its next attempt, and
what happens to a job whose worker died."""

from datetime import timedelta

from django.test import SimpleTestCase

from jobs.models import Job
from jobs.queue import _backoff, status_after_worker_died


class WorkerDiedTests(SimpleTestCase):
    def test_a_job_with_attempts_left_goes_back_to_the_queue(self):
        """A worker restarted by a deploy must not lose the job it was running."""
        self.assertEqual(status_after_worker_died(1, 5), Job.Status.QUEUED)
        self.assertEqual(status_after_worker_died(4, 5), Job.Status.QUEUED)

    def test_a_job_that_used_its_attempts_fails(self):
        """A job that kills its worker (out of memory) must not rerun every 15 minutes for ever."""
        self.assertEqual(status_after_worker_died(5, 5), Job.Status.FAILED)
        self.assertEqual(status_after_worker_died(6, 5), Job.Status.FAILED)


class BackoffTests(SimpleTestCase):
    def test_the_first_retry_comes_after_half_a_minute(self):
        """A mail server's hiccup is usually over in seconds; the owner's link should not wait."""
        self.assertEqual(_backoff(1), timedelta(seconds=30))

    def test_each_further_retry_waits_twice_as_long(self):
        """A server that stays down must not be hammered at a fixed rate."""
        self.assertEqual(_backoff(2), timedelta(seconds=60))
        self.assertEqual(_backoff(3), timedelta(seconds=120))
        self.assertEqual(_backoff(7), timedelta(seconds=1920))

    def test_the_wait_never_exceeds_an_hour(self):
        """Doubling without a cap would push a retry days away."""
        self.assertEqual(_backoff(8), timedelta(hours=1))
        self.assertEqual(_backoff(30), timedelta(hours=1))
