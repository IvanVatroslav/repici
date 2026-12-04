"""contacts/phones.py: reading, storing and showing phone numbers."""

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from contacts import phones

STORED = "+385917781234"


class CleanTests(SimpleTestCase):
    def assert_refused(self, typed: str) -> None:
        with self.assertRaises(ValidationError, msg=typed) as caught:
            phones.clean(typed)
        self.assertEqual(caught.exception.code, "phone")

    def test_every_way_of_writing_a_croatian_number_is_one_stored_number(self):
        """Croatia is assumed, so "091 ..." and "+385 91 ..." must not become two numbers."""
        for typed in (
            "091 778 1234",
            "0917781234",
            "091/778-1234",
            "+385 91 778 1234",
            "00385 91 778 1234",
            "  091 778 1234 ",
        ):
            with self.subTest(typed=typed):
                self.assertEqual(phones.clean(typed), STORED)

    def test_non_ascii_digits_are_stored_as_ascii(self):
        """A keyboard set to Arabic types other digits; the tel: link needs plain ones."""
        self.assertEqual(phones.clean("٠٩١ ٧٧٨ ١٢٣٤"), STORED)
        self.assertEqual(phones.clean("０９１ ７７８ １２３４"), STORED)

    def test_a_number_from_abroad_keeps_its_country(self):
        """Tourists lose pets in Zagreb too; their numbers must not be read as Croatian."""
        self.assertEqual(phones.clean("+44 20 7946 0958"), "+442079460958")

    def test_empty_stays_empty(self):
        """The phone is optional."""
        self.assertEqual(phones.clean("   "), "")

    def test_what_is_not_a_real_number_is_refused(self):
        """A number nobody can call is worse than none: a finder gives up after one try."""
        for typed in ("12345", "091 778 123", "nemam mobitel", "112", "+385 91 778 1234 5678"):
            with self.subTest(typed=typed):
                self.assert_refused(typed)

    def test_overlong_input_is_refused_before_it_is_read(self):
        """The field is free text from strangers; nothing longer than a number is parsed."""
        padded = "091" + " " * phones.MAX_INPUT_LENGTH + "7781234"
        self.assert_refused(padded)


class DisplayTests(SimpleTestCase):
    def test_a_croatian_number_is_shown_the_way_people_here_write_it(self):
        """A poster on a lamp post says "091 778 1234", not "+385917781234"."""
        self.assertEqual(phones.display(phones.parse(STORED)), "091 778 1234")

    def test_a_foreign_number_is_shown_with_its_country_code(self):
        """Without the country code a caller in Zagreb would dial a Croatian number."""
        self.assertEqual(phones.display(phones.parse("+442079460958")), "+44 20 7946 0958")

    def test_the_call_link_is_international(self):
        """A tel: link must work from a visitor's foreign SIM as well."""
        self.assertEqual(phones.tel_href(phones.parse("091 778 1234")), "tel:+385-91-778-1234")

    def test_an_old_free_text_number_that_cannot_be_read_is_never_shown(self):
        """Numbers stored before validation are free text; a broken one gets no call button."""
        self.assertIsNone(phones.parse("zovi navečer"))
        self.assertIsNone(phones.parse(""))
        self.assertIsNone(phones.parse(None))
