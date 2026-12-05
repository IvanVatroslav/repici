"""Phone numbers, through Google's libphonenumber (the ``phonenumbers`` port).

Numbers are read with Croatia as the default region, so "091 778 1234" and
"+385 91 778 1234" are the same number. A number of any other country is
read when it is written with "+" or "00" and its country code ("+44 7911
123456", "0049 151 23456789"); one written in its own country's national
form without the code ("07911 123456") is read as Croatian and refused or
missed. New numbers are stored in E.164 form
("+385917781234"). Numbers stored before this module existed are free text;
they are read the same way, and one that cannot be read is simply never shown.

Only numbers that cost a caller the ordinary price or nothing are accepted
(``CALLABLE_KINDS``), by libphonenumber's own classification: a number shown
with a call button on a lost-pet report must not earn its holder money.
The same rule applies when a stored number is read, so a premium-rate number
saved before the rule existed is never shown either.
"""

import phonenumbers
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from phonenumbers import PhoneNumberType

DEFAULT_REGION = "HR"
MAX_INPUT_LENGTH = 32

# A list of what is allowed, not of what is refused, so a kind libphonenumber
# adds later is refused until someone decides about it. Left out: premium
# rate (060, 064...), shared cost, "universal access" (072, 062), personal
# numbers (074, 075, British 070), pagers, voicemail and unknown.
CALLABLE_KINDS = frozenset(
    {
        PhoneNumberType.MOBILE,
        PhoneNumberType.FIXED_LINE,
        PhoneNumberType.FIXED_LINE_OR_MOBILE,
        PhoneNumberType.VOIP,
        PhoneNumberType.TOLL_FREE,  # free for the caller, so nothing to earn
    }
)

INVALID = _("Enter a valid phone number, for example 091 123 4567.")
DIGITS_ONLY = _(
    "Write the number with digits only, without letters or an extension, for example 091 123 4567."
)
WRONG_KIND = _(
    "Numbers with a special tariff (such as 060 or 072) cannot be used here. "
    "Enter an ordinary mobile or landline number, for example 091 123 4567."
)


def _read(raw: str) -> phonenumbers.PhoneNumber:
    """The number, or a ValidationError that says what is wrong with it."""
    text = (raw or "").strip()
    if not text or len(text) > MAX_INPUT_LENGTH:
        raise ValidationError(INVALID, code="phone")
    # libphonenumber has no strict mode: it turns three or more letters into
    # keypad digits ("MACKA" -> 62252) and drops fewer, so the stored number
    # would be one the poster never typed. Checked here, before it parses.
    if any(character.isalpha() for character in text):
        raise ValidationError(DIGITS_ONLY, code="phone_digits_only")
    try:
        number = phonenumbers.parse(text, DEFAULT_REGION)
    except phonenumbers.NumberParseException:
        raise ValidationError(INVALID, code="phone") from None
    # "091 778 1234 #5": E.164 and a tel: link would silently lose the "5".
    if number.extension:
        raise ValidationError(DIGITS_ONLY, code="phone_digits_only")
    if not phonenumbers.is_valid_number(number):
        raise ValidationError(INVALID, code="phone")
    if phonenumbers.number_type(number) not in CALLABLE_KINDS:
        raise ValidationError(WRONG_KIND, code="phone_kind")
    return number


def parse(raw: str) -> phonenumbers.PhoneNumber | None:
    """The number, or None when it is empty, unreadable, not a real number or
    not of a kind this site shows (see ``CALLABLE_KINDS``)."""
    try:
        return _read(raw)
    except ValidationError:
        return None


def clean(raw: str) -> str:
    """Form validation: the E.164 form, "" when empty, or a ValidationError."""
    if not (raw or "").strip():
        return ""
    return phonenumbers.format_number(_read(raw), phonenumbers.PhoneNumberFormat.E164)


def display(number: phonenumbers.PhoneNumber) -> str:
    """As people in Croatia write it: "091 778 1234", or "+44 20 ..." from abroad."""
    if phonenumbers.region_code_for_number(number) == DEFAULT_REGION:
        return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.NATIONAL)
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.INTERNATIONAL)


def tel_href(number: phonenumbers.PhoneNumber) -> str:
    """A ``tel:`` address, RFC 3966 as libphonenumber writes it."""
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.RFC3966)


def text_contains_number(text: str) -> bool:
    """True when libphonenumber finds a valid number in free text, Croatian
    ("095 000 0000") or international ("+44 20 7946 0958").

    VALID leniency: a run of digits counts only when it is a real number of
    some kind, so an age, a weight, a house number or a postcode does not.
    The text is read as given; callers that want look-alike characters read
    as digits prepare it first (reports/public_text.py)."""
    return _matcher(text).has_next()


def text_contains_special_tariff(text: str) -> bool:
    """True when the text holds a number of a kind outside ``CALLABLE_KINDS``
    (premium rate such as 060 or 064, shared cost, 072...): calling it may
    earn its holder money."""
    return any(phonenumbers.number_type(m.number) not in CALLABLE_KINDS for m in _matcher(text))


def _matcher(text: str) -> phonenumbers.PhoneNumberMatcher:
    return phonenumbers.PhoneNumberMatcher(
        text, DEFAULT_REGION, leniency=phonenumbers.Leniency.VALID
    )
