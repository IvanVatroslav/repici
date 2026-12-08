"""Donation account details on a report: a Croatian IBAN and its holder.

Shown only while ``FUNDRAISING`` is on, next to the fundraiser link, with the
same warning. The site never handles money and cannot know whose account an
IBAN is; it only checks that the number is a well-formed Croatian IBAN, with
django-localflavor's ``IBANValidator`` limited to Croatia (length, ISO 13616
mod-97 check digits, and python-stdnum's check of the Croatian account
format), no network, and stores it in upper case without spaces. This module
only adds the glue: normalising (grouping with spaces, dashes or dots and a
leading "IBAN:" are dropped), our own Croatian messages and grouping for
display.
"""

import re
import unicodedata
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from localflavor.generic.validators import IBANValidator

from core.characters import is_ascii_digits, without_format_characters

IBAN_LENGTH = 21  # Croatia: HR, 2 check digits, 7-digit bank code, 10-digit account
HOLDER_MAX_LENGTH = 70
COUNTRY_CODE = "HR"
# An IBAN is printed in groups of four characters.
PRINTED_GROUP = 4
_CROATIAN_IBAN = IBANValidator(include_countries=("HR",))
_GROUPING = re.compile(r"[\s.\-]")
_LABEL = re.compile(r"^IBAN:?")

NOT_CROATIAN = _(
    "This is not a Croatian IBAN. A Croatian IBAN starts with HR and has 21 characters "
    "(HR and 19 digits)."
)
WRONG_CHECK = _(
    "This IBAN is not valid: its check digits do not match. Check that you copied every digit."
)


def normalise(raw: str) -> str:
    """Upper case, without what people type or copy around an IBAN: spaces,
    dashes or dots between the groups, a full stop after it, a leading
    "IBAN:" and invisible characters from a copied bank statement."""
    compact = _GROUPING.sub("", without_format_characters(raw or "")).upper()
    return _LABEL.sub("", compact)


def clean_iban(raw: str) -> str:
    """The normalised IBAN, "" when empty, or a ValidationError with the reason."""
    iban = normalise(raw)
    if not iban:
        return ""
    # Checked here first so a foreign or cut-off IBAN gets the message that
    # says what a Croatian one looks like, not "check digits do not match".
    if (
        len(iban) != IBAN_LENGTH
        or not iban.startswith(COUNTRY_CODE)
        or not is_ascii_digits(iban[len(COUNTRY_CODE) :])
    ):
        raise ValidationError(NOT_CROATIAN, code="iban_not_croatian")
    try:
        _CROATIAN_IBAN(iban)
    except ValidationError:
        raise ValidationError(WRONG_CHECK, code="iban_check") from None
    return iban


def clean_holder(raw: str) -> str:
    """The account holder's name as shown: one space between words, and no
    invisible formatting or control characters (Unicode categories Cf and Cc,
    such as right-to-left overrides and zero-width spaces), which could make
    the name on the page read differently from what is stored."""
    readable = without_format_characters(raw or "")
    visible = "".join(ch for ch in readable if unicodedata.category(ch) != "Cc")
    return " ".join(visible.split())


def validate_iban(value: str) -> None:
    """Model field validator, so the admin can only store valid IBANs too."""
    clean_iban(value)


def grouped(iban: str) -> str:
    """HR12 1001 0051 8630 0016 0: the usual way to print an IBAN."""
    return " ".join(iban[i : i + PRINTED_GROUP] for i in range(0, len(iban), PRINTED_GROUP))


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
