"""jobs/queue.py: how long a failed job waits before its next attempt."""

from datetime import timedelta

from django.test import SimpleTestCase

from jobs.queue import _backoff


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
