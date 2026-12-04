"""What the public free-text fields of a report may not hold.

The name, the description, the area and the donation holder's name are
published as typed. A link, an email address, a user name such as
"@pero" or a bank account number there leads people off the site where no
warning follows them, so they are refused; the message rules
(messaging/safety.py) find the links and account numbers. A phone number
there skips the phone field's rules: libphonenumber's kind check
(contacts/phones.py), the "show my number" tick and the confirmed email
(contacts/disclosure.py), so it is refused as well.

These rules are stricter than the ones for messages between two people,
which may carry an address or a number: a report is read by everybody.

Private fields (the secret mark, the microchip number, the poster's own
contact fields) are not checked: nobody else sees them.
"""

import re
import unicodedata

from contacts.phones import text_contains_number
from core.characters import without_format_characters
from messaging.safety import blocked_reasons

# "bit(.)ly", "example[.]com", "x{.}hr": a dot dressed up so that a filter
# misses it and a person still reads it.
DRESSED_DOT = re.compile(r"[ \t]*[(\[{][ \t]*\.[ \t]*[)\]}][ \t]*")
# "example dot com", only before a common ending: "dot" and "točka" are
# ordinary words ("bijela točka na nosu"), so they are not read as a dot
# anywhere else.
SPELLED_DOT_ENDINGS = ("com", "hr", "net", "org", "ly", "me")
SPELLED_DOMAIN = re.compile(
    r"(?<![\w.-])[\w-]+\s+(?:dot|to[čc]ka)\s+(?:" + "|".join(SPELLED_DOT_ENDINGS) + r")\b",
    re.IGNORECASE,
)
EMAIL_ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# "@pero_trazi_macku", "@pero.peric": a user name on another app. Not the
# "@" inside an email address, which EMAIL_ADDRESS finds.
HANDLE = re.compile(r"(?<![\w.+-])@[\w.]*\w")
# A date, "05.12.2026", "5. 12. 2026." (with or without the final dot),
# with an optional time after it ("18:30", "9.30"). Blanked out before
# looking for phone numbers: libphonenumber reads "05.12.2026 18:30" as a
# number.
DATE_AND_TIME = re.compile(
    r"\b\d{1,2}\.[ \t]?\d{1,2}\.[ \t]?\d{4}\b\.?(?:\s+\d{1,2}[:.]\d{2}(?!\d))?"
)
# Characters people put between the groups of a number that libphonenumber
# does not take as separators ("091,778,1234", "091*778*1234", "091_778_1234").
EXTRA_SEPARATORS = re.compile(r"[,*_]")
# A letter right before a digit ("mob0917781234"): libphonenumber needs a
# break there to see the number.
LETTER_THEN_DIGIT = re.compile(r"(?<=[^\W\d_])(?=\d)")
# Marks that dress up a digit without changing it: the keycap ("1⃣") and
# the emoji and text variation selectors ("1️⃣").
DIGIT_DRESSING = frozenset({"⃣", "︎", "️"})


def readable(text: str) -> str:
    """The text as a person reads it: fullwidth and other compatibility
    forms as the plain characters (NFKC), invisible format characters
    dropped, and a dressed-up dot ("(.)", "[.]", "{.}") as a dot."""
    plain = without_format_characters(unicodedata.normalize("NFKC", text))
    return DRESSED_DOT.sub(".", plain)


def _plain_digits(text: str) -> str:
    """Keycaps undressed, and digits of any script as 0 to 9."""
    out = []
    for character in text:
        if character in DIGIT_DRESSING:
            continue
        if unicodedata.category(character) == "Nd":
            character = str(unicodedata.decimal(character))
        out.append(character)
    return "".join(out)


def contains_phone(text: str) -> bool:
    """True when the text holds a phone number, however it is spaced or dressed.

    Before libphonenumber looks (contacts/phones.py, Croatia, VALID
    leniency): dates with their time are blanked out, keycap and other
    Unicode digits become plain digits, ",", "*" and "_" count as spaces,
    and a letter glued to a number is set apart. So an age, a weight, a
    house number, a postcode, a date or a microchip number does not trip it.
    Not caught: a number without its leading 0 ("91 778 1234"), with a
    letter for a digit ("O91") or spelled out in words.
    """
    prepared = DATE_AND_TIME.sub(" ", _plain_digits(readable(text)))
    prepared = EXTRA_SEPARATORS.sub(" ", prepared)
    prepared = LETTER_THEN_DIGIT.sub(" ", prepared)
    return text_contains_number(prepared)


def refused_reasons(text: str) -> list[str]:
    """What a public field may not publish: "url", "iban", "email", "handle",
    "phone", in that order; empty when the text may be published."""
    seen = readable(text)
    reasons = blocked_reasons(seen)
    if "url" not in reasons and SPELLED_DOMAIN.search(seen):
        reasons.insert(0, "url")
    if EMAIL_ADDRESS.search(seen):
        reasons.append("email")
    if HANDLE.search(seen):
        reasons.append("handle")
    if contains_phone(text):
        reasons.append("phone")
    return reasons
