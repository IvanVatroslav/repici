"""reports/donations.py: the Croatian IBAN and holder name shown for donations."""

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from reports import donations

IBAN = "HR1210010051863000160"


class IbanTests(SimpleTestCase):
    def assert_refused(self, raw: str, code: str) -> None:
        with self.assertRaises(ValidationError, msg=raw) as caught:
            donations.clean_iban(raw)
        self.assertEqual(caught.exception.code, code)

    def test_typed_with_spaces_or_in_lower_case_is_the_same_iban(self):
        """People copy an IBAN grouped in fours or type it in lower case; one form is stored."""
        for typed in (
            "hr12 1001 0051 8630 0016 0",
            " HR1210010051863000160\n",
            "Hr12\u00a010010051863000160",
        ):
            with self.subTest(typed=typed):
                self.assertEqual(donations.clean_iban(typed), IBAN)

    def test_dashes_dots_a_label_and_a_closing_full_stop_are_not_part_of_the_iban(self):
        """Copied from a bank statement or a sentence, a valid IBAN must not read as foreign."""
        for typed in (
            "HR12-1001-0051-8630-0016-0",
            "HR12.1001.0051.8630.0016.0",
            "IBAN: HR1210010051863000160",
            "iban hr12 1001 0051 8630 0016 0",
            "HR1210010051863000160.",
            "HR12\u200b1001\u200b0051863000160",
        ):
            with self.subTest(typed=typed):
                self.assertEqual(donations.clean_iban(typed), IBAN)

    def test_only_a_leading_label_is_dropped(self):
        """ "IBAN" is a label in front; anywhere else a letter still means a mistyped number."""
        self.assert_refused("HR12IBAN10010051863000160", "iban_not_croatian")
        self.assert_refused("HR121001005186300IBAN0160", "iban_not_croatian")

    def test_empty_stays_empty(self):
        """The IBAN is optional."""
        self.assertEqual(donations.clean_iban("   "), "")

    def test_a_mistyped_digit_is_caught_by_the_check_digits(self):
        """One wrong digit would send donations to a stranger's account."""
        self.assert_refused("HR1210010051863000161", "iban_check")

    def test_a_valid_foreign_iban_is_not_accepted(self):
        """Croatian IBANs only (the owner's decision): the site is for Zagreb."""
        self.assert_refused("DE89370400440532013000", "iban_not_croatian")
        # A Swiss IBAN also has 21 characters, all digits after the country code.
        self.assert_refused("CH9300762011623852957", "iban_not_croatian")

    def test_wrong_length_is_reported_as_not_croatian(self):
        """A dropped digit gets the message that says how long a Croatian IBAN is."""
        self.assert_refused(IBAN[:-1], "iban_not_croatian")
        self.assert_refused(IBAN + "0", "iban_not_croatian")

    def test_non_ascii_digits_are_refused(self):
        """Banks accept only plain digits, and the page shows the IBAN exactly as stored."""
        self.assert_refused("HR12１００１0051863000160", "iban_not_croatian")
        self.assert_refused("HR12١٠٠١0051863000160", "iban_not_croatian")

    def test_a_letter_in_the_number_is_refused(self):
        """A Croatian IBAN is HR and digits only; a letter O typed for a zero is a mistake."""
        self.assert_refused("HR121001005186300016O", "iban_not_croatian")

    def test_shown_grouped_in_fours(self):
        """Grouping is how IBANs are printed, and lets a reader compare it digit by digit."""
        self.assertEqual(donations.grouped(IBAN), "HR12 1001 0051 8630 0016 0")


class HolderTests(SimpleTestCase):
    def test_invisible_characters_are_removed_from_the_name(self):
        """A right-to-left override could make the name on the page read as another name."""
        self.assertEqual(donations.clean_holder("Ana \u202eAnić\u200b"), "Ana Anić")

    def test_spaces_and_line_breaks_become_one_space(self):
        """The name is printed on one line next to the IBAN."""
        self.assertEqual(
            donations.clean_holder("  Udruga \n  Šapa\t d.o.o. "), "Udruga Šapa d.o.o."
        )


class DonationForPagesTests(SimpleTestCase):
    def test_both_parts_are_needed(self):
        """An IBAN without a holder's name (or the reverse) is never shown."""
        self.assertIsNone(donations.donation_or_none(IBAN, ""))
        self.assertIsNone(donations.donation_or_none("", "Ana Anić"))

    def test_a_stored_iban_that_is_no_longer_valid_is_not_shown(self):
        """A value that slipped past the form must not be offered to donors."""
        self.assertIsNone(donations.donation_or_none("HR1210010051863000161", "Ana Anić"))

    def test_a_valid_pair_is_shown_grouped(self):
        """The page gets the IBAN ready for print and the name as stored."""
        donation = donations.donation_or_none(IBAN, "Ana Anić")
        self.assertEqual(
            (donation.iban, donation.grouped, donation.holder),
            (IBAN, "HR12 1001 0051 8630 0016 0", "Ana Anić"),
        )
