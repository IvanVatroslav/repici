"""reports/home_count.py: which reports count as home, and when the number shows."""

from datetime import UTC, date, datetime

from django.test import SimpleTestCase

from reports.home_count import counts_as_home, month_of, shown

HOME = {
    "report_type": "lost",
    "status": "resolved",
    "outcome": "home",
    "hidden_at": None,
    "address_confirmed": True,
}
HIDDEN_AT = datetime(2026, 12, 1, tzinfo=UTC)
THRESHOLD = 5
FIRST_OF_DECEMBER = date(2026, 12, 1)
LAST_OF_DECEMBER = date(2026, 12, 31)


class CountsAsHomeTests(SimpleTestCase):
    def test_a_confirmed_lost_report_ended_home_counts(self):
        """The one case the about page's sentence is about."""
        self.assertTrue(counts_as_home(**HOME))

    def test_an_unconfirmed_poster_does_not_count(self):
        """Anyone can type an address; only a confirmed one is a real poster."""
        self.assertFalse(counts_as_home(**{**HOME, "address_confirmed": False}))

    def test_a_report_moderation_ever_hid_does_not_count(self):
        """A fake report put back later must not lift the number."""
        self.assertFalse(counts_as_home(**{**HOME, "hidden_at": HIDDEN_AT}))

    def test_only_the_home_outcome_of_a_resolved_report_counts(self):
        """ "Closed" says nothing about the animal; active, expired or checked is no ending."""
        self.assertFalse(counts_as_home(**{**HOME, "outcome": "closed"}))
        for status in ("active", "expired", "hidden", "review"):
            self.assertFalse(counts_as_home(**{**HOME, "status": status}), status)

    def test_a_sighting_never_counts(self):
        """Nobody gets a spotted animal home by closing the report."""
        self.assertFalse(counts_as_home(**{**HOME, "report_type": "spotted"}))
        self.assertTrue(counts_as_home(**{**HOME, "report_type": "found"}))


class ShownTests(SimpleTestCase):
    def test_the_number_shows_from_the_threshold_on(self):
        """The first days must not print "1 pet is back home"."""
        self.assertIsNone(shown(THRESHOLD - 1, THRESHOLD))
        self.assertEqual(shown(THRESHOLD, THRESHOLD), THRESHOLD)

    def test_the_month_is_its_first_day(self):
        """Every day of a month lands in the same tally row."""
        self.assertEqual(month_of(LAST_OF_DECEMBER), FIRST_OF_DECEMBER)
