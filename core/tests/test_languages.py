"""core/languages.py: when a page offers its twin in the other language."""

from django.test import SimpleTestCase

from core.languages import suggested_language


class SuggestionTests(SimpleTestCase):
    def test_a_croatian_page_offers_english_to_a_browser_that_ranks_english_first(self):
        """A visitor whose browser asks for English first should find the English page."""
        self.assertEqual(suggested_language("en-GB,en;q=0.9,hr;q=0.8", "hr"), "en")

    def test_a_croatian_page_offers_english_when_croatian_is_not_asked_for(self):
        """A German browser reads English sooner than Croatian."""
        self.assertEqual(suggested_language("de-DE,de;q=0.9", "hr"), "en")
        self.assertEqual(suggested_language("en;q=0.5,hr;q=0", "hr"), "en")

    def test_a_croatian_browser_is_offered_nothing_on_a_croatian_page(self):
        """Most visitors are Croatian: the line must not show to them."""
        self.assertIsNone(suggested_language("hr-HR,hr;q=0.9,en-US;q=0.8,en;q=0.7", "hr"))

    def test_an_english_page_offers_croatian_only_when_croatian_ranks_higher(self):
        """An English reader is never sent back; a Croatian browser on an /en/ link is."""
        self.assertEqual(suggested_language("hr,en;q=0.5", "en"), "hr")
        self.assertIsNone(suggested_language("en-GB,hr;q=0.5", "en"))
        self.assertIsNone(suggested_language("de", "en"))

    def test_no_header_or_a_broken_one_offers_nothing(self):
        """Crawlers and scripts send no Accept-Language: no line for them."""
        for header in ("", "*", ";;;"):
            self.assertIsNone(suggested_language(header, "hr"), header)
