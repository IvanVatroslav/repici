"""core/search_engines.py: which addresses of an open page search engines may index."""

from django.test import SimpleTestCase

from core.search_engines import is_open_address


class OpenAddressTests(SimpleTestCase):
    def test_the_plain_address_read_with_get_or_head_is_open(self):
        """The list, the map and the forms are meant to be found at their own address."""
        self.assertTrue(is_open_address("GET", ""))
        self.assertTrue(is_open_address("HEAD", ""))

    def test_a_filtered_or_later_page_is_not_open(self):
        """Every filter and page number would be another copy of the list in results."""
        self.assertFalse(is_open_address("GET", "vrsta=cat"))
        self.assertFalse(is_open_address("GET", "stranica=2"))

    def test_a_sent_form_is_not_open(self):
        """A form's answer (errors, a result) is never a page to index."""
        self.assertFalse(is_open_address("POST", ""))
