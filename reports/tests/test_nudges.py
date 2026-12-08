"""reports/nudges.py: the signed "still looking" and "home" links in reminder emails."""

import time
from unittest import mock

from django.test import SimpleTestCase, override_settings

from core.dates import SECONDS_PER_DAY
from core.links import sign
from reports import nudges

MAX_AGE_DAYS = 60
OLD_RUN = 2


@override_settings(NUDGE_LINK_MAX_AGE_DAYS=MAX_AGE_DAYS)
class ActionTokenTests(SimpleTestCase):
    def test_a_token_does_its_own_action_on_its_own_report(self):
        """The link in the email must work, or the reminder is useless."""
        token = nudges.action_token("abc123", nudges.EXTEND, 0)
        self.assertEqual(nudges.check_action_token(token, "abc123", nudges.EXTEND, 0), nudges.VALID)

    def test_a_still_looking_token_cannot_mark_the_animal_home(self):
        """A forwarded "still looking" link must not let anyone close the report."""
        token = nudges.action_token("abc123", nudges.EXTEND, 0)
        self.assertEqual(
            nudges.check_action_token(token, "abc123", nudges.RESOLVE, 0), nudges.FORGED
        )

    def test_a_token_does_nothing_on_another_report(self):
        """One owner's reminder link must not act on somebody else's report."""
        token = nudges.action_token("abc123", nudges.RESOLVE, 0)
        self.assertEqual(
            nudges.check_action_token(token, "xyz789", nudges.RESOLVE, 0), nudges.FORGED
        )

    def test_a_changed_token_is_refused(self):
        """The public id is in every page address; only the signature proves the email was read."""
        token = nudges.action_token("abc123", nudges.EXTEND, 0)
        for changed in (token[:-1], "abc123"):
            self.assertEqual(
                nudges.check_action_token(changed, "abc123", nudges.EXTEND, 0), nudges.FORGED
            )

    def test_a_token_from_an_earlier_run_is_dead(self):
        """After a reactivation or fresh links, an old "home" link must not end the report again."""
        token = nudges.action_token("abc123", nudges.RESOLVE, OLD_RUN)
        self.assertEqual(
            nudges.check_action_token(token, "abc123", nudges.RESOLVE, OLD_RUN + 1), nudges.DEAD
        )

    def test_a_token_without_a_run_is_dead(self):
        """A link signed before runs existed must not count as run 0 and outlive a reactivation."""
        token = sign({"r": "abc123", "a": nudges.RESOLVE}, nudges.ACTION_SALT)
        self.assertEqual(nudges.check_action_token(token, "abc123", nudges.RESOLVE, 0), nudges.DEAD)

    def test_a_token_stops_working_after_the_configured_days(self):
        """An unused link from a forgotten email must not work for ever (the owner's 60 days)."""
        token = nudges.action_token("abc123", nudges.EXTEND, 0)
        now = time.time()
        with mock.patch(
            "django.core.signing.time.time", return_value=now + (MAX_AGE_DAYS - 1) * SECONDS_PER_DAY
        ):
            self.assertEqual(
                nudges.check_action_token(token, "abc123", nudges.EXTEND, 0), nudges.VALID
            )
        with mock.patch(
            "django.core.signing.time.time", return_value=now + (MAX_AGE_DAYS + 1) * SECONDS_PER_DAY
        ):
            self.assertEqual(
                nudges.check_action_token(token, "abc123", nudges.EXTEND, 0), nudges.DEAD
            )
