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
