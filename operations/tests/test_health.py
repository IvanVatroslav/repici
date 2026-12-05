"""operations/health.py: what the health address answers an uptime checker."""

from datetime import timedelta

from django.test import SimpleTestCase

from operations.health import WORKER_SILENT_AFTER, verdict


class VerdictTests(SimpleTestCase):
    def test_a_database_that_does_not_answer_is_reported_first(self):
        """Without the database nothing works, whatever the worker last did."""
        self.assertEqual(verdict(False, timedelta(seconds=5)), (503, "database"))

    def test_a_worker_that_never_ran_or_went_silent_is_reported(self):
        """No emails, no expiry and no retention run without the worker's periodic tasks."""
        self.assertEqual(verdict(True, None), (503, "worker"))
        self.assertEqual(verdict(True, WORKER_SILENT_AFTER + timedelta(seconds=1)), (503, "worker"))

    def test_a_recent_heartbeat_is_healthy_up_to_the_limit(self):
        """A checker must not page anyone while the worker is merely between two runs."""
        self.assertEqual(verdict(True, timedelta(seconds=30)), (200, "ok"))
        self.assertEqual(verdict(True, WORKER_SILENT_AFTER), (200, "ok"))
