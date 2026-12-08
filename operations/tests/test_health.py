"""operations/health.py: what the health address answers an uptime checker."""

from datetime import timedelta
from http import HTTPStatus

from django.test import SimpleTestCase

from operations.health import WORKER_SILENT_AFTER, verdict

UNAVAILABLE = HTTPStatus.SERVICE_UNAVAILABLE
OK = HTTPStatus.OK
A_FEW_SECONDS = timedelta(seconds=5)
HALF_A_MINUTE = timedelta(seconds=30)


class VerdictTests(SimpleTestCase):
    def test_a_database_that_does_not_answer_is_reported_first(self):
        """Without the database nothing works, whatever the worker last did."""
        self.assertEqual(verdict(False, A_FEW_SECONDS), (UNAVAILABLE, "database"))

    def test_a_worker_that_never_ran_or_went_silent_is_reported(self):
        """No emails, no expiry and no retention run without the worker's periodic tasks."""
        self.assertEqual(verdict(True, None), (UNAVAILABLE, "worker"))
        self.assertEqual(
            verdict(True, WORKER_SILENT_AFTER + timedelta(seconds=1)), (UNAVAILABLE, "worker")
        )

    def test_a_recent_heartbeat_is_healthy_up_to_the_limit(self):
        """A checker must not page anyone while the worker is merely between two runs."""
        self.assertEqual(verdict(True, HALF_A_MINUTE), (OK, "ok"))
        self.assertEqual(verdict(True, WORKER_SILENT_AFTER), (OK, "ok"))
