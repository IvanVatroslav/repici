"""Phone numbers, through Google's libphonenumber (the ``phonenumbers`` port).

Numbers are read with Croatia as the default region, so "091 778 1234" and
"+385 91 778 1234" are the same number. New numbers are stored in E.164 form
("+385917781234"). Numbers stored before this module existed are free text;
they are read the same way, and one that cannot be read is simply never shown.
"""

import phonenumbers
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

DEFAULT_REGION = "HR"
MAX_INPUT_LENGTH = 32

INVALID = _("Enter a valid phone number, for example 091 123 4567.")


def parse(raw: str) -> phonenumbers.PhoneNumber | None:
    """The number, or None when it is empty, unreadable or not a real number."""
    text = (raw or "").strip()
    if not text or len(text) > MAX_INPUT_LENGTH:
        return None
    try:
        number = phonenumbers.parse(text, DEFAULT_REGION)
    except phonenumbers.NumberParseException:
        return None
    return number if phonenumbers.is_valid_number(number) else None


def clean(raw: str) -> str:
    """Form validation: the E.164 form, "" when empty, or a ValidationError."""
    if not (raw or "").strip():
        return ""
    number = parse(raw)
    if number is None:
        raise ValidationError(INVALID, code="phone")
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def display(number: phonenumbers.PhoneNumber) -> str:
    """As people in Croatia write it: "091 778 1234", or "+44 20 ..." from abroad."""
    if phonenumbers.region_code_for_number(number) == DEFAULT_REGION:
        return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.NATIONAL)
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.INTERNATIONAL)


def tel_href(number: phonenumbers.PhoneNumber) -> str:
    """A ``tel:`` address, RFC 3966 as libphonenumber writes it."""
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.RFC3966)
