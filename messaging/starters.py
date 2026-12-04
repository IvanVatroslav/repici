"""The browser that started a conversation, remembered without an email link.

A finder who writes a second message before opening the emailed link must not
lose it (docs/ARCHITECTURE.md, "Starting"). So the contact form leaves a
signed cookie in the browser that sent a first message. The cookie proves one
thing, "this browser typed that address into this report's form first", and
grants one thing: the contact form adds this browser's later messages to
that conversation.

It does not prove that the address is this person's, so it grants nothing an
address has to earn: it does not open the conversation page (no replies from
the poster, no photos), does not confirm the address, and brings no
notifications. Those still need the emailed link (messaging/access.py). The
two cookies use different salts, so an entry of this one is worthless in the
other.

Every answer of the contact form sets this cookie, also when no conversation
was started (the address posted the report itself, or has already written
from another browser). Those answers get a decoy entry, so that neither the
cookie's presence nor its size tells the cases apart.
"""

from django.conf import settings
from django.utils.crypto import salted_hmac

from reports.models import PUBLIC_ID_ALPHABET

from .models import CONVERSATION_ID_LENGTH, email_hash

COOKIE_NAME = "started_conversations"
COOKIE_SALT = "messaging.starters.v1"
DECOY_SALT = "messaging.starters.decoy.v1"
MAX_ITEMS = 30


def merged(existing: list[str], entry: str, limit: int = MAX_ITEMS) -> list[str]:
    """The cookie's entries with ``entry`` first, once, and at most ``limit``."""
    return ([entry] + [item for item in existing if item != entry])[:limit]


def decoy(report_public_id: str, address: str) -> str:
    """An entry that looks like a participant id and matches none.

    The same report and address always give the same decoy, so sending the
    form again does not make the cookie longer than a real entry would.
    """
    digest = salted_hmac(DECOY_SALT, f"{report_public_id}:{email_hash(address)}").digest()
    number = int.from_bytes(digest, "big")
    letters = []
    for _ in range(CONVERSATION_ID_LENGTH):
        number, index = divmod(number, len(PUBLIC_ID_ALPHABET))
        letters.append(PUBLIC_ID_ALPHABET[index])
    return "".join(letters)


def started_ids(request) -> list[str]:
    raw = request.get_signed_cookie(
        COOKIE_NAME, default="", salt=COOKIE_SALT, max_age=settings.OWNER_COOKIE_MAX_AGE
    )
    return [item for item in raw.split(",") if item]


def remember(request, response, entry: str) -> None:
    response.set_signed_cookie(
        COOKIE_NAME,
        ",".join(merged(started_ids(request), entry)),
        salt=COOKIE_SALT,
        max_age=settings.OWNER_COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=settings.SESSION_COOKIE_SECURE,
    )
