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

    def test_a_number_from_any_country_with_plus_or_00_is_accepted(self):
        """English-speaking visitors bring numbers from home; "+" or "00" names the country."""
        cases = {
            "+44 7911 123456": "+447911123456",
            "0044 7911 123456": "+447911123456",
            "+49 151 23456789": "+4915123456789",
            "0049 151 23456789": "+4915123456789",
            "001 212 555 0123": "+12125550123",
            "+386 41 123 456": "+38641123456",
        }
        for typed, stored in cases.items():
            with self.subTest(typed=typed):
                self.assertEqual(phones.clean(typed), stored)

    def test_empty_stays_empty(self):
        """The phone is optional."""
        self.assertEqual(phones.clean("   "), "")

    def test_what_is_not_a_real_number_is_refused(self):
        """A number nobody can call is worse than none: a finder gives up after one try."""
        for typed in ("12345", "091 778 123", "112", "+385 91 778 1234 5678", "---"):
            with self.subTest(typed=typed):
                self.assert_refused(typed)

    def test_numbers_that_charge_the_caller_extra_are_refused(self):
        """A scammer with a 060 number would earn from every worried owner who calls."""
        for typed in (
            "060 123 456",  # Croatian premium rate
            "064 555 123",
            "+1 900 555 0100",  # North American premium rate
            "+979 123 456 789",  # international premium rate
            "072 123 456",  # Croatian "universal access", priced by its holder
            "+44 843 123 4567",  # British service number
            "075 123 456",  # personal number, forwarded at the caller's cost
            "+44 70 1234 5678",
        ):
            with self.subTest(typed=typed):
                with self.assertRaises(ValidationError) as caught:
                    phones.clean(typed)
                self.assertEqual(caught.exception.code, "phone_kind")

    def test_ordinary_and_free_numbers_are_accepted(self):
        """Mobiles, landlines and free 0800 lines cost the caller nothing unusual."""
        self.assertEqual(phones.clean("01 4567 890"), "+38514567890")
        self.assertEqual(phones.clean("0800 123 456"), "+385800123456")
        self.assertEqual(phones.clean("+1 212 555 0123"), "+12125550123")

    def test_letters_are_refused_instead_of_being_turned_into_digits(self):
        """libphonenumber reads "MACKA" as keypad digits; the poster never typed that number."""
        for typed in ("091 MACKA 12", "0800 PETS", "091 778 123a4", "nemam mobitel"):
            with self.subTest(typed=typed):
                with self.assertRaises(ValidationError) as caught:
                    phones.clean(typed)
                self.assertEqual(caught.exception.code, "phone_digits_only")

    def test_an_extension_is_refused_instead_of_being_dropped(self):
        """A tel: link cannot dial an extension, so the stored number would reach a switchboard."""
        for typed in (
            "091 778 1234 ext 5",
            "091 778 1234 x5",
            "091 778 1234 #5",
            "091 778 1234;ext=5",
        ):
            with self.subTest(typed=typed):
                with self.assertRaises(ValidationError) as caught:
                    phones.clean(typed)
                self.assertEqual(caught.exception.code, "phone_digits_only")

    def test_overlong_input_is_refused_before_it_is_read(self):
        """The field is free text from strangers; nothing longer than a number is parsed."""
        padded = "091" + " " * phones.MAX_INPUT_LENGTH + "7781234"
        self.assert_refused(padded)


class TextTests(SimpleTestCase):
    def test_a_foreign_number_in_free_text_is_found(self):
        """A number from abroad in a message must earn the same warning as a Croatian one."""
        for text in (
            "Text me on +44 7911 123456",
            "Call 0049 151 23456789 tonight",
            "+1 212 555 0123",
        ):
            with self.subTest(text=text):
                self.assertTrue(phones.text_contains_number(text))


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

    def test_a_stored_number_that_charges_extra_is_never_shown(self):
        """Rows saved before the check may hold a 060 number; it must get no call button."""
        for stored in ("+38560123456", "060 123 456", "+19005550100", "+38572123456"):
            with self.subTest(stored=stored):
                self.assertIsNone(phones.parse(stored))

    def test_a_stored_number_with_letters_or_an_extension_is_never_shown(self):
        """Old free text like "091 MACKA 12" must not become a number nobody typed."""
        self.assertIsNone(phones.parse("091 MACKA 12"))
        self.assertIsNone(phones.parse("091 778 1234 ext 5"))

    def test_an_old_free_text_number_that_cannot_be_read_is_never_shown(self):
        """Numbers stored before validation are free text; a broken one gets no call button."""
        self.assertIsNone(phones.parse("zovi navečer"))
        self.assertIsNone(phones.parse(""))
        self.assertIsNone(phones.parse(None))
