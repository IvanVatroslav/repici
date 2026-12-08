"""The short address of a report: ``host/QD7JM8``, typed from an image or a poster.

A code is the start of a report's public id, printed as its first six
characters in capitals. The id alphabet (reports.models.PUBLIC_ID_ALPHABET)
has no 0, 1, i, l or o, so a code is easy to read aloud and to type, and no
fixed page address of the site can be read as one: each has one of those
letters, a slash or the wrong length (reports/tests/test_codes.py checks
every URL pattern). Lookup ignores case and matches public reports whose id
starts with the code (views_public.short_code). Nothing is stored: ids stay
as they are.
"""

import re

import segno
from django.urls import reverse

from core.links import absolute, display_address

from .models import PUBLIC_ID_ALPHABET, PUBLIC_ID_LENGTH

PRINTED_LENGTH = 6
SHORTEST = 4
# The blank border around a QR code, in modules: the QR standard's quiet zone.
QR_QUIET_ZONE = 4
# The route's pattern, both cases spelled out (Django anchors the pattern, so
# an inline (?i) flag cannot be used).
_LETTERS = PUBLIC_ID_ALPHABET + PUBLIC_ID_ALPHABET.upper()
CODE_PATTERN = rf"[{re.escape(''.join(sorted(set(_LETTERS))))}]{{{SHORTEST},{PUBLIC_ID_LENGTH}}}"
_CODE = re.compile(CODE_PATTERN)


def is_code(text: str) -> bool:
    """Whether ``text`` can be read as a report code."""
    return _CODE.fullmatch(text) is not None


# What a person may have meant as a code, mistyped letters and digits
# included: one segment of letters and digits of a code's length.
_TYPED = re.compile(rf"[A-Za-z0-9]{{{SHORTEST},{PUBLIC_ID_LENGTH}}}")


def looks_like_code(path: str) -> bool:
    """Whether a page that was not found was probably a mistyped code, so the
    404 page says which letters codes leave out: "/QD7JMO", "/en/qd7jm8/",
    never "/o-nama/x" or "/nepostoji-xyz"."""
    segments = [part for part in path.split("/") if part]
    if segments[:1] == ["en"]:
        segments = segments[1:]
    return len(segments) == 1 and _TYPED.fullmatch(segments[0]) is not None


def may_say_being_checked(code: str) -> bool:
    """Whether a code with no public match may answer "being checked": only
    the code as printed or the complete id (the QR code holds it). Any other
    length would let the id of a checked report be walked letter by letter."""
    return len(code) in (PRINTED_LENGTH, PUBLIC_ID_LENGTH)


def printed(public_id: str) -> str:
    """The code as printed: "QD7JM8"."""
    return public_id[:PRINTED_LENGTH].upper()


def short_url(public_id: str) -> str:
    """The full short address for a link in a text, in the active language:
    "https://example.hr/QD7JM8", "https://example.hr/en/QD7JM8" under English.
    What is printed or typed (typed_address, qr_address) never has the prefix
    (docs/DECISIONS.md, D4)."""
    return absolute(reverse("short_code", kwargs={"code": printed(public_id)}))


def typed_address(public_id: str) -> str:
    """What a person types from a picture: "example.hr/QD7JM8"."""
    return display_address("/" + printed(public_id))


def qr_address(public_id: str) -> str:
    """What a QR code holds: "HTTPS://EXAMPLE.HR/QD7JM85NWV", the full id so
    it never meets another report's code. In capitals every character fits
    the QR alphanumeric mode, which needs fewer, bigger modules than the
    lower-case address; the scheme and host ignore case and the short
    address route lower-cases the code."""
    return absolute("/" + public_id).upper()


def qr_code(public_id: str) -> segno.QRCode:
    """The report's QR code at level Q (a quarter may be smudged or torn)."""
    return segno.make(qr_address(public_id), error="q")
