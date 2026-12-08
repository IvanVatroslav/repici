"""places/filters.py: the county in the address and how many places a list shows."""

from django.http import QueryDict
from django.test import SimpleTestCase

from places.filters import FIRST_SHOWN, PlaceFilter, shown_count

MORE_THAN_FIRST_SHOWN = 15


class CountyFilterTests(SimpleTestCase):
    def test_a_county_code_is_read_and_written_back(self):
        """?zupanija= with a known code filters and survives the map data's address."""
        chosen = PlaceFilter.from_query(QueryDict("zupanija=licko-senjska"))
        self.assertEqual(chosen.county, "licko-senjska")
        self.assertTrue(chosen.is_set)
        self.assertEqual(chosen.query_string, "zupanija=licko-senjska")

    def test_an_unknown_county_means_not_filtered(self):
        """A mistyped or made-up county is ignored, never guessed."""
        for raw in ("lika", "Grad Zagreb", "grad-zagreb/", ""):
            chosen = PlaceFilter.from_query(QueryDict(f"zupanija={raw}"))
            self.assertEqual((chosen.county, chosen.is_set), ("", False), raw)


class ShownCountTests(SimpleTestCase):
    def test_a_list_shows_the_first_few_unless_asked_for_more(self):
        """No ?broj=, or one that is not a plain number, shows FIRST_SHOWN places."""
        for raw in (None, "", "abc", "-5", "²", "1.5", "99999"):
            self.assertEqual(shown_count(raw), FIRST_SHOWN, raw)

    def test_more_is_never_fewer_than_the_first_few(self):
        """?broj= is taken as asked, but never below FIRST_SHOWN."""
        self.assertEqual(shown_count(str(MORE_THAN_FIRST_SHOWN)), MORE_THAN_FIRST_SHOWN)
        self.assertEqual(shown_count("2"), FIRST_SHOWN)
        self.assertEqual(shown_count("0"), FIRST_SHOWN)
