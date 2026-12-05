"""Who gets which rows of the "send me my links" email (reports/tasks.py).

The database's case-insensitive lookup (``email__iexact``) is only a wide
first net: where the database upper-cases by Unicode rules (an ICU locale),
a dotless "ı" equals "i", so another person's address can match. Here only
rows whose stored address is the typed one under ``normalise_email`` stay,
and every stored address gets only its own rows, never another's.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from messaging.models import normalise_email


@dataclass
class Recipient:
    address: str  # as stored on the first of its rows
    rows: list[Any] = field(default_factory=list)


def is_typed_address(typed: str, stored: str) -> bool:
    """Whether ``stored`` is the address the person typed, up to the
    project's one normalisation (case, a "+tag", Gmail's dots)."""
    return normalise_email(stored) == normalise_email(typed)


def recipient_key(stored: str) -> str:
    """Stored addresses with one key get one email.

    The lower case only when the whole address is ASCII: Python's ``lower()``
    folds the Kelvin sign onto "k", and the email validator lets "İ", "ı",
    "ſ" and the Kelvin sign through, so beyond ASCII only the exact address
    is one recipient.
    """
    address = stored.strip()
    return address.lower() if address.isascii() else address


def split_by_recipient(typed: str, rows: Iterable[tuple[str, Any]]) -> list[Recipient]:
    """Keep the ``(stored address, row)`` pairs whose address is ``typed`` and
    group them by recipient, in the order they came."""
    recipients: dict[str, Recipient] = {}
    for stored, row in rows:
        if not is_typed_address(typed, stored):
            continue
        key = recipient_key(stored)
        recipients.setdefault(key, Recipient(address=stored.strip())).rows.append(row)
    return list(recipients.values())
