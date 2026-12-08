"""load_places: one record of the drafts file into an unpublished, unchecked place."""

from datetime import date, time

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from places.management.commands.load_places import place_from
from places.models import HolidayRule

MONDAY = 0
FRIDAY = 4
DAYS_IN_A_WEEK = 7
MONDAY_ROW = (MONDAY, time(8), time(20))
FRIDAY_NIGHT_ROW = (FRIDAY, time(22), time(6))
SOURCE_READ_ON = date(2026, 12, 6)
# A time written as a number, as a careless file might.
TIME_AS_A_NUMBER = 800
SPLIT_LATITUDE = 43.508
SPLIT_LONGITUDE = 16.44
VIENNA_LATITUDE = 48.2082
VIENNA_LONGITUDE = 16.3738

# An invented place; example.test is never a real host.
RECORD = {
    "key": "probna-ambulanta-test",
    "name": "Probna ambulanta Test",
    "kind": "vet",
    "address": "Izmišljena ulica 12, 10000 Zagreb",
    "county": "grad-zagreb",
    "latitude": 45.81,
    "longitude": 15.97,
    "phone": "+385 1 234 5678",
    "website": "https://ambulanta.example.test/",
    "is_round_the_clock": False,
    "holiday_rule": None,
    "hours": [
        {"weekday": MONDAY, "opens": "08:00", "closes": "20:00"},
        {"weekday": FRIDAY, "opens": "22:00", "closes": "06:00"},
    ],
    "sources": ["https://ambulanta.example.test/kontakt", "https://ambulanta.example.test/rv"],
    "source_read_on": "2026-12-06",
    "source_note": "Kontakt stranica navodi broj; blagdani se ne spominju.",
    "known_from": "website",
}


def changed(**fields) -> dict:
    return {**RECORD, **fields}


class PlaceFromRecordTests(SimpleTestCase):
    def test_a_record_becomes_an_unpublished_unchecked_draft_with_its_sources(self):
        """Every field of the file lands in its column, and nothing claims a phone check."""
        place, hours = place_from(RECORD)
        self.assertEqual(
            (place.import_key, place.name, place.kind, place.address, place.website),
            (
                "probna-ambulanta-test",
                "Probna ambulanta Test",
                "vet",
                "Izmišljena ulica 12, 10000 Zagreb",
                "https://ambulanta.example.test/",
            ),
        )
        self.assertEqual(
            (place.location.y, place.location.x), (RECORD["latitude"], RECORD["longitude"])
        )
        self.assertEqual(
            place.sources,
            "https://ambulanta.example.test/kontakt\nhttps://ambulanta.example.test/rv",
        )
        self.assertEqual(place.source_read_on, SOURCE_READ_ON)
        self.assertEqual(place.source_note, RECORD["source_note"])
        self.assertEqual(place.holiday_rule, HolidayRule.AS_SUNDAY)
        self.assertEqual(
            (place.is_published, place.last_checked, place.checked_by), (False, None, "")
        )
        self.assertEqual(
            [(row.weekday, row.opens, row.closes) for row in hours],
            [MONDAY_ROW, FRIDAY_NIGHT_ROW],
        )

    def test_a_record_without_its_point_is_a_draft_without_a_point(self):
        """The point may be missing from a website; then both coordinates are null."""
        place, _hours = place_from(changed(latitude=None, longitude=None))
        self.assertIsNone(place.location)

    def test_a_holiday_rule_the_site_states_is_kept(self):
        """A rule the website states replaces the default."""
        place, _hours = place_from(changed(holiday_rule="closed"))
        self.assertEqual(place.holiday_rule, HolidayRule.CLOSED)

    def assert_refused(self, record: dict, field: str):
        with self.assertRaises(ValidationError) as caught:
            place_from(record)
        self.assertEqual(list(caught.exception.message_dict), [field])

    def test_a_record_that_publishes_is_refused(self):
        """The file can never publish: only the admin does, after the call."""
        self.assert_refused(changed(published=True), "published")

    def test_a_record_that_claims_a_phone_check_is_refused(self):
        """The file can never claim a call: "Checked by phone" must stay true."""
        self.assert_refused(changed(last_checked="2026-12-06"), "last_checked")
        self.assert_refused(changed(checked_by="Netko"), "checked_by")

    def test_a_weekday_outside_the_week_is_refused(self):
        """Weekday 7, a word or a boolean is no day; the error names the row."""
        for weekday in (DAYS_IN_A_WEEK, -1, "1", True):
            with self.subTest(weekday=weekday):
                row = {"weekday": weekday, "opens": "08:00", "closes": "20:00"}
                self.assert_refused(changed(hours=[row]), "hours[0].weekday")

    def test_a_time_not_written_hh_mm_is_refused(self):
        """ "8:00", "24:00" or "08:00:00" is not the file's time."""
        for opens in ("8:00", "24:00", "08:00:00", TIME_AS_A_NUMBER):
            with self.subTest(opens=opens):
                row = {"weekday": 0, "opens": opens, "closes": "20:00"}
                self.assert_refused(changed(hours=[row]), "hours[0].opens")

    def test_one_coordinate_alone_is_refused(self):
        """Half a point would be stored as no point or a wrong one."""
        self.assert_refused(changed(longitude=None), "longitude")

    def test_a_point_in_split_is_kept_and_one_in_vienna_refused(self):
        """Places cover all of Croatia (PLACES_AREA_BBOX), never a point abroad."""
        place, _hours = place_from(changed(latitude=SPLIT_LATITUDE, longitude=SPLIT_LONGITUDE))
        self.assertEqual((place.location.y, place.location.x), (SPLIT_LATITUDE, SPLIT_LONGITUDE))
        vienna = changed(latitude=VIENNA_LATITUDE, longitude=VIENNA_LONGITUDE)
        self.assert_refused(vienna, "latitude")

    def test_a_record_without_its_county_or_what_it_is_known_from_is_refused(self):
        """Every place has a county, and its public line must know website from register."""
        self.assert_refused(changed(county=""), "county")
        record = dict(RECORD)
        del record["known_from"]
        self.assert_refused(record, "known_from")

    def test_the_county_and_what_it_is_known_from_land_in_their_columns(self):
        """A register record keeps its county and is shown with the register's line."""
        place, _hours = place_from(changed(county="istarska", known_from="register"))
        self.assertEqual((place.county, place.known_from), ("istarska", "register"))

    def test_a_field_the_file_does_not_have_is_refused(self):
        """The public notes are the owner's to write; a typo is never ignored."""
        self.assert_refused(changed(note="Javna napomena"), "note")
