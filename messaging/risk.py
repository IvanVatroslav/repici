"""Signs that a message leads off the site, and names that pose as an authority.

Next to messaging/safety.py (what is refused, and wording about money and
codes), these two checks cover what a keyword list cannot: the sender whose
address nobody has confirmed.

* ``leaving_site_signs``: a phone number, or the name of a chat app. Both are
  ordinary between honest people, so nothing is refused. The conversation
  page shows a warning on such a message only while its sender's address is
  unconfirmed (messaging/views.py), because that is the documented opening
  of a fake-finder scam: "write to me on WhatsApp" from an address that does
  not exist.
* ``poses_as_authority``: the optional first name on the contact form is
  shown above every message, so "Veterinarska stanica" or the site's own
  name would lend a stranger an authority nobody checked.
"""

import re

import phonenumbers

from .safety import normalise

PHONE = "phone"
OTHER_APP = "other_app"

# Croatia, so "095 000 0000" is read as a number without a country code.
PHONE_REGION = "HR"

# Written in the folded form normalise() produces (lower case, no diacritics),
# without the ending, so "na Viberu" and "preko Telegrama" match too.
# "signal" alone also means phone reception ("nema signala"), so the app
# counts only after a word that says where to write.
OTHER_APP_PATTERN = re.compile(
    r"\bwhats ?app\w*|\bwatsap\w*|\bvatsap\w*|\bviber\w*|\btelegram\w*|\bmessenger\w*"
    r"|\b(?:na|preko|putem|kroz|via|on) signalu?\b"
)

# Word beginnings a sender's display name may not have, folded like the
# pattern above. These are the offices a person looking for a pet is ready
# to trust and obey: a vet, a shelter, the police, a rescue association, and
# the people who run this site. Nobody on the site is verified as any of
# them, so the name would be the only "proof", and a false one.
AUTHORITY_STEMS = (
    "veterinar",
    "sklonist",
    "azil",
    "policij",
    "udrug",
    "moderator",
    "administrator",
)
AUTHORITY_PATTERN = re.compile(r"\b(?:" + "|".join(AUTHORITY_STEMS) + r")")


def contains_phone_number(text: str) -> bool:
    """Whether libphonenumber finds a valid number, Croatian or international."""
    return phonenumbers.PhoneNumberMatcher(text, PHONE_REGION).has_next()


def leaving_site_signs(text: str) -> tuple[str, ...]:
    """PHONE and/or OTHER_APP, in that order, for what the text contains."""
    signs = []
    if contains_phone_number(text):
        signs.append(PHONE)
    if OTHER_APP_PATTERN.search(normalise(text)):
        signs.append(OTHER_APP)
    return tuple(signs)


def poses_as_authority(name: str, site_name: str) -> bool:
    """Whether a display name claims an office or the site's own name."""
    folded = normalise(name)
    if AUTHORITY_PATTERN.search(folded):
        return True
    site = normalise(site_name)
    return bool(site) and site in folded
