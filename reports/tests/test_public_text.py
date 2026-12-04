"""reports/public_text.py: what the public free-text fields of a report may not hold."""

from django.test import SimpleTestCase

from reports.public_text import contains_phone, refused_reasons


class RefusedReasonsTests(SimpleTestCase):
    def test_ordinary_croatian_text_is_published(self):
        """Ages, weights, house numbers, postcodes and dates are how people describe a cat."""
        for text in (
            "",
            "Ima 2 godine i 5 kg, rođena 2022.",
            "Ilica 5",
            "Ul. grada Vukovara 269d, 10000 Zagreb",
            "Nestala 4.12.2026. oko 18:30, kućni broj 12, kat 3, stan 15",
            "Nestala 04. 12. 2026.",
            "Ogrlica 30 cm, šapa ozlijeđena, žuta mrlja na leđima",
            "Udruga Mačji kutak d.o.o.",
            "Mislim da je pobjegla prema parku.Tamo je često",
        ):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), [])

    def test_a_link_is_refused(self):
        """A link leads people off the site, where no warning follows them."""
        for text in ("Više na www.example.com", "pogledaj bit.ly/macka", "https://wa.me/38591"):
            with self.subTest(text=text):
                self.assertEqual(refused_reasons(text), ["url"])

    def test_an_iban_is_refused(self):
        """A bank account in the description asks strangers for money with no warning shown."""
        self.assertEqual(refused_reasons("Uplate na HR12 1001 0051 8630 0016 0"), ["iban"])
        self.assertEqual(refused_reasons("IBAN: HR12"), ["iban"])

    def test_the_reviewers_area_field_is_refused(self):
        """The fake report's area, shown on every card, held a phone number."""
        self.assertEqual(refused_reasons("Trešnjevka. NAGRADA! Zovi 095 000 0000"), ["phone"])


class ContainsPhoneTests(SimpleTestCase):
    def test_numbers_written_every_usual_way_are_found(self):
        """A number in a public field skips the tick, the kind check and the confirmed email."""
        for text in (
            "zovi 0911234567",
            "+385 91 778 1234",
            "091/778-1234",
            "tel 091 123 45 67",
            "Zagreb: 01 234 5678",
            "0 9 1 7 7 8 1 2 3 4",
            "060 123 456",
            "+44 20 7946 0958",
            "Zovi ０９１７７８１２３４",
            "091\u200b778\u200b1234",
        ):
            with self.subTest(text=text):
                self.assertTrue(contains_phone(text))

    def test_numbers_that_are_not_phones_are_not_found(self):
        """Only a valid number counts, so a chip-like run or a price is not a phone."""
        for text in (
            "385098765432101",
            "Nagrada 1000 eura",
            "1234 5678",
            "2026-12-04",
            "12/04/2026",
        ):
            with self.subTest(text=text):
                self.assertFalse(contains_phone(text))
