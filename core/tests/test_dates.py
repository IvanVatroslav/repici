"""core/dates.py: dates in the page's language, Croatian exactly as before."""

from datetime import UTC, date, datetime

from django.test import SimpleTestCase
from django.utils import translation

from core import dates

# 19:11 in Zagreb, winter time.
EVENING = datetime(2026, 12, 4, 18, 11, tzinfo=UTC)
# 23:30 UTC is already the next day in Zagreb.
LATE = datetime(2026, 12, 4, 23, 30, tzinfo=UTC)
FIRST_OF_MARCH = date(2026, 3, 1)


class CroatianDateTests(SimpleTestCase):
    def test_croatian_reads_as_it_did_before_english_was_added(self):
        """Croatian pages, posters, images and emails must not change by one character."""
        with translation.override("hr"):
            self.assertEqual(dates.day(EVENING), "4. 12.")
            self.assertEqual(dates.full_date(EVENING), "4. 12. 2026.")
            self.assertEqual(dates.full_date_before_stop(EVENING), "4. 12. 2026")
            self.assertEqual(dates.date_and_time(EVENING), "4. 12. 2026. 19:11")
            self.assertEqual(dates.day_at_time(EVENING), "4. 12. u 19:11")


class EnglishDateTests(SimpleTestCase):
    def test_english_names_the_month(self):
        """ "4. 12." is the 12th of April to an American reader: English spells the month."""
        with translation.override("en"):
            self.assertEqual(dates.day(EVENING), "4 Dec")
            self.assertEqual(dates.full_date(EVENING), "4 Dec 2026")
            self.assertEqual(dates.date_and_time(EVENING), "4 Dec 2026, 19:11")
            self.assertEqual(dates.day_at_time(EVENING), "4 Dec at 19:11")

    def test_a_moment_is_shown_in_zagreb_time(self):
        """A report made at 00:30 in Zagreb must not say the day before."""
        with translation.override("en"):
            self.assertEqual(dates.day_at_time(LATE), "5 Dec at 00:30")

    def test_a_plain_date_is_shown_as_it_is(self):
        """A vet's "checked on" day has no time and no zone to convert."""
        with translation.override("en"):
            self.assertEqual(dates.full_date(FIRST_OF_MARCH), "1 Mar 2026")
