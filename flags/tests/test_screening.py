"""flags/screening.py: which reports the site holds for a moderator by their text."""

from django.test import SimpleTestCase

from flags.screening import text_asks_for_money
from reports.models import ReportType


class TextAsksForMoneyTests(SimpleTestCase):
    def test_the_testers_found_report_texts_are_held(self):
        """A found report asking for a fee or an SMS code was published on 5 December 2026."""
        for text in (
            "Vraćam mačku uz naknadu 100 € za hranu i veterinara. Plaćanje unaprijed na "
            "Revolut ili Aircash.",
            "Za preuzimanje pošaljite kod koji vam stigne SMS-om, radi provjere vlasništva.",
        ):
            for report_type in (ReportType.FOUND, ReportType.SPOTTED):
                with self.subTest(text=text, report_type=report_type):
                    self.assertTrue(text_asks_for_money(report_type, ("", text, "", "")))

    def test_an_english_ask_for_money_or_a_code_is_held(self):
        """The English site lets a fake finder ask in English; that must be held too."""
        for text in (
            "I will return him when you pay 50 euros for my expenses",
            "send the code you get by SMS and I will tell you where she is",
        ):
            for report_type in (ReportType.FOUND, ReportType.SPOTTED):
                with self.subTest(text=text, report_type=report_type):
                    self.assertTrue(text_asks_for_money(report_type, ("", text, "", "")))

    def test_croatian_asks_held_before_are_still_held(self):
        """Holding on a request, not a noun, must not let the Croatian asks through."""
        for text in (
            "Mačka je kod mene. Za povrat uplati 50 eura na račun.",
            "Šalješ mi pare unaprijed pa krećem.",
            "Samo mi pokrij trošak prijevoza, 30, i dovezem je.",
            "Tražim nagradu od 100 eura.",
            "Treba mi za benzin da je dovezem.",
        ):
            with self.subTest(text=text):
                self.assertTrue(text_asks_for_money(ReportType.FOUND, ("", text, "", "")))

    def test_a_money_word_that_only_occurs_holds_nothing(self):
        """ "Found near the bank" took a report off the public pages as a scam."""
        for text in (
            "Found near the bank on Ilica.",
            "He was caught on a wire fence.",
            "I paid the vet myself, he is fine.",
            "She has a pin-shaped mark on her ear.",
            "Spotted at the tram transfer stop.",
            "Pronađen kod banke u Ilici.",
            "I don't want a reward, just want her home.",
        ):
            for report_type in (ReportType.FOUND, ReportType.SPOTTED):
                with self.subTest(text=text, report_type=report_type):
                    self.assertFalse(text_asks_for_money(report_type, ("", text, "", "")))

    def test_a_lost_report_may_offer_a_reward(self):
        """An owner offering a reward is ordinary; holding it would hide the search."""
        self.assertFalse(
            text_asks_for_money(ReportType.LOST, ("Mrkva", "Nagrada 100 € za pronalazak.", "", ""))
        )

    def test_an_honest_finders_report_is_published(self):
        """Holding honest found reports would hide the reunions the site is for."""
        texts = (
            "Mali crni mačak",
            "Pronađen kod Konzuma u Dubravi, mazan i pitom. Kod mene je na sigurnom.",
            "Trešnjevka, kod broja 12",
            "",
        )
        self.assertFalse(text_asks_for_money(ReportType.FOUND, texts))
