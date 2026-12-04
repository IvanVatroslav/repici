"""reports/nudges.py: the signed "still looking" and "home" links in reminder emails."""

import time
from unittest import mock

from django.test import SimpleTestCase, override_settings

from reports import nudges

DAY = 24 * 3600


@override_settings(NUDGE_LINK_MAX_AGE_DAYS=60)
class ActionTokenTests(SimpleTestCase):
    def test_a_token_does_its_own_action_on_its_own_report(self):
        """The link in the email must work, or the reminder is useless."""
        token = nudges.action_token("abc123", nudges.EXTEND)
        self.assertTrue(nudges.action_token_ok(token, "abc123", nudges.EXTEND))

    def test_a_still_looking_token_cannot_mark_the_animal_home(self):
        """A forwarded "still looking" link must not let anyone close the report."""
        token = nudges.action_token("abc123", nudges.EXTEND)
        self.assertFalse(nudges.action_token_ok(token, "abc123", nudges.RESOLVE))

    def test_a_token_does_nothing_on_another_report(self):
        """One owner's reminder link must not act on somebody else's report."""
        token = nudges.action_token("abc123", nudges.RESOLVE)
        self.assertFalse(nudges.action_token_ok(token, "xyz789", nudges.RESOLVE))

    def test_a_changed_token_is_refused(self):
        """The public id is in every page address; only the signature proves the email was read."""
        token = nudges.action_token("abc123", nudges.EXTEND)
        self.assertFalse(nudges.action_token_ok(token[:-1], "abc123", nudges.EXTEND))
        self.assertFalse(nudges.action_token_ok("abc123", "abc123", nudges.EXTEND))

    def test_a_token_stops_working_after_the_configured_days(self):
        """These links cannot be revoked one by one, so they expire (the owner's 60 days)."""
        token = nudges.action_token("abc123", nudges.EXTEND)
        now = time.time()
        with mock.patch("django.core.signing.time.time", return_value=now + 59 * DAY):
            self.assertTrue(nudges.action_token_ok(token, "abc123", nudges.EXTEND))
        with mock.patch("django.core.signing.time.time", return_value=now + 61 * DAY):
            self.assertFalse(nudges.action_token_ok(token, "abc123", nudges.EXTEND))
