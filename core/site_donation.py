"""How people can give to the person who runs the site: the support page.

Read once from the environment by core/settings.py. ``DONATION_URL`` is a
payment page elsewhere; ``DONATION_IBAN`` with ``DONATION_RECIPIENT`` is a
bank account. Either makes the support page visible; neither leaves it a 404.

This is not the per-report fundraiser (``FUNDRAISING``, reports/donations.py):
that one takes only Croatian IBANs, while the owner's own account may be held
abroad (an LT or BE IBAN from a payment service), so any country's IBAN with
valid ISO 13616 check digits is accepted here. A value that cannot be used
stops the start and names its variable.
"""

from dataclasses import dataclass
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import URLValidator
from localflavor.generic.validators import IBANValidator

from reports.donations import HOLDER_MAX_LENGTH, clean_holder, normalise

_HTTPS_ADDRESS = URLValidator(schemes=["https"])
_ANY_COUNTRY_IBAN = IBANValidator()


@dataclass(frozen=True)
class SiteDonation:
    url: str  # "" when there is no payment page
    iban: str  # "" when there is no account; upper case, no spaces
    recipient: str  # "" exactly when iban is ""

    @property
    def is_offered(self) -> bool:
        return bool(self.url or self.iban)


def host_of(url: str) -> str:
    """The host a payment link opens, as the page names it to the reader."""
    return urlsplit(url).hostname or ""


def _clean_url(raw: str) -> str:
    url = raw.strip()
    if not url:
        return ""
    try:
        _HTTPS_ADDRESS(url)
    except ValidationError:
        raise ImproperlyConfigured(
            f"DONATION_URL must be an https:// address with a host, got {url!r}"
        ) from None
    parts = urlsplit(url)
    # "https://bank.example@other.example/" names one host and opens another.
    if parts.username is not None or parts.password is not None:
        raise ImproperlyConfigured(f"DONATION_URL must not contain a user name, got {url!r}")
    return url


def _clean_iban(raw: str) -> str:
    iban = normalise(raw)
    try:
        _ANY_COUNTRY_IBAN(iban)
    except ValidationError:
        raise ImproperlyConfigured(
            f"DONATION_IBAN is not a valid IBAN (country, length or check digits), got {raw!r}"
        ) from None
    return iban


def read_site_donation(url: str | None, iban: str | None, recipient: str | None) -> SiteDonation:
    """The three DONATION_* values checked, or ImproperlyConfigured naming the
    variable that is wrong. Unset and empty mean the same."""
    clean_url = _clean_url(url or "")
    has_iban = bool((iban or "").strip())
    clean_recipient = clean_holder(recipient or "")
    if has_iban != bool(clean_recipient):
        raise ImproperlyConfigured(
            "DONATION_IBAN and DONATION_RECIPIENT must be set together, or neither"
        )
    if len(clean_recipient) > HOLDER_MAX_LENGTH:
        raise ImproperlyConfigured(
            f"DONATION_RECIPIENT must be at most {HOLDER_MAX_LENGTH} characters"
        )
    clean_iban = _clean_iban(iban or "") if has_iban else ""
    return SiteDonation(url=clean_url, iban=clean_iban, recipient=clean_recipient)
