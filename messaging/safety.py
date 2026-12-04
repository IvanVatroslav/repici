"""Scam safeguards for messages.

Two kinds of checks, both run on every message:

* BLOCK: links and bank account numbers (IBAN-like strings) are refused with
  a friendly explanation. Phone numbers and email addresses are allowed:
  people need them to arrange a meeting.
* WARN: wording that documented lost-pet scams use (asking for money or fees,
  payment services, gift cards, SMS verification codes) is allowed but marked,
  and the recipient sees an extra warning above that message.

RISK_RULES below is the one place to edit the warning keywords. Patterns run
on a normalised copy of the text: lower case, Croatian letters folded to
ASCII (č ć -> c, š -> s, ž -> z, đ -> d), whitespace collapsed. Write
patterns in that folded form.
"""

import re
import unicodedata

# --- Blocked ----------------------------------------------------------------

# Common top-level domains, for links typed without "http" or "www".
_TLDS = (
    "com|net|org|hr|eu|info|biz|io|me|ly|co|app|dev|ai|link|site|online|shop|store|top|"
    "click|xyz|ru|de|at|si|ba|rs|uk|us|cc|tk|ml|ga|cf|gq|gl|gd|to|page|live|lol|icu|"
    "buzz|fun|space|website|club|vip|pro|tv|ws|su|cn|me"
)
URL_PATTERNS = [
    re.compile(r"\b[a-z][a-z0-9+.-]{1,15}://", re.IGNORECASE),  # any scheme://
    re.compile(r"(?<![\w@.-])www\d?\.", re.IGNORECASE),
    # bare domains like bit.ly/x or example.com, but not an email address
    re.compile(rf"(?<![\w@.-])(?:[a-z0-9-]+\.)+(?:{_TLDS})\b(?![@\w-])", re.IGNORECASE),
]

# Two letters, two check digits, then 11 to 30 letters or digits, optionally
# grouped with spaces or dashes (an IBAN as people type it).
IBAN_PATTERN = re.compile(r"\b[a-z]{2}\d{2}(?:[ -]?[a-z0-9]){11,30}\b", re.IGNORECASE)


# Links are blocked because scam messages lead people off the site, where no
# warning or moderator follows them (docs/DECISIONS.md, "Contact and scams").
def contains_url(text: str) -> bool:
    return any(p.search(text) for p in URL_PATTERNS)


def contains_iban(text: str) -> bool:
    for match in IBAN_PATTERN.finditer(text):
        compact = re.sub(r"[ -]", "", match.group())
        # Real IBANs are mostly digits; this keeps ordinary words out.
        if sum(c.isdigit() for c in compact) >= 10:
            return True
    # "IBAN: HR12" announces an account number even when the rest is cut off
    # or follows in the next message.
    return bool(re.search(r"\biban\b\W*[a-z]{2}\d{2}", text, re.IGNORECASE))


def blocked_reasons(text: str) -> list[str]:
    """Return "url" and/or "iban" if the text must not be sent."""
    # NFKC turns fullwidth and other compatibility forms of letters, digits
    # and dots into the plain characters a reader takes them for, so
    # "ＨＲ１２..." or "www．example．com" cannot slip past the patterns.
    # Look-alike letters of other alphabets and zero-width characters are
    # not covered: this is a brake, not proof against a determined sender.
    text = unicodedata.normalize("NFKC", text)
    reasons = []
    if contains_url(text):
        reasons.append("url")
    if contains_iban(text):
        reasons.append("iban")
    return reasons


# --- Warnings ---------------------------------------------------------------

# (category, pattern). Categories: money, payment, code, giftcard.
# Croatian stems are written without the ending so that cases match too
# (novac, novca, novce...). Deliberately left out because they are too common
# in harmless messages: "kod" alone (mostly means "at": "kod mene" = at my
# place), so codes are matched in context; "unaprijed"/"in advance" ("hvala
# unaprijed"); "kesica" (a food sachet, not "keš"); "lovu" ("u lovu" = hunting).
RISK_RULES: list[tuple[str, str]] = [
    # Money and fees, Croatian
    ("money", r"\bnovac\w*|\bnovc\w*|\blova\b|\bkes\b|\bkesom\b"),
    ("money", r"\b(?:eur|eura|euro|eure|kuna|kn)\b|€|\d\s*(?:eur|e|kn)\b"),
    ("money", r"\bplat(?:i|it|iti|is|im|ite|ila|io|ili|ati|iš)\b|\bplacanj\w*|\bplacen\w*"),
    ("money", r"\buplat\w*|\bisplat\w*|\bprebac\w* (?:novac|novce|lovu|iznos)"),
    ("money", r"\bnagrad\w*|\bnaknad\w*|\btroskov\w*|\bakontacij\w*|\bpredujam\w*"),
    ("money", r"\bkaucij\w*|\bdepozit\w*|\bbankovn\w*|\bracun za uplatu"),
    ("money", r"\bbroj (?:kartice|racuna)\b|\bkarticu\b|\bcvv\b"),
    # Money and fees, English
    ("money", r"\bmoney\b|\bcash\b|\bpay\b|\bpaid\b|\bpaying\b|\bpayment\w*|\bfee\b|\bfees\b"),
    ("money", r"\breward\w*|\bdeposit\w*|\bupfront\b|\bwire\b|\btransfer\w*"),
    ("money", r"\bbank\b|\bcard number\b|\bdollars?\b|\busd\b|\$\s*\d"),
    # Payment services
    (
        "payment",
        r"\bpaypal\b|\brevolut\b|\bkeks ?pay\b|\baircash\b|\bwestern union\b|\bmoneygram\b"
        r"|\bskrill\b|\bwise\b|\bvenmo\b|\bcash ?app\b|\bzelle\b|\bpaysafe\w*|\bcrypto\w*"
        r"|\bkripto\w*|\bbitcoin\w*|\bbtc\b|\busdt\b|\bbinance\b",
    ),
    # Gift cards and vouchers
    (
        "giftcard",
        r"\bgift ?cards?\b|\bpoklon ?kartic\w*|\bpoklon ?bon\w*|\bvauc\w*|\bvouchers?\b"
        r"|\bgoogle play\b|\bitunes\b|\bapple card\b|\bsteam\b|\bbon(?:a|ovi|ove)?\b"
        r"|\bdopun\w* (?:bon|kartic)\w*",
    ),
    # Verification codes (SMS account takeover)
    (
        "code",
        r"\bcodes?\b|\botp\b|\bpin\b|\bsifr\w*|\blozink\w*|\bpassword\b"
        r"|\b(?:sms|verifikacijsk\w*|potvrdn\w*|aktivacijsk\w*|sigurnosn\w*|jednokratn\w*"
        r"|autorizacijsk\w*) ?kod\w*"
        r"|\bkod\w* (?:iz|sa|s|sto|koji|kojeg|za potvrdu|za prijavu|od) ?(?:\w+ )?"
        r"(?:poruk\w*|sms\w*|mobitel\w*|stigao|stigne|dobi\w*)"
        r"|\b(?:posalji|proslijedi|reci|napisi|procitaj|javi|prepisi|daj)\w* (?:mi |nam )?"
        r"(?:taj |ovaj |onaj |svoj |tvoj )?kod\w*"
        r"|\bkodove\b",
    ),
]

_COMPILED = [(cat, re.compile(pattern)) for cat, pattern in RISK_RULES]
_FOLD = str.maketrans({"đ": "d", "Đ": "d"})


def normalise(text: str) -> str:
    """The text as the warning patterns see it, so "ŠIFRA" and "sifra" are one word."""
    # "đ" has no Unicode decomposition, so it is folded by hand; NFKD splits
    # č, ć, š and ž into a letter and a combining mark, which is then dropped.
    folded = unicodedata.normalize("NFKD", text.translate(_FOLD))
    ascii_ish = "".join(c for c in folded if not unicodedata.combining(c))
    return " ".join(ascii_ish.lower().split())


def risk_categories(text: str) -> list[str]:
    """Categories of risky wording found in the text, in a stable order."""
    norm = normalise(text)
    found = []
    for cat, pattern in _COMPILED:
        if cat not in found and pattern.search(norm):
            found.append(cat)
    return found
