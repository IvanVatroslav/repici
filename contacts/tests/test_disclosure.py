"""contacts/disclosure.py: when the poster's phone number may be published."""

from datetime import UTC, datetime

from django.test import SimpleTestCase

from contacts.disclosure import phone_to_show, phone_waits_for_confirmation
from contacts.models import PosterContact
from reports.public import PublicPhone

CONFIRMED_AT = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
SHOWN = PublicPhone(display="091 778 1234", href="tel:+385-91-778-1234")


def contact(**changes) -> PosterContact:
    """An unsaved contact that ticked "show my number" and confirmed the email."""
    values = {"phone": "+385917781234", "phone_public": True, "email_confirmed_at": CONFIRMED_AT}
    return PosterContact(**{**values, **changes})


class PhoneToShowTests(SimpleTestCase):
    def test_an_active_report_with_the_tick_and_a_confirmed_email_shows_the_number(self):
        """All three conditions met: the call button and the poster get the number."""
        self.assertEqual(phone_to_show("active", contact()), SHOWN)

    def test_an_unconfirmed_email_hides_the_number(self):
        """A stranger's number ticked public under a throwaway address must not go out."""
        self.assertIsNone(phone_to_show("active", contact(email_confirmed_at=None)))

    def test_no_tick_hides_the_number(self):
        """Showing the number is the poster's choice, off by default."""
        self.assertIsNone(phone_to_show("active", contact(phone_public=False)))

    def test_a_report_that_is_not_active_hides_the_number(self):
        """Nobody should call about an animal that is home, or a report a moderator hid."""
        for status in ("resolved", "expired", "hidden"):
            with self.subTest(status=status):
                self.assertIsNone(phone_to_show(status, contact()))

    def test_no_contact_record_or_no_readable_number_shows_nothing(self):
        """Retention may have deleted the record; an old free-text number may be unreadable."""
        self.assertIsNone(phone_to_show("active", None))
        self.assertIsNone(phone_to_show("active", contact(phone="")))
        self.assertIsNone(phone_to_show("active", contact(phone="060 123 456")))


class WaitsForConfirmationTests(SimpleTestCase):
    def test_a_ticked_number_waits_only_while_the_email_is_unconfirmed(self):
        """The poster is told the number will appear only when opening the link changes that."""
        self.assertTrue(phone_waits_for_confirmation(contact(email_confirmed_at=None)))
        self.assertFalse(phone_waits_for_confirmation(contact()))
        self.assertFalse(
            phone_waits_for_confirmation(contact(email_confirmed_at=None, phone_public=False))
        )
        self.assertFalse(phone_waits_for_confirmation(contact(email_confirmed_at=None, phone="")))
        self.assertFalse(phone_waits_for_confirmation(None))
