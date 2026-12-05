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
import unicodedata

from contacts import phones

from .safety import normalise

PHONE = "phone"
OTHER_APP = "other_app"

# Written in the folded form normalise() produces (lower case, no diacritics),
# without the ending, so "na Viberu" and "preko Telegrama" match too.
# "signal" alone also means phone reception ("nema signala"), so the app
# counts only after a word that says where to write.
OTHER_APP_PATTERN = re.compile(
    r"\bwhats ?app\w*|\bwatsap\w*|\bvatsap\w*|\bviber\w*|\btelegram\w*|\bmessenger\w*"
    r"|\b(?:na|preko|putem|kroz|via|on) signalu?\b"
)

# Offices a pet owner trusts, which nobody here verifies (folded word starts).
# Narrower where real names begin the same way: Veton, Polić, Mupa.
AUTHORITY_STEMS = (
    "veterinar",
    r"vet\.",
    "ambulant",
    "skloni",
    "dumovec",
    "azil",
    r"polic(?:ij|aj|e\b|ist)",
    r"mup\b",
    "redar",
    "udrug",
    "admin",
    "moder",
    "podrsk",
    "sluzb",
)
AUTHORITY_PATTERN = re.compile(r"\b(?:" + "|".join(AUTHORITY_STEMS) + r")")
# Letters of other alphabets that look like Latin ones ("Rеpići" with a
# Cyrillic "е"), read as the Latin letter before the name is matched.
LOOK_ALIKES = str.maketrans(
    "аеорсухіјкмнтвАЕОРСУХІЈКМНТВΑΒΕΖΗΙΚΜΝΟΡΤΥΧαιοκνρτυχ",
    "aeopcyxijkmhtbAEOPCYXIJKMHTBABEZHIKMNOPTYXaiokvptux",
)


def leaving_site_signs(text: str) -> tuple[str, ...]:
    """PHONE and/or OTHER_APP, in that order, for what the text contains."""
    signs = []
    if phones.text_contains_number(text):
        signs.append(PHONE)
    if OTHER_APP_PATTERN.search(normalise(text)):
        signs.append(OTHER_APP)
    return tuple(signs)


def site_name_pattern(site_name: str) -> re.Pattern | None:
    """The site's name in any case form: "Repića" and "Repićima" match
    "Repići". The folded name less its final vowels, then at least one more
    letter, so the surname "Repić" is not the site; None when that stem is
    too short to match safely."""
    folded = normalise(site_name)
    stem = folded.rstrip("aeiou")
    if len(stem) < 4:
        return None
    ending = r"[a-z]" if stem != folded else r"\b"
    return re.compile(r"\b" + re.escape(stem) + ending)


def names_the_site(text: str, site_name: str) -> bool:
    """Whether the text has a word that is the site's name in some case form."""
    pattern = site_name_pattern(site_name)
    return bool(pattern and pattern.search(normalise(text.translate(LOOK_ALIKES))))


def poses_as_authority(name: str, site_name: str) -> bool:
    """Whether a display name claims an office or the site's own name."""
    folded = normalise(name.translate(LOOK_ALIKES))
    return bool(AUTHORITY_PATTERN.search(folded)) or names_the_site(name, site_name)


def mixes_alphabets(name: str) -> bool:
    """Whether a name has Latin letters and letters of another alphabet: a
    disguise ("Rеpići" with a Cyrillic "е"), not how anybody writes a name.
    A name wholly in Cyrillic or Greek is fine."""
    scripts = {unicodedata.name(c, "?").split()[0] for c in name if c.isalpha()}
    return "LATIN" in scripts and len(scripts) > 1
