"""Owner access without accounts.

Two independent ways to prove ownership of a report:

1. The magic link from the email: /oglas/<id>/vlasnik/<token>/... where only
   a hash of the token is stored (contacts.PosterContact.owner_token_hash).
2. A signed cookie set on the browser that created the report, holding the
   public ids of reports created (or opened via magic link) in that browser.

Either one is enough. The cookie pattern (an anonymous owner marker kept out
of public output) is an idea from Cstrp/LostPets; this is an independent
implementation, no code was copied.
"""

from django.conf import settings
from django.urls import reverse

COOKIE_SALT = "reports.ownership.v1"


def owned_ids(request) -> list[str]:
    raw = request.get_signed_cookie(
        settings.OWNER_COOKIE_NAME,
        default="",
        salt=COOKIE_SALT,
        max_age=settings.OWNER_COOKIE_MAX_AGE,
    )
    return [item for item in raw.split(",") if item]


def has_cookie_access(request, public_id: str) -> bool:
    return public_id in owned_ids(request)


def _write(response, ids: list[str]) -> None:
    if not ids:
        response.delete_cookie(settings.OWNER_COOKIE_NAME, samesite="Lax")
        return
    response.set_signed_cookie(
        settings.OWNER_COOKIE_NAME,
        ",".join(ids[: settings.OWNER_COOKIE_MAX_ITEMS]),
        salt=COOKIE_SALT,
        max_age=settings.OWNER_COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=settings.SESSION_COOKIE_SECURE,
    )


def remember(request, response, public_id: str) -> None:
    ids = [public_id] + [i for i in owned_ids(request) if i != public_id]
    _write(response, ids)


def forget(request, response, public_id: str) -> None:
    _write(response, [i for i in owned_ids(request) if i != public_id])


# The browser that posted a report. Set only by the posting form, never by
# opening a link, and it grants nothing but this: the emailed link opened in
# this browser confirms the poster's address at once (contacts/confirmation.py).
# The ownership cookie above cannot serve: opening the link sets it too, so a
# mail scanner that keeps cookies would confirm on its second visit.
POSTED_COOKIE_NAME = "posted_reports"
POSTED_COOKIE_SALT = "reports.posted.v1"


def _posted_ids(request) -> list[str]:
    raw = request.get_signed_cookie(
        POSTED_COOKIE_NAME,
        default="",
        salt=POSTED_COOKIE_SALT,
        max_age=settings.OWNER_COOKIE_MAX_AGE,
    )
    return [item for item in raw.split(",") if item]


def posted_here(request, public_id: str) -> bool:
    return public_id in _posted_ids(request)


def remember_posted(request, response, public_id: str) -> None:
    ids = [public_id] + [i for i in _posted_ids(request) if i != public_id]
    response.set_signed_cookie(
        POSTED_COOKIE_NAME,
        ",".join(ids[: settings.OWNER_COOKIE_MAX_ITEMS]),
        salt=POSTED_COOKIE_SALT,
        max_age=settings.OWNER_COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=settings.SESSION_COOKIE_SECURE,
    )


def owner_url(name: str, public_id: str, token: str | None = None) -> str:
    """Reverse an owner URL, keeping the magic-link token in the path if present."""
    if token:
        return reverse(f"reports:owner_token:{name}", args=[public_id, token])
    return reverse(f"reports:owner:{name}", args=[public_id])
