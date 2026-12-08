"""What the public free-text fields of a report may not hold.

The name, the description, the area and the donation holder's name are
published as typed. A link, an email address, a user name such as
"@pero" or a bank account number there leads people off the site where no
warning follows them, so they are refused; the message rules
(messaging/safety.py) find the links and account numbers. A phone number
there skips the phone field's rules: libphonenumber's kind check
(contacts/phones.py), the "show my number" tick and the confirmed email
(contacts/disclosure.py), so it is refused as well.

These rules are stricter than the ones for messages between two people,
which may carry an address or a number: a report is read by everybody.

Private fields (the secret mark, the microchip number, the poster's own
contact fields) are not checked: nobody else sees them.
"""

import re
import unicodedata

from contacts.phones import text_contains_number
from core.characters import without_format_characters
from messaging.risk import LOOK_ALIKES, names_the_site
from messaging.safety import ABBREVIATIONS, blocked_reasons, normalise

# "bit(.)ly", "example[.]com", "x{.}hr": a dot dressed up so that a filter
# misses it and a person still reads it.
DRESSED_DOT = re.compile(r"[ \t]*[(\[{][ \t]*\.[ \t]*[)\]}][ \t]*")
# "example dot com", only before a common ending: "dot" and "točka" are
# ordinary words ("bijela točka na nosu"), so they are not read as a dot
# anywhere else.
SPELLED_DOT_ENDINGS = ("com", "hr", "net", "org", "ly", "me")
SPELLED_DOMAIN = re.compile(
    r"(?<![\w.-])[\w-]+\s+(?:dot|to[čc]ka)\s+(?:" + "|".join(SPELLED_DOT_ENDINGS) + r")\b",
    re.IGNORECASE,
)
# A spaced dot or a comma for the dot ("mace-zg . com", "mace-zg,com"),
# only before an ending that is no Croatian word ("me", "to" and "pet" are
# left out, so "Zvala me", "pas,to je" and "Arene, pet minuta" pass). A comma
# counts only with no space after it ("Zagreb, HR" passes).
LOOSE_DOT_ENDINGS = ("com", "net", "org", "hr", "eu", "info", "io", "ly", "cloud")
LOOSE_DOMAIN = re.compile(
    r"(?<![\w.-])[\w-]*[^\W\d_][\w-]*(?P<dot>[ \t]+\.[ \t]*|\.[ \t]+|,)(?P<ending>"
    + "|".join(LOOSE_DOT_ENDINGS)
    + r")\b(?![\w-])",
    re.IGNORECASE,
)
# Endings the message rules do not know (messaging/safety.py, _TLDS), and
# punycode ones. Not one written as a sentence starts ("doma.Pet dana"): a
# full stop with the space left out.
MORE_ENDINGS = re.compile(
    r"(?<![\w@.-])(?:[\w-]*[^\W\d_][\w-]*\.)+"
    r"(?P<ending>cloud|pet|pets|blog|art|help|today|life|world|email|news|social|chat|"
    r"gov|edu|xn--[a-z0-9-]+)\b(?![@\w-])",
    re.IGNORECASE,
)
# An IBAN with a space or a comma after its two letters, or commas between
# its groups ("HR 12 1001 ...", "HR12, 1001, ..."), which the message rule
# lets through. The two letters are followed by the two check digits, so
# the end of "chip" or "cip" before a microchip number is no IBAN.
LOOSE_IBAN = re.compile(
    r"\b[a-z]{2}[\s.,\-]{0,3}\d[\s.,\-]{0,3}\d(?:[\s.,\-]{0,3}[0-9a-z]){11,30}\b",
    re.IGNORECASE,
)
# The old Croatian account number: seven digits, a dash, ten digits
# ("2360000-1101234565"). A 15-digit microchip number is not one.
# Real account numbers are mostly digits; this many keeps words out.
ACCOUNT_MIN_DIGITS = 15
OLD_ACCOUNT = re.compile(r"(?<!\d)\d{7}[ \t]?-?[ \t]?\d{10}(?!\d)")
# "Telegram: nasaomacu": a chat app, a colon and one name. Only when the name
# ends the sentence or looks like a user name (a digit, "_" or "."), so
# "Facebook: objavljeno u grupi" passes.
APPS = (
    "telegram|insta|instagram|viber|whatsapp|wa|signal|snapchat|snap|tiktok|fb|facebook|"
    "fejs|messenger|discord|wechat|threema|skype|imessage"
)
APP_NAME = re.compile(
    rf"\b(?:{APPS})\s*:\s*(?:[\w.]*[\d_.][\w.]*\w|\w{{3,}}(?=\s*(?:$|[,;!?)\n]|\.(?:\s|$))))",
    re.IGNORECASE,
)
# Full stops of East Asian scripts, which NFKC leaves alone ("bit。ly").
OTHER_FULL_STOPS = str.maketrans({"。": ".", "｡": "."})
EMAIL_ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# "@pero_trazi_macku", "@pero.peric": a user name on another app. Not the
# "@" inside an email address, which EMAIL_ADDRESS finds.
HANDLE = re.compile(r"(?<![\w.+-])@[\w.]*\w")
# A date, "05.12.2026", "5. 12. 2026." (with or without the final dot),
# with an optional time after it ("18:30", "9.30"). Blanked out before
# looking for phone numbers: libphonenumber reads "05.12.2026 18:30" as a
# number.
DATE_AND_TIME = re.compile(
    r"\b\d{1,2}\.[ \t]?\d{1,2}\.[ \t]?\d{4}\b\.?(?:\s+\d{1,2}[:.]\d{2}(?!\d))?"
)
# Characters people put between the groups of a number that libphonenumber
# does not take as separators ("091,778,1234", "091*778*1234", "091_778_1234").
EXTRA_SEPARATORS = re.compile(r"[,*_]")
# A letter right before a digit ("mob0917781234"): libphonenumber needs a
# break there to see the number.
LETTER_THEN_DIGIT = re.compile(r"(?<=[^\W\d_])(?=\d)")
# Marks that dress up a digit without changing it: the keycap ("1⃣") and
# the emoji and text variation selectors ("1️⃣").
DIGIT_DRESSING = frozenset({"⃣", "︎", "️"})
# Words of the site's own voice, folded (messaging.safety.normalise), in
# Croatian and English. "Site staff" not after "building", "construction"
# or "camp": the people of a building site may well have found the cat.
_SITE_VOICE = r"(?:team|staff|admins?|administration|moderation|support)"
SPEAKS_FOR_THE_SITE = re.compile(
    r"\bsluzben\w* obavijest\w*|\bmoderator\w*|\bmoderacij\w*|\badministrator\w*"
    r"|\bofficial (?:notice|message|announcement|warning|statement|update|notification)\w*"
    r"|\b(?:verified|checked|approved|confirmed|reviewed) by (?:the |our )?(?:site |website )?"
    rf"{_SITE_VOICE}\b"
    r"|\b(?:message|notice|note|announcement|update) from (?:the |our )?(?:site |website )?"
    rf"{_SITE_VOICE}\b"
    r"|(?<!building )(?<!construction )(?<!camp )\b(?:web)?site "
    rf"{_SITE_VOICE}\b"
)
# An account number announced in English: "sort code 12-34-56", "routing
# number 021000021", "account no. 12345678". Only after the words, so a
# date, a time, a microchip or a house number is never one.
ANNOUNCED_ACCOUNT = re.compile(
    r"\b(?:sort ?code|routing (?:number|no)|account (?:number|no)|acct(?: no)?)\b\W{0,3}\d",
    re.IGNORECASE,
)


def readable(text: str) -> str:
    """The text as a person reads it: fullwidth and other compatibility
    forms as the plain characters (NFKC), invisible format characters
    dropped, and a dressed-up dot ("(.)", "[.]", "{.}") as a dot."""
    plain = without_format_characters(unicodedata.normalize("NFKC", text))
    return DRESSED_DOT.sub(".", plain.translate(OTHER_FULL_STOPS))


def _plain_digits(text: str) -> str:
    """Keycaps undressed, and digits of any script as 0 to 9."""
    out = []
    for character in text:
        if character in DIGIT_DRESSING:
            continue
        if unicodedata.category(character) == "Nd":
            character = str(unicodedata.decimal(character))
        out.append(character)
    return "".join(out)


def _is_sentence_start(match: re.Match) -> bool:
    """True for "Dubravi. Info: ..." or "doma.Pet dana": a full stop and a
    new sentence, not a link. An abbreviation with dots of its own counts
    as one word ("e.g.Today", "i.e.Help")."""
    before_ending = match.group()[: match.start("ending") - match.start()]
    abbreviation = before_ending.rstrip(". \t,").lower() in ABBREVIATIONS
    one_word = match.group().count(".") <= 1 or abbreviation
    comma = "," in (match.groupdict().get("dot") or "")
    return one_word and not comma and match["ending"].istitle()


def _contains_link(seen: str) -> bool:
    if SPELLED_DOMAIN.search(seen):
        return True
    return any(
        not _is_sentence_start(match)
        for rule in (LOOSE_DOMAIN, MORE_ENDINGS)
        for match in rule.finditer(seen)
    )


def _contains_account_number(seen: str) -> bool:
    for match in LOOSE_IBAN.finditer(seen):
        if sum(c.isdigit() for c in match.group()) >= ACCOUNT_MIN_DIGITS:
            return True
    return bool(OLD_ACCOUNT.search(seen) or ANNOUNCED_ACCOUNT.search(seen))


def contains_phone(text: str) -> bool:
    """True when the text holds a phone number, however it is spaced or dressed.

    Before libphonenumber looks (contacts/phones.py, Croatia, VALID
    leniency): dates with their time are blanked out, keycap and other
    Unicode digits become plain digits, ",", "*" and "_" count as spaces,
    and a letter glued to a number is set apart. So an age, a weight, a
    house number, a postcode, a date or a microchip number does not trip it.
    A number of any country written with "+" or "00" and its country code
    ("+44 7911 123456", "0049 151 23456789") is caught like a Croatian one.
    Not caught: a number without its leading 0 ("91 778 1234"), a foreign
    number in its own national form without the country code ("07911
    123456"), one with a letter for a digit ("O91") or spelled out in words.
    """
    prepared = DATE_AND_TIME.sub(" ", _plain_digits(readable(text)))
    prepared = EXTRA_SEPARATORS.sub(" ", prepared)
    prepared = LETTER_THEN_DIGIT.sub(" ", prepared)
    return text_contains_number(prepared)


def poses_as_site(text: str, site_name: str) -> bool:
    """True when the text names the site (in any case form, look-alike
    letters included) or speaks as its moderators: "SLUŽBENA OBAVIJEST
    Repića: ovaj je oglas provjerio moderator" reads as the site vouching for
    a report nobody checked.

    The name counts only with a capital first letter: "Repići" means
    "little tails", and "mačak s kratkim repićem" is a description."""
    if any(w[0].isupper() and names_the_site(w, site_name) for w in re.findall(r"\w+", text)):
        return True
    return bool(SPEAKS_FOR_THE_SITE.search(normalise(text.translate(LOOK_ALIKES))))


def refused_reasons(text: str) -> list[str]:
    """What a public field may not publish: "url", "iban", "email", "handle",
    "phone", in that order; empty when the text may be published."""
    seen = readable(text)
    reasons = blocked_reasons(seen)
    if "url" not in reasons and _contains_link(seen):
        reasons.insert(0, "url")
    if "iban" not in reasons and _contains_account_number(seen):
        reasons.insert(reasons.count("url"), "iban")
    if EMAIL_ADDRESS.search(seen):
        reasons.append("email")
    if HANDLE.search(seen) or APP_NAME.search(seen):
        reasons.append("handle")
    if contains_phone(text):
        reasons.append("phone")
    return reasons
