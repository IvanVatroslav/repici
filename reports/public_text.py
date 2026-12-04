"""What the public free-text fields of a report may not hold.

The name, the description, the area and the donation holder's name are
published as typed. A link or a bank account number there leads people off
the site where no warning follows them, so the message rules
(messaging/safety.py) apply to them too. A phone number there skips the
phone field's rules: libphonenumber's kind check (contacts/phones.py), the
"show my number" tick and the confirmed email (contacts/disclosure.py), so
it is refused as well.

Private fields (the secret mark, the microchip number, the poster's own
contact fields) are not checked: nobody else sees them.
"""

import unicodedata

import phonenumbers

from contacts.phones import DEFAULT_REGION
from core.characters import without_format_characters
from messaging.safety import blocked_reasons


def contains_phone(text: str) -> bool:
    """True when libphonenumber finds a valid number in the text, read as
    Croatian ("095 000 0000", "+385 91 778 1234", "0917781234").

    VALID leniency: a run of digits counts only when it is a real number of
    some kind, so an age, a weight, a house number, a postcode or a date
    does not trip it. Not caught: a number without its leading 0
    ("91 778 1234"), with a letter in it ("O91") or spelled out in words.
    """
    readable = without_format_characters(unicodedata.normalize("NFKC", text))
    matches = phonenumbers.PhoneNumberMatcher(
        readable, DEFAULT_REGION, leniency=phonenumbers.Leniency.VALID
    )
    return matches.has_next()


def refused_reasons(text: str) -> list[str]:
    """What a public field may not publish: "url", "iban", "phone", in that
    order; empty when the text may be published."""
    reasons = blocked_reasons(text)
    if contains_phone(text):
        reasons.append("phone")
    return reasons
