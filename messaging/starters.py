"""The browser that started a conversation, remembered without an email link.

A finder who writes a second message before opening the emailed link must not
lose it (docs/ARCHITECTURE.md, "Starting"). So the contact form leaves a
signed cookie in the browser that sent a first message. The cookie proves one
thing, "this browser typed that address into this report's form first", and
grants two things: the contact form adds this browser's later messages to
that conversation, and opening the sender's emailed link in this browser
confirms the address (contacts/confirmation.py).

It does not open the conversation page (no replies from the poster, no
photos) and brings no notifications. Those still need the emailed link
(messaging/access.py). The two cookies use different salts, so an entry of
this one is worthless in the other.

Every answer of the contact form sets this cookie, also when no conversation
was started (the address posted the report itself, or has already written
from another browser). Those answers get a decoy entry, so that neither the
cookie's presence nor its size tells the cases apart. The decoy depends on
a random key kept in the same cookie, one per browser, so two browsers
never get the same decoy for the same report and address (a decoy shared by
every browser would itself say "nothing was started here"). A browser that
sends the form again with an address it holds a decoy for is treated like
a starter writing again (messaging/services.py).

The value is ``<browser key>|<entry>,<entry>,...``.
"""

import secrets

from django.conf import settings
from django.utils.crypto import salted_hmac

from reports.models import PUBLIC_ID_ALPHABET

from .models import CONVERSATION_ID_LENGTH, email_hash

COOKIE_NAME = "started_conversations"
COOKIE_SALT = "messaging.starters.v1"
DECOY_SALT = "messaging.starters.decoy.v2"
MAX_ITEMS = 30
KEY_SEPARATOR = "|"
BROWSER_KEY_BYTES = 16


def merged(existing: list[str], entry: str, limit: int = MAX_ITEMS) -> list[str]:
    """The cookie's entries with ``entry`` first, once, and at most ``limit``."""
    return ([entry] + [item for item in existing if item != entry])[:limit]


def parse(raw: str) -> tuple[str, list[str]]:
    """The browser key and the entries of a cookie value ("" for no key).

    A value from before the key existed (entries only) has no key.
    """
    key, separator, entries = raw.rpartition(KEY_SEPARATOR)
    if not separator:
        key, entries = "", raw
    return key, [item for item in entries.split(",") if item]


def serialise(browser_key: str, entries: list[str]) -> str:
    return f"{browser_key}{KEY_SEPARATOR}{','.join(entries)}"


def new_browser_key() -> str:
    return secrets.token_urlsafe(BROWSER_KEY_BYTES)


def decoy(browser_key: str, report_public_id: str, address: str) -> str:
    """An entry that looks like a participant id and matches none.

    The same browser, report and address always give the same decoy, so
    sending the form again does not make the cookie longer than a real entry
    would; another browser gets another one.
    """
    message = f"{browser_key}:{report_public_id}:{email_hash(address)}"
    number = int.from_bytes(salted_hmac(DECOY_SALT, message).digest(), "big")
    letters = []
    for _ in range(CONVERSATION_ID_LENGTH):
        number, index = divmod(number, len(PUBLIC_ID_ALPHABET))
        letters.append(PUBLIC_ID_ALPHABET[index])
    return "".join(letters)


def _read(request) -> tuple[str, list[str]]:
    raw = request.get_signed_cookie(
        COOKIE_NAME, default="", salt=COOKIE_SALT, max_age=settings.OWNER_COOKIE_MAX_AGE
    )
    return parse(raw)


def started_ids(request) -> list[str]:
    return _read(request)[1]


def browser_key(request) -> str:
    """This browser's key, or a new one (kept by ``remember``)."""
    key = _read(request)[0]
    if not key:
        key = getattr(request, "_starter_browser_key", "") or new_browser_key()
        request._starter_browser_key = key  # the same new key for the whole request
    return key


def remember(request, response, entry: str) -> None:
    response.set_signed_cookie(
        COOKIE_NAME,
        serialise(browser_key(request), merged(started_ids(request), entry)),
        salt=COOKIE_SALT,
        max_age=settings.OWNER_COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=settings.SESSION_COOKIE_SECURE,
    )
