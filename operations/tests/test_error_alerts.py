"""operations/error_alerts.py: what an error alert email may carry, and when two errors are one."""

import sys
from datetime import UTC, datetime
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase
from django.urls import resolve

from operations.error_alerts import alert_text, describe, route_of_request, same_error_key

WHEN = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
OWNER_TOKEN = "Zt9qLmX3vKpR7sW2yB8nC4dF6gH1jA5e"  # noqa: S105  gitleaks:allow (an invented link token)
OWNER_PATH = f"/oglas/qd7jm85nwv/vlasnik/{OWNER_TOKEN}/"
POSTER_ADDRESS = "ana.k.privatna7781@example.test"


def _store_report(email: str) -> None:
    raise ValueError(f'duplicate key value (email)=("{email}") violates unique constraint')


def _caught(func, *args):
    try:
        func(*args)
    except Exception:
        return sys.exc_info()
    raise AssertionError("expected an exception")


def _first_line_error() -> None:
    raise KeyError("first")


def _second_line_error() -> None:
    raise KeyError("second")


class AlertTextTests(SimpleTestCase):
    def test_the_alert_names_the_route_and_class_but_not_the_message_or_the_path(self):
        """A database error quotes the poster's address; an owner link has a token in its path."""
        what = route_of_request(resolve(OWNER_PATH))
        alert = describe(
            WHEN, what, _caught(_store_report, POSTER_ADDRESS), Path(settings.BASE_DIR)
        )
        text = alert_text(alert)
        self.assertNotIn(POSTER_ADDRESS, text)
        self.assertNotIn(OWNER_TOKEN, text)
        self.assertNotIn("qd7jm85nwv", text)
        self.assertIn("reports:owner_token:", text)
        self.assertIn("builtins.ValueError", text)
        self.assertIn("operations/tests/test_error_alerts.py", text)
        self.assertIn("_store_report", text)


class SameErrorKeyTests(SimpleTestCase):
    def test_the_same_error_again_has_the_same_key_and_another_place_another(self):
        """A broken page sends one email an hour, not one per visitor, and hides no other error."""
        base = Path(settings.BASE_DIR)
        first = describe(WHEN, "request a", _caught(_first_line_error), base)
        again = describe(WHEN, "request b", _caught(_first_line_error), base)
        other = describe(WHEN, "request a", _caught(_second_line_error), base)
        self.assertEqual(same_error_key(first), same_error_key(again))
        self.assertNotEqual(same_error_key(first), same_error_key(other))
        self.assertIn("_first_line_error", same_error_key(first))

    def test_an_error_without_a_traceback_is_keyed_by_where_it_happened(self):
        """A job whose worker died has no exception; two such jobs must not share one email."""
        one = describe(WHEN, "job reports.send_owner_link (the worker stopped)", None, Path("."))
        two = describe(WHEN, "job alerts.send_alert (the worker stopped)", None, Path("."))
        self.assertNotEqual(same_error_key(one), same_error_key(two))
