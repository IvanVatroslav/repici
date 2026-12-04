"""Donation account details on a report: a Croatian IBAN and its holder.

Shown only while ``FUNDRAISING`` is on, next to the fundraiser link, with the
same warning. The site never handles money and cannot know whose account an
IBAN is; it only checks that the number is a well-formed Croatian IBAN
(``HR`` and 19 digits, ISO 13616 mod-97 check), with no network and no
library, and stores it in upper case without spaces.
"""

import re
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

IBAN_LENGTH = 21  # Croatia: HR, 2 check digits, 7-digit bank code, 10-digit account
HOLDER_MAX_LENGTH = 70
_HR_IBAN = re.compile(r"HR\d{19}")

NOT_CROATIAN = _(
    "This is not a Croatian IBAN. A Croatian IBAN starts with HR and has 21 characters "
    "(HR and 19 digits)."
)
WRONG_CHECK = _(
    "This IBAN is not valid: its check digits do not match. Check that you copied every digit."
)


def normalise(raw: str) -> str:
    """Upper case, without spaces (as people type and copy it)."""
    return "".join((raw or "").split()).upper()


def mod97_ok(iban: str) -> bool:
    """ISO 13616: move the first four characters to the end, letters to numbers, mod 97 == 1."""
    moved = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


def clean_iban(raw: str) -> str:
    """The normalised IBAN, "" when empty, or a ValidationError with the reason."""
    iban = normalise(raw)
    if not iban:
        return ""
    if not _HR_IBAN.fullmatch(iban):
        raise ValidationError(NOT_CROATIAN, code="iban_not_croatian")
    if not mod97_ok(iban):
        raise ValidationError(WRONG_CHECK, code="iban_check")
    return iban


def validate_iban(value: str) -> None:
    """Model field validator, so the admin can only store valid IBANs too."""
    clean_iban(value)


def grouped(iban: str) -> str:
    """HR12 1001 0051 8630 0016 0: the usual way to print an IBAN."""
    return " ".join(iban[i : i + 4] for i in range(0, len(iban), 4))


@dataclass(frozen=True)
class Donation:
    iban: str
    holder: str

    @property
    def grouped(self) -> str:
        return grouped(self.iban)


def donation_or_none(iban: str, holder: str) -> Donation | None:
    """For pages: both parts present and the IBAN still valid, or None."""
    if not (iban and holder):
        return None
    try:
        return Donation(iban=clean_iban(iban), holder=holder)
    except ValidationError:
        return None
