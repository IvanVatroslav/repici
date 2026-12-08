"""flags/decision.py: when flags hide a report, and what a kept report becomes."""

from datetime import UTC, datetime

from django.test import SimpleTestCase

from flags.decision import restored_status, should_hide
from reports.models import Status

THRESHOLD = 3
RESOLVED_AT = datetime(2026, 12, 1, tzinfo=UTC)


class ShouldHideTests(SimpleTestCase):
    def test_two_flags_are_not_enough(self):
        """Two people must not be able to take an honest report down."""
        self.assertFalse(should_hide(["a", "b"], cleared=False, threshold=THRESHOLD))

    def test_three_flags_from_two_networks_are_not_enough(self):
        """One person flagging again must not count as another person."""
        self.assertFalse(should_hide(["a", "b", "b"], cleared=False, threshold=THRESHOLD))

    def test_three_flags_from_three_networks_hide_the_report(self):
        """A scam report must leave the home page without waiting for a moderator."""
        self.assertTrue(should_hide(["a", "b", "c"], cleared=False, threshold=THRESHOLD))

    def test_more_networks_than_the_threshold_hide_it_too(self):
        """Flags that arrive at the same moment may jump past the exact number."""
        self.assertTrue(should_hide(["a", "b", "c", "d"], cleared=False, threshold=THRESHOLD))

    def test_a_report_a_moderator_cleared_is_never_hidden_again_by_flags(self):
        """The same group must not take a checked report down a second time."""
        self.assertFalse(should_hide(["a", "b", "c", "d"], cleared=True, threshold=THRESHOLD))

    def test_no_flags_hide_nothing(self):
        """A report nobody flagged stays up whatever the threshold."""
        self.assertFalse(should_hide([], cleared=False, threshold=1))

    def test_a_threshold_of_zero_turns_hiding_off(self):
        """FLAGS_TO_HIDE=0 means "only tell the moderators", not "hide everything"."""
        self.assertFalse(should_hide([], cleared=False, threshold=0))
        self.assertFalse(should_hide(["a", "b", "c"], cleared=False, threshold=0))


class RestoredStatusTests(SimpleTestCase):
    def test_a_report_that_was_never_resolved_is_active_again(self):
        """Keeping a wrongly flagged report must put it back on the list."""
        self.assertEqual(restored_status(None), Status.ACTIVE)

    def test_a_resolved_report_stays_resolved(self):
        """An animal that is home must not be shown as missing again."""
        self.assertEqual(restored_status(RESOLVED_AT), Status.RESOLVED)
