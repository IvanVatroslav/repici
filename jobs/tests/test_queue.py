"""jobs/queue.py: how long a failed job waits before its next attempt, and
what happens to a job whose worker died."""

from datetime import timedelta

from django.test import SimpleTestCase

from jobs.models import Job
from jobs.queue import _backoff, status_after_worker_died

MAX_ATTEMPTS = 5
SECOND_ATTEMPT = 2
THIRD_ATTEMPT = 3
SEVENTH_ATTEMPT = 7
# The first attempt whose doubled wait (64 minutes) would pass the hour.
EIGHTH_ATTEMPT = 8
MANY_ATTEMPTS = 30
FIRST_WAIT = timedelta(seconds=30)
SECOND_WAIT = timedelta(minutes=1)
THIRD_WAIT = timedelta(minutes=2)
SEVENTH_WAIT = timedelta(minutes=32)
LONGEST_WAIT = timedelta(hours=1)


class WorkerDiedTests(SimpleTestCase):
    def test_a_job_with_attempts_left_goes_back_to_the_queue(self):
        """A worker restarted by a deploy must not lose the job it was running."""
        self.assertEqual(status_after_worker_died(1, MAX_ATTEMPTS), Job.Status.QUEUED)
        self.assertEqual(
            status_after_worker_died(MAX_ATTEMPTS - 1, MAX_ATTEMPTS), Job.Status.QUEUED
        )

    def test_a_job_that_used_its_attempts_fails(self):
        """A job that kills its worker (out of memory) must not rerun every 15 minutes for ever."""
        self.assertEqual(status_after_worker_died(MAX_ATTEMPTS, MAX_ATTEMPTS), Job.Status.FAILED)
        self.assertEqual(
            status_after_worker_died(MAX_ATTEMPTS + 1, MAX_ATTEMPTS), Job.Status.FAILED
        )


class BackoffTests(SimpleTestCase):
    def test_the_first_retry_comes_after_half_a_minute(self):
        """A mail server's hiccup is usually over in seconds; the owner's link should not wait."""
        self.assertEqual(_backoff(1), FIRST_WAIT)

    def test_each_further_retry_waits_twice_as_long(self):
        """A server that stays down must not be hammered at a fixed rate."""
        self.assertEqual(_backoff(SECOND_ATTEMPT), SECOND_WAIT)
        self.assertEqual(_backoff(THIRD_ATTEMPT), THIRD_WAIT)
        self.assertEqual(_backoff(SEVENTH_ATTEMPT), SEVENTH_WAIT)

    def test_the_wait_never_exceeds_an_hour(self):
        """Doubling without a cap would push a retry days away."""
        self.assertEqual(_backoff(EIGHTH_ATTEMPT), LONGEST_WAIT)
        self.assertEqual(_backoff(MANY_ATTEMPTS), LONGEST_WAIT)
