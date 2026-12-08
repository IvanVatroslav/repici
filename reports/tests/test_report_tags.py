"""reports/templatetags/report_tags.py: how long ago something happened, in Croatian."""

from datetime import UTC, datetime, timedelta

from django.test import SimpleTestCase
from django.utils import translation

from reports.templatetags.report_tags import ago

NOW = datetime(2026, 12, 4, 18, 30, tzinfo=UTC)
TWO_DAYS_AND_THREE_HOURS = timedelta(days=2, hours=3)
THREE_HOURS = timedelta(hours=3)
FIVE_HOURS = timedelta(hours=5)
TWENTY_ONE_MINUTES = timedelta(minutes=21)
FORTY_DAYS = timedelta(days=40)
UNDER_A_MINUTE = timedelta(seconds=20)


class AgoTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(translation.override("hr"))

    def test_only_the_largest_unit_is_said(self):
        """ "Prije 2 dana", never "prije 2 dana, 3 sata": the exact time follows it."""
        self.assertEqual(ago(NOW - TWO_DAYS_AND_THREE_HOURS, NOW), "prije 2\xa0dana")

    def test_the_unit_is_in_the_genitive_and_agrees_with_its_number(self):
        """ "Prije" takes the genitive: "1 sata", "3 sata", "5 sati", "21 minute"."""
        cases = {
            timedelta(hours=1): "prije 1\xa0sata",
            THREE_HOURS: "prije 3\xa0sata",
            FIVE_HOURS: "prije 5\xa0sati",
            TWENTY_ONE_MINUTES: "prije 21\xa0minute",
            FORTY_DAYS: "prije 1\xa0mjeseca",
        }
        for delta, text in cases.items():
            with self.subTest(delta=delta):
                self.assertEqual(ago(NOW - delta, NOW), text)

    def test_under_a_minute_is_just_now(self):
        """Never "prije 0 minuta" right after posting."""
        self.assertEqual(ago(NOW - UNDER_A_MINUTE, NOW), "upravo sada")
