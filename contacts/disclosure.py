"""The one piece of contact data a public page may show: an opted-in phone.

A poster may tick "show my number on the report and the poster". Only then,
only while the report is active, and only once the poster has confirmed
their email address by opening the private link, the report page and the
printed poster show the number. The confirmation proves only that the
poster can read the mailbox of the address they gave; it says nothing about
whose number it is. A throwaway address has a working mailbox too, and the
number can be changed after the confirmation, so someone can still publish
a stranger's number. Checking the number itself is the owner's open
decision (docs/NEEDS_OWNER.md).

``public_phone`` is the only way public code (reports/views_public.py)
reaches ``PosterContact``, and it returns a ``PublicPhone`` with nothing but
the formatted number, or None.
"""

from reports.models import Report, Status
from reports.public import PublicPhone

from . import phones
from .models import PosterContact


def phone_to_show(status: str, contact: PosterContact | None) -> PublicPhone | None:
    """The number to publish for a report in this status, or None."""
    if status != Status.ACTIVE or contact is None:
        return None
    if not contact.phone_public or contact.email_confirmed_at is None:
        return None
    number = phones.parse(contact.phone)
    if number is None:
        return None
    return PublicPhone(display=phones.display(number), href=phones.tel_href(number))


def public_phone(report: Report) -> PublicPhone | None:
    contact = (
        PosterContact.objects.filter(report_id=report.pk)
        .only("phone", "phone_public", "email_confirmed_at")
        .first()
    )
    return phone_to_show(report.effective_status, contact)


def phone_waits_for_confirmation(contact: PosterContact | None) -> bool:
    """True when the number would be shown but for the unconfirmed email:
    the poster's own pages then say that opening the link will show it."""
    return bool(
        contact is not None
        and contact.phone_public
        and contact.email_confirmed_at is None
        and phones.parse(contact.phone)
    )
