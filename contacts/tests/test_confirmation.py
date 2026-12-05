"""contacts/confirmation.py: when an emailed link confirms an address."""

from django.test import SimpleTestCase

from contacts.confirmation import link_confirms


class LinkConfirmsTests(SimpleTestCase):
    def test_a_link_opened_by_any_other_browser_confirms_nothing(self):
        """A mail gateway or a curious click must not publish a stranger's phone."""
        self.assertFalse(
            link_confirms(link_ok=True, from_first_browser=False, pressed_button=False)
        )

    def test_the_link_in_the_browser_that_posted_or_wrote_confirms(self):
        """The person who typed the address and then read the mailbox is its owner."""
        self.assertTrue(link_confirms(link_ok=True, from_first_browser=True, pressed_button=False))

    def test_the_button_on_the_page_the_link_opens_confirms(self):
        """An owner on another device must still be able to confirm."""
        self.assertTrue(link_confirms(link_ok=True, from_first_browser=False, pressed_button=True))

    def test_nothing_confirms_without_the_link(self):
        """The posting browser alone may have typed somebody else's address."""
        self.assertFalse(link_confirms(link_ok=False, from_first_browser=True, pressed_button=True))
