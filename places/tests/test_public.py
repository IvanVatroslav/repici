"""places/public.py: what a place says about how it is known, the counties offered and the
"open and closed as of" line."""

from dataclasses import replace
from datetime import date

from django.test import SimpleTestCase
from django.utils import translation

from places import opening
from places.public import PublicPlace, county_choices, known_line, shows_open_state

DAY = date(2026, 12, 3)
# An invented place; only its county and name matter here.
PLACE = PublicPlace(
    name="Probna ambulanta",
    kind="vet",
    kind_label="Veterinar",
    address="Izmišljena ulica 1, Zagreb",
    county="grad-zagreb",
    lat=45.81,
    lng=15.97,
    phone=None,
    website="",
    hours_note="",
    note="",
    is_phone_checked=False,
    checked_on=DAY,
    is_from_register=True,
    uses_register=True,
    known_line="",
    state=opening.UNKNOWN,
    state_line="",
    is_round_the_clock=False,
)


def croatian_line(**known) -> str:
    with translation.override("hr"):
        return known_line(checked_on=DAY, **known)


class KnownLineTests(SimpleTestCase):
    def test_a_phone_check_is_named_only_where_someone_phoned(self):
        """Only a place someone phoned says "Provjereno telefonom"."""
        self.assertEqual(
            croatian_line(is_phone_checked=True, is_from_register=False),
            "Provjereno telefonom: 3. 12. 2026.",
        )
        for from_register in (True, False):
            line = croatian_line(is_phone_checked=False, is_from_register=from_register)
            self.assertNotIn("telefonom", line)

    def test_a_place_nobody_phoned_says_where_it_is_known_from_and_to_call_first(self):
        """The register and the website lines name their source and say to call first."""
        self.assertEqual(
            croatian_line(is_phone_checked=False, is_from_register=True),
            "Prema Upisniku Ministarstva poljoprivrede, preuzeto 3. 12. 2026. "
            "Nazovi prije dolaska.",
        )
        self.assertEqual(
            croatian_line(is_phone_checked=False, is_from_register=False),
            "Prema njihovoj stranici, pročitano 3. 12. 2026. Nazovi prije dolaska.",
        )

    def test_the_line_is_in_the_page_language(self):
        """An English page gets the English line with an English date."""
        with translation.override("en"):
            line = known_line(is_phone_checked=True, is_from_register=False, checked_on=DAY)
        self.assertEqual(line, "Checked by phone on 3 Dec 2026")


class CountyChoicesTests(SimpleTestCase):
    def test_counties_with_a_place_are_offered_zagreb_first_then_by_name_with_counts(self):
        """Grad Zagreb comes first, the rest alphabetically, each with its number of places."""
        zadarska = replace(PLACE, county="zadarska")
        places = [
            zadarska,
            replace(PLACE, county="grad-zagreb"),
            replace(PLACE, county="bjelovarsko-bilogorska"),
            zadarska,
        ]
        with translation.override("hr"):
            offered = county_choices(places)
        self.assertEqual(
            offered,
            [
                ("grad-zagreb", "Grad Zagreb", 1),
                ("bjelovarsko-bilogorska", "Bjelovarsko-bilogorska županija", 1),
                ("zadarska", "Zadarska županija", places.count(zadarska)),
            ],
        )

    def test_no_place_means_no_county(self):
        """A county without a place is never offered."""
        self.assertEqual(county_choices([]), [])


class ShowsOpenStateTests(SimpleTestCase):
    def test_the_time_line_shows_only_when_a_place_is_known_open_or_closed(self):
        """Only "hours not confirmed" places: no "open and closed as of" line, it would be noise."""
        unknown = [PLACE, replace(PLACE, name="Druga")]
        self.assertFalse(shows_open_state(unknown))
        self.assertFalse(shows_open_state([]))
        for state in (opening.OPEN, opening.CLOSED):
            self.assertTrue(shows_open_state([*unknown, replace(PLACE, state=state)]))
