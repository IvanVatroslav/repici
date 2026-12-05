"""core/site_donation.py: the DONATION_* settings behind the support page."""

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from core.site_donation import host_of, read_site_donation

# Made-up accounts with valid check digits: one Croatian, one Lithuanian.
CROATIAN_IBAN = "HR1210010051863000160"
LITHUANIAN_IBAN = "LT121000011101001000"


class SiteDonationTests(SimpleTestCase):
    def assert_refused(self, variable: str, url=None, iban=None, recipient=None) -> None:
        with self.assertRaises(ImproperlyConfigured) as caught:
            read_site_donation(url, iban, recipient)
        self.assertIn(variable, str(caught.exception))

    def test_nothing_set_offers_no_support_page(self):
        """Unset or empty variables must leave the support page a 404, not an empty page."""
        for empty in (None, "", "  "):
            with self.subTest(empty=empty):
                self.assertFalse(read_site_donation(empty, empty, empty).is_offered)

    def test_a_payment_page_alone_offers_the_support_page(self):
        """An https address with a host is enough to show the page."""
        donation = read_site_donation(" https://example.org/doniraj ", None, None)
        self.assertEqual(donation.url, "https://example.org/doniraj")
        self.assertTrue(donation.is_offered)

    def test_only_an_https_address_with_a_host_is_accepted(self):
        """A plain http, javascript: or hostless link must stop the start, naming DONATION_URL."""
        for url in (
            "http://example.org/doniraj",
            "javascript:alert(1)",
            "https://",
            "example.org/doniraj",
            "https://bank.example@other.example/",
        ):
            with self.subTest(url=url):
                self.assert_refused("DONATION_URL", url=url)

    def test_the_named_host_is_the_host_the_link_opens(self):
        """The line under the button must name where the reader is sent."""
        self.assertEqual(host_of("https://ko-fi.example.org/repici?x=1"), "ko-fi.example.org")

    def test_an_iban_from_any_country_is_stored_without_spaces(self):
        """The owner's account may be abroad; it is kept compact and in capitals."""
        for typed, stored in (
            ("hr12 1001 0051 8630 0016 0", CROATIAN_IBAN),
            ("LT12 1000 0111 0100 1000", LITHUANIAN_IBAN),
        ):
            with self.subTest(typed=typed):
                donation = read_site_donation(None, typed, "Ivo Ivić")
                self.assertEqual(donation.iban, stored)
                self.assertTrue(donation.is_offered)

    def test_an_iban_with_wrong_check_digits_is_refused(self):
        """One mistyped digit must stop the start instead of sending money astray."""
        self.assert_refused("DONATION_IBAN", iban="HR1210010051863000161", recipient="Ivo Ivić")

    def test_iban_and_recipient_come_only_together(self):
        """An account without a name, or a name without an account, is a mistake."""
        self.assert_refused("DONATION_RECIPIENT", iban=CROATIAN_IBAN)
        self.assert_refused("DONATION_IBAN", recipient="Ivo Ivić")

    def test_the_recipient_loses_invisible_characters(self):
        """A copied name must read on the page as it is stored."""
        donation = read_site_donation(None, CROATIAN_IBAN, " Ivo​  Ivić‮ ")
        self.assertEqual(donation.recipient, "Ivo Ivić")
