"""core/languages.py: the switch on a page that did not resolve."""

from django.test import SimpleTestCase

from core.languages import unresolved_twin


class UnresolvedTwinTests(SimpleTestCase):
    def test_a_not_found_page_switches_to_the_same_address_in_the_other_language(self):
        """The switch on a 404 must not send a person to the other language's home page."""
        self.assertEqual(unresolved_twin("/nepostoji/", "hr"), "/en/nepostoji/")
        self.assertEqual(unresolved_twin("/en/nepostoji/", "en"), "/nepostoji/")

    def test_the_switch_never_becomes_a_link_to_another_site(self):
        """ "/en//evil.example" must not turn into the protocol-relative "//evil.example"."""
        self.assertEqual(unresolved_twin("/en//evil.example/", "en"), "/evil.example/")
