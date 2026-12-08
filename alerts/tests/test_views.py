"""alerts/views.py: how the signup page says the alerts' interval."""

from django.test import SimpleTestCase

from alerts.views import interval_words
from core.dates import SECONDS_PER_HOUR, SECONDS_PER_MINUTE

NINETY_MINUTES = 90 * SECONDS_PER_MINUTE


class IntervalWordsTests(SimpleTestCase):
    def test_whole_hours_are_said_in_hours(self):
        """The production hour must read "one email an hour", not "every 60 minutes"."""
        self.assertEqual(
            interval_words(SECONDS_PER_HOUR), {"interval_hours": 1, "interval_minutes": None}
        )

    def test_part_hours_and_short_intervals_are_said_in_minutes(self):
        """90 minutes is not a whole number of hours; under a minute still reads one minute."""
        self.assertEqual(
            interval_words(NINETY_MINUTES), {"interval_hours": None, "interval_minutes": 90}
        )
        self.assertEqual(interval_words(1), {"interval_hours": None, "interval_minutes": 1})
