"""messaging/services.py, is_held: which messages wait for a moderator."""

from django.test import SimpleTestCase

from messaging.models import Role
from messaging.services import is_held


class IsHeldTests(SimpleTestCase):
    def test_the_other_side_is_held_after_a_report(self):
        """A reported sender kept writing to the person who reported him (5 December 2026)."""
        self.assertTrue(is_held(True, Role.POSTER, Role.SENDER))
        self.assertTrue(is_held(True, Role.SENDER, Role.POSTER))

    def test_the_reporter_and_an_unreported_conversation_go_through(self):
        """Holding the reporter's own words or every message would cut honest people off."""
        self.assertFalse(is_held(True, Role.POSTER, Role.POSTER))
        self.assertFalse(is_held(False, "", Role.SENDER))
