"""messaging/services.py, is_held: which messages wait for a moderator."""

from django.test import SimpleTestCase

from messaging.models import Role
from messaging.services import is_held

POSTER_REPORTED = frozenset({Role.POSTER})
BOTH_REPORTED = frozenset({Role.POSTER, Role.SENDER})


class IsHeldTests(SimpleTestCase):
    def test_the_other_side_is_held_after_a_report(self):
        """A reported sender kept writing to the person who reported him (5 December 2026)."""
        self.assertTrue(is_held(POSTER_REPORTED, Role.SENDER))
        self.assertTrue(is_held(frozenset({Role.SENDER}), Role.POSTER))

    def test_the_reporter_and_an_unreported_conversation_go_through(self):
        """Holding the reporter's own words or every message would cut honest people off."""
        self.assertFalse(is_held(POSTER_REPORTED, Role.POSTER))
        self.assertFalse(is_held(frozenset(), Role.SENDER))

    def test_reporting_back_does_not_lift_the_hold(self):
        """A reported writer lifted his hold by reporting the owner back (5 December 2026)."""
        self.assertTrue(is_held(BOTH_REPORTED, Role.SENDER))
        self.assertTrue(is_held(BOTH_REPORTED, Role.POSTER))
