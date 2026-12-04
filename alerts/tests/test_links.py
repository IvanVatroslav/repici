"""alerts/links.py: the one-click unsubscribe token in alert emails."""

import time
from unittest import mock

from django.test import SimpleTestCase

from alerts.links import unsubscribe_token, unsubscribe_token_ok
from core.links import sign
from reports import nudges

TEN_YEARS = 10 * 365 * 24 * 3600


class UnsubscribeTokenTests(SimpleTestCase):
    def test_the_token_stops_its_own_subscription(self):
        """One click in the email must be enough; that is what List-Unsubscribe promises."""
        self.assertTrue(unsubscribe_token_ok(unsubscribe_token("sub111"), "sub111"))

    def test_the_token_cannot_stop_another_subscription(self):
        """Subscription ids appear in addresses; a subscriber must not stop a neighbour's alerts."""
        self.assertFalse(unsubscribe_token_ok(unsubscribe_token("sub111"), "sub222"))

    def test_a_made_up_token_is_refused(self):
        """Without the signature anyone who guesses an id could unsubscribe its owner."""
        self.assertFalse(unsubscribe_token_ok("sub111", "sub111"))

    def test_a_token_signed_for_another_purpose_is_refused(self):
        """Every signed link uses one key; the salt keeps a reminder link from unsubscribing."""
        signed_as_reminder = sign({"s": "sub111"}, nudges.ACTION_SALT)
        self.assertFalse(unsubscribe_token_ok(signed_as_reminder, "sub111"))

    def test_the_token_never_expires(self):
        """The owner's decision: the stop link in an old alert email must always work."""
        token = unsubscribe_token("sub111")
        with mock.patch("django.core.signing.time.time", return_value=time.time() + TEN_YEARS):
            self.assertTrue(unsubscribe_token_ok(token, "sub111"))
