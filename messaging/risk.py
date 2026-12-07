"""Signs that a message leads off the site, and names that pose as an authority.

Next to messaging/safety.py (what is refused, and wording about money and
codes), these checks cover what a keyword list cannot.

* ``warning_signs``: a phone number or the name of a chat app in a message
  from the person who wrote to the poster, and a special-tariff number from
  anybody. Phone numbers and apps are ordinary between honest people, so
  nothing is refused; the warning is advice, because "write to me on
  WhatsApp" is the documented opening of a fake-finder scam. Confirming an
  address takes one click, so it is no sign of honesty and plays no part.
* ``poses_as_authority`` and ``mixes_alphabets``: the optional first name
  on the contact form is shown above every message, so "Veterinarska
  stanica", the site's own name or a name in disguise would lend a stranger
  an authority nobody checked.
"""

import re
import unicodedata

from contacts import phones

from .safety import normalise

# A shorter stem of the site's name would match ordinary words.
SHORTEST_SITE_STEM = 4
PHONE = "phone"
OTHER_APP = "other_app"
SPECIAL_TARIFF = "special_tariff"

# Written in the folded form normalise() produces (lower case, no diacritics),
# without the ending, so "na Viberu" and "preko Telegrama" match too.
# "signal" alone also means phone reception ("nema signala"), so the app
# counts only after a word that says where to write. "WeChat", not "we
# chat"; "insta" whole, not "instalirati". "dm" only as "DM me", "in my
# DMs", "u DM": "kod dm-a" is the drugstore. Since 5 December 2026 the
# apps and wording of English messages too.
OTHER_APP_PATTERN = re.compile(
    r"\bwhats ?app\w*|\bwatsap\w*|\bvatsap\w*|\bviber\w*|\btelegram\w*|\bmessenger\w*"
    r"|\b(?:na|preko|putem|kroz|via|on|over|use) signal(?:u|a|om)?\b"
    r"|\binsta(?:gram\w*)?\b|\bdiscord\w*|\bsnapchat\w*|\bwechat\w*|\bthreema\w*|\bskype\w*"
    r"|\bskajp\w*|\bimessage\w*|\bfacetime\w*"
    r"|\b(?:dm|pm|inbox) (?:me|us)\b|\b(?:send|write) (?:me |us )?(?:a |an )?(?:dm|pm)\b"
    r"|\bin (?:my|the|your) (?:dms?|pms?|inbox)\b"
    r"|\b(?:u|na) (?:moj |moje )?(?:dm|pm|inbox\w*)\b(?!-)"
)

# Offices a pet owner trusts, which nobody here verifies (folded word starts).
# Narrower where real names begin the same way: Veton, Polić, Mupa, Drago.
# "vet", "dr" and "skl" count only as whole words, with or without a dot.
AUTHORITY_STEMS = (
    "veterin",
    r"vet\b",
    r"dr\b",
    r"skl\b",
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
    # English. Whole words where a name begins the same way: Teamo, Staffan,
    # Doctorow. A person called Charity, or with the surname Warden, is
    # refused: the price of catching "Animal Charity" and "Dog Warden".
    "shelter",
    "clinic",
    "hospital",
    "rescue",
    "animal control",
    "offic",
    "support",
    "customer",
    "servic",
    r"staff\b",
    r"team\b",
    r"charit(?:y|ies)\b",
    "foundation",
    r"warden\b",
    "council",
    "municipal",
    "city hall",
    "sanctuar",
    "humane",
    r"a?spca\b",
    r"rspca\b",
    r"doctor\b",
    "help ?desk",
    "authorit",
    "department",
    "police",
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


def warning_signs(text: str, by_sender: bool) -> tuple[str, ...]:
    """What the "Oprezno" box says about a message, by what it says and who
    wrote it, never by whether an address is confirmed (docs/DECISIONS.md,
    "Warnings depend on the message and its author").

    A phone number or a chat app counts only from the person who wrote to
    the poster (``by_sender``): that is how a fake finder leads an owner off
    the site. A special-tariff number counts from anybody.
    """
    signs = list(leaving_site_signs(text)) if by_sender else []
    if phones.text_contains_special_tariff(text):
        signs.append(SPECIAL_TARIFF)
    return tuple(signs)


def site_name_pattern(site_name: str) -> re.Pattern | None:
    """The site's name in any case form: "Repića" and "Repićima" match
    "Repići". The folded name less its final vowels, then at least one more
    letter, so the surname "Repić" is not the site; None when that stem is
    too short to match safely."""
    folded = normalise(site_name)
    stem = folded.rstrip("aeiou")
    if len(stem) < SHORTEST_SITE_STEM:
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
