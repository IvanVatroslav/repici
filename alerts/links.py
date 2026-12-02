"""The one-click unsubscribe link in alert emails.

Signed with ``django.core.signing`` like the reminder action links
(reports/nudges.py), so nothing about it is stored and every alert email's
link keeps working. It names one subscription; the row is deleted on
unsubscribe, and a new sign-up gets a new id, so an old link can never stop
a later subscription.
"""

from django.conf import settings
from django.core import signing
from django.urls import reverse

UNSUBSCRIBE_SALT = "alerts.unsubscribe.v1"


def unsubscribe_token(public_id: str) -> str:
    return signing.dumps({"s": public_id}, salt=UNSUBSCRIBE_SALT, compress=True)


def unsubscribe_token_ok(token: str, public_id: str) -> bool:
    try:
        data = signing.loads(token, salt=UNSUBSCRIBE_SALT)
    except signing.BadSignature:
        return False
    return isinstance(data, dict) and data.get("s") == public_id


def absolute(path: str) -> str:
    return f"{settings.SITE_URL}{path}"


def unsubscribe_url(public_id: str) -> str:
    return absolute(reverse("alerts:unsubscribe", args=[public_id, unsubscribe_token(public_id)]))


def confirm_url(public_id: str, raw_token: str) -> str:
    return absolute(reverse("alerts:confirm", args=[public_id, raw_token]))
