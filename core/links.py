"""Links that leave the site: full addresses and signed action links."""

from django.conf import settings
from django.core import signing


def absolute(path: str) -> str:
    """A full address for a site path (emails, QR codes, share previews).

    A value that is already a full address (a photo on S3) is returned as is.
    """
    return path if "://" in path else f"{settings.SITE_URL}{path}"


def display_address(path: str) -> str:
    """The full address without "https://", as printed on posters and images."""
    return absolute(path).split("://", 1)[-1]


def sign(data: dict, salt: str) -> str:
    """A signed token carrying ``data`` (no state is stored)."""
    return signing.dumps(data, salt=salt, compress=True)


def unsign(token: str, salt: str, max_age: float | None = None) -> dict | None:
    """The data of a valid token, or None if it is forged, expired or not a dict."""
    try:
        data = signing.loads(token, salt=salt, max_age=max_age)
    except signing.BadSignature:  # also covers SignatureExpired
        return None
    return data if isinstance(data, dict) else None
