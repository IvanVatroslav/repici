"""Scam safeguards for messages.

Two kinds of checks, both run on every message:

* BLOCK: links and bank account numbers (IBAN-like strings) are refused with
  a friendly explanation. Phone numbers and email addresses are allowed:
  people need them to arrange a meeting.
* WARN: wording that documented lost-pet scams use (asking for money or fees,
  payment services, gift cards, SMS verification codes) is allowed but marked,
  and the recipient sees an extra warning above that message.

RISK_RULES and REQUEST_RULES below, Croatian and English, are the places
to edit the warning keywords: a message is warned about when anything in
either list matches. REQUEST_RULES are the narrower ones, wording that asks
somebody to pay, send or transfer money, buy a gift card or pass on a code;
only they hold a found or spotted report for a moderator
(flags/screening.py), so "found near the bank" stays public
(docs/DECISIONS.md, "Text rules read English too"). English nouns with an
everyday meaning warn only in context: "bank" (a landmark), "wire" (a
fence), "transfer" (a tram stop), "pin" (the map's pin), "paid" ("I paid
the vet"), "wise", "steam", "petrol station", a taxi alone. Patterns run
on a normalised copy of the text: lower case, Croatian letters folded to
ASCII (č ć -> c, š -> s, ž -> z, đ -> d), whitespace collapsed. Write
patterns in that folded form.
"""

import re
import unicodedata

from core.characters import without_format_characters

# --- Blocked ----------------------------------------------------------------

# Common top-level domains, for links typed without "http" or "www".
_TLDS = (
    "com|net|org|hr|eu|info|biz|io|me|ly|co|app|dev|ai|link|site|online|shop|store|top|"
    "click|xyz|ru|de|at|si|ba|rs|uk|us|cc|tk|ml|ga|cf|gq|gl|gd|to|page|live|lol|icu|"
    "buzz|fun|space|website|club|vip|pro|tv|ws|su|cn"
)
# Domain endings that are also words a sentence starts with ("To je moja
# maca", "Su ga hranili", "Si doma?", "De si?"; "at" for English): people in
# a hurry skip the space after a full stop.
SENTENCE_WORD_TLDS = frozenset({"to", "su", "si", "me", "ba", "at", "de"})
# Abbreviations that end in a full stop of their own: "npr.to" is "npr. to",
# "e.g.to" is "e.g. to". Written without their last dot, lower case.
ABBREVIATIONS = frozenset(
    {"npr", "tj", "itd", "sl", "tzv", "ul", "br"}
    | {"e.g", "eg", "i.e", "ie", "etc", "approx", "st", "rd", "ave", "nr", "no", "vs", "ca"}
)

_SCHEME = re.compile(r"\b[a-z][a-z0-9+.-]{1,15}://", re.IGNORECASE)  # any scheme://
_WWW = re.compile(r"(?<![\w@.-])www\d?[ \t]?\.", re.IGNORECASE)
# Bare domains like bit.ly/x or example.com, but not an email address. Labels
# take any letter, so "šapa.hr" counts, and one space before a dot does not
# hide a link ("example .com").
_BARE_DOMAIN = re.compile(
    rf"(?<![\w@.-])(?P<labels>(?:[\w-]+[ \t]?\.)+)(?P<tld>{_TLDS})\b(?![@\w-])", re.IGNORECASE
)

# Two letters, two check digits, then 11 to 30 letters or digits, grouped
# with spaces, line breaks, dots or dashes or not at all.
_IBAN_GROUPING = r"[\s.\-]"
# Real IBANs are mostly digits; this many keeps ordinary words out.
IBAN_MIN_DIGITS = 10
# A negation counts within this many words before a request.
NEGATION_WORDS_BEFORE = 4
IBAN_PATTERN = re.compile(
    rf"\b[a-z]{{2}}\d{{2}}(?:{_IBAN_GROUPING}{{0,3}}[a-z0-9]){{11,30}}\b", re.IGNORECASE
)


def _is_sentence_break(match: re.Match, text: str) -> bool:
    """True when "word.To" is a full stop with the space left out, not a link.

    Only for an ending in ``SENTENCE_WORD_TLDS`` with no path after it, and
    then only after an abbreviation ("npr.to", "e.g.at"), or after one word
    when the ending is written as a sentence starts (a capital, then small
    letters). So
    "example.to", "EXAMPLE.TO", "t.Me/x" and "moja.stranica.To" stay links.
    The price: "example.To" gets through. Scam links need a path or a known
    name far more often than a bare domain in exactly that spelling.
    """
    ending = match["tld"]
    if ending.lower() not in SENTENCE_WORD_TLDS:
        return False
    if text[match.end() : match.end() + 1] == "/":
        return False
    word = match["labels"].rstrip(". \t").lower()
    # "e.g" and "i.e" have a dot inside, so they are checked before the count.
    if word in ABBREVIATIONS:
        return True
    return match["labels"].count(".") == 1 and ending.istitle()


# Links are blocked because scam messages lead people off the site, where no
# warning or moderator follows them (docs/DECISIONS.md, "Contact and scams").
def contains_url(text: str) -> bool:
    if _SCHEME.search(text) or _WWW.search(text):
        return True
    return any(not _is_sentence_break(m, text) for m in _BARE_DOMAIN.finditer(text))


def contains_iban(text: str) -> bool:
    for match in IBAN_PATTERN.finditer(text):
        compact = re.sub(_IBAN_GROUPING, "", match.group())
        if sum(c.isdigit() for c in compact) >= IBAN_MIN_DIGITS:
            return True
    # "IBAN: HR12" announces an account number even when the rest is cut off
    # or follows in the next message.
    return bool(re.search(r"\biban\b\W*[a-z]{2}\d{2}", text, re.IGNORECASE))


def blocked_reasons(text: str) -> list[str]:
    """Return "url" and/or "iban" if the text must not be sent.

    Read as a person reads it: NFKC turns fullwidth and other compatibility
    forms into the plain characters ("ＨＲ１２...", "www．example．com"), and
    invisible format characters (zero-width spaces, soft hyphens) are dropped.

    Still not covered: look-alike letters of other alphabets (a Cyrillic
    "а"), a dot spelled out ("example dot com") or spaced on both sides,
    endings missing from ``_TLDS`` (non-Latin ones among them), an IBAN with
    words or more than three separators between its groups, and
    "example.To" (see ``_is_sentence_break``). This is a brake, not proof
    against a determined sender.
    """
    text = without_format_characters(unicodedata.normalize("NFKC", text))
    reasons = []
    if contains_url(text):
        reasons.append("url")
    if contains_iban(text):
        reasons.append("iban")
    return reasons


# --- Warnings ---------------------------------------------------------------

# (category, pattern). Croatian stems are written without the ending so that
# cases match too (novac, novca, novce...). Deliberately left out because they
# are too common in harmless messages: "kod" alone (mostly means "at": "kod
# mene" = at my place), so codes are matched in context; "unaprijed"/"in
# advance" ("hvala unaprijed"); "kesica" (a food sachet); "lovu" ("u lovu").
CATEGORIES = ("money", "payment", "giftcard", "code")
_MONEY_OR_TRANSPORT = r"(?:uplat|plat|pare|novac|novc|eur|prijevoz|benzin|goriv|trosk|trosak|kn\b)"
_MONEY_OR_TRANSPORT_EN = (
    r"(?:\b(?:pay|money|cash|euro|eur\b|pound|dollar|fee|cost|expense|fuel|petrol|transport"
    r"|deposit|transfer|courier|shipping|delivery)\w*|[€£$])"
)
_IN_ADVANCE_EN = r"(?:in advance|up ?front)\b"
# An SMS code's digits without the word "code"; "kod broja 12" must stay out.
_CODE_DIGITS = r"(?:brojev\w*|brojk\w*|znamenk\w*|broj (?:koji|sto|iz))"
_ARRIVES = r"(?:stig(?:ne|nu|la|lo|le|li|ao|o)|poruk\w*|sms\w*)"
# The same in English: "the 6 digits you get by text", "the number that
# arrives by SMS". "Numbers" only after "the" or a count: "call my number,
# you'll get me" is a phone number, not a code.
_CODE_DIGITS_EN = (
    r"(?:\b(?:codes?|digits|otp|pin)"
    r"|\b(?:the|those|these|that|\d+|four|five|six|eight) (?:digits?|numbers?))"
)
_ARRIVES_EN = (
    r"(?:you (?:get|got|receive|received|will get|will receive)|you'll (?:get|receive)"
    r"|(?:that|which) (?:arrives?|arrived|comes|came)|arrives?"
    r"|(?:by|via) (?:text|sms)|in (?:a|the|your) (?:text|sms))"
)
# The gap between the words of a request: anything but a word or a clause
# break, so "She needs a vet, I cover the costs" is two clauses, not a request.
_GAP = r"[^\w,.!?;:]+"
_WORDS_BETWEEN = rf"{_GAP}(?:\w+{_GAP}){{0,4}}?"
# What a request asks for: money, an amount or a cost, in either language.
# Not transport alone: "I can bring her by taxi" is an honest offer.
_AMOUNT = (
    r"(?:\b\d+ ?(?:e|eur(?:a|o|e|i|u|os|om)?|kn|kuna|pounds?|dollars?|gbp|usd)\b"
    r"|[€£$] ?\d|\b\d+ ?[€£$])"
)
_MONEY_OBJECT = (
    r"(?:\b(?:novac|novc\w*|pare|para|parama|lov[ua]|kes|eur(?:a|o|e|i|u|os|om)?|kn|kun[ae]?"
    r"|iznos\w*|trosak|trosk\w*|naknad\w*|money|cash|pounds?|dollars?|usd|gbp|fees?|costs?"
    rf"|expenses?|deposit|payment)\b|[€£$]|{_AMOUNT})"
)
# What wanting or needing asks for: money, a reward or fuel, not costs ("she
# needs a vet, costs are covered" is honest).
_WANTED = (
    r"(?:\b(?:nagrad\w*|reward\w*|novac|novc\w*|pare|para|lov[ua]|kes|eur(?:a|o|e|i|u|os|om)?"
    r"|kn|kun[ae]?|naknad\w*|money|cash|pounds?|dollars?|fee|fees|deposit|payment|benzin\w*"
    rf"|goriv\w*|fuel|petrol)\b|[€£$]|{_AMOUNT})"
)
_PAYMENT_SERVICES = (
    r"\bpaypal\w*|\brevolut\w*|\bkeks ?pay\b|\baircash\w*|\bwestern union\b|\bmoneygram\b"
    r"|\bskrill\b|\bvenmo\b|\bcash ?app\b|\bzelle\b|\bpaysafe\w*|\bcrypto\w*"
    r"|\bkripto\w*|\bbitcoin\w*|\bbtc\b|\busdt\b|\bbinance\b"
)
_GIFT_CARDS = (
    r"(?:gift ?cards?|poklon ?kartic\w*|poklon ?bon\w*|vauc\w*|vouchers?|google play|itunes"
    r"|apple card|steam (?:card|gift|wallet|voucher|code|kartic|bon|kod|vauc)\w*|paysafe\w*"
    r"|bon(?:a|ovi|ove)?\b|dopun\w* (?:bon|kartic)\w*)"
)
RISK_RULES: list[tuple[str, str]] = [
    # Money and fees, Croatian
    ("money", r"\bnovac\w*|\bnovc\w*|\blova\b|\bkes\b|\bkesom\b"),
    ("money", r"\b(?:eur|eura|euro|eure|kuna|kn)\b|€|\d\s*(?:eur|e|kn)\b"),
    ("money", r"\bplat(?:i|it|iti|is|im|ite|ila|io|ili|ati|iš)\b|\bplacanj\w*|\bplacen\w*"),
    ("money", r"\buplat\w*|\bisplat\w*|\bprebac\w* (?:novac|novce|lovu|iznos)"),
    ("money", r"\bnagrad\w*|\bnaknad\w*|\btroskov\w*|\bakontacij\w*|\bpredujam\w*"),
    ("money", r"\bkaucij\w*|\bdepozit\w*|\bbankovn\w*|\bracun za uplatu"),
    ("money", r"\bbroj (?:kartice|racuna)\b|\bkarticu\b|\bcvv\b"),
    # The fake finder's fees: "pokrij trošak prijevoza", "treba mi za benzin",
    # "šalješ mi pare". Not "benzinska" (a petrol station is a landmark).
    ("money", r"\btrosak\b|\btrosk\w*|\bpare\b|\bparama\b"),
    ("money", r"\bbenzin(?:a|u|om)?\b|\bgoriv(?:o|a|u|om)\b"),
    # Money and fees, English
    ("money", r"\bmoney\b|\bcash\b|\bpay\b|\bpaying\b|\bpayment\w*|\bfee\b|\bfees\b"),
    ("money", r"\b(?:be|get|gets|getting|being) paid\b"),
    ("money", r"\breward\w*|\bdeposit\w*|\bupfront\b|\bup front\b"),
    (
        "money",
        r"\bwir(?:e|ed|ing) (?:me |us |it |the )?(?:money|funds|cash|transfer|payment|\d|[€£$])"
        r"|\b(?:bank|wire|money) transfer\w*"
        r"|\btransfer\w* (?:(?:me|us|it|the) )?(?:money|funds|cash|amount|payment|sum|\d|[€£$])",
    ),
    (
        "money",
        r"\bbank (?:account|details|transfer|card|number|info\w*)|\b(?:to|into) (?:my|your) bank\b"
        r"|\bsort ?code\b|\brouting (?:number|no)\b|\baccount (?:number|no|details)\b"
        r"|\bcard (?:number|details)\b|\bdollars?\b|\busd\b|\bpounds\b|\bgbp\b|\$\s*\d|£\s*\d",
    ),
    # The fake finder's fees in English: "money for petrol", "the courier",
    # "my travel costs". Not "petrol station" (a landmark) or a taxi alone.
    (
        "money",
        r"\b(?:petrol|fuel)\b(?! station| pump)|\bgas money\b|\bcourier\w*|\bshipping\b"
        r"|\b(?:taxi|cab) (?:fare|money)\b"
        r"|\b(?:travel|transport|delivery|shipping|courier|taxi|petrol|fuel|my|your|the)"
        r" (?:costs?|expenses?|charges?)\b|\bexpenses\b",
    ),
    # Payment services. "Wise" only as a service: "it would be wise" is not.
    ("payment", _PAYMENT_SERVICES),
    (
        "payment",
        r"\b(?:via|on|by|through|with|to|na|preko|putem) wise\b"
        r"|\bwise (?:transfer|account|app|card|racun)\w*",
    ),
    # Gift cards and vouchers
    ("giftcard", rf"\b{_GIFT_CARDS}"),
    # Verification codes (SMS account takeover): the bare words. The PIN only
    # as a code ("PIN code", "your PIN", "send me the PIN"), not the map's pin.
    (
        "code",
        r"\bcodes?\b|\botp\b|\bsifr\w*|\blozink\w*|\bpassword\b|\bkodove\b"
        r"|\bpin ?(?:code|number|kod|broj)\w*|\b(?:your|ur|tvoj\w*|svoj\w*) pin\b"
        r"|\b(?:send|tell|give|read|text|posalji|reci|daj|javi|napisi|procitaj)\w*"
        r" (?:me |us |mi |nam )?(?:the |your |that |taj |svoj |tvoj )?pin\b"
        r"|\bkoji (?:ti |vam )?je pin\b",
    ),
]

REQUEST_RULES: list[tuple[str, str]] = [
    # Croatian: "uplati", "platite", "plaćaš" ask the reader to pay, whatever
    # follows. "Platio sam" (I paid) and "platim" (I pay) do not.
    ("money", r"\b(?:uplat|plat)(?:i|ite|is|iti|it)\b|\bplaca(?:s|te|j|jte)\b"),
    # Send, transfer or cover, and money: "šalješ mi pare", "pokrij trošak
    # prijevoza", "send me 50 euros", "cover my expenses". Not the finder's
    # own offer: "I cover the costs myself".
    (
        "money",
        r"(?<!\bi )(?<!\bwe )(?<!i'll )(?<!we'll )(?<!\bi will )(?<!\bwe will )(?<!\bi can )"
        r"(?<!\bwe can )\b(?:posalj\w*|poslat\w*|salj(?:i|ite|es|ete)|slati|prebac\w*"
        r"|pokri(?:j|jte|jes|ti|t)|dajte|daj|donesi\w*|send\w*|transfer\w*|wire|wired|give|bring|cover|lend)"
        + _WORDS_BETWEEN
        + _MONEY_OBJECT,
    ),
    # English "pay" asks; "paid" reports ("I paid the vet myself").
    ("money", r"\bpay\b|\bpayment (?:of|first|required|needed|is required)\b"),
    # A fee for the return: "uz naknadu", "for a small fee", "a deposit".
    (
        "money",
        r"\b(?:uz|za) (?:malu |simbolicnu |neku )?naknad\w*|\bnaknad\w* (?:od|je|iznosi|za)\b"
        r"|\bkaucij\w*|\bakontacij\w*|\bpredujam\w*|\bdepozit\w*"
        r"|\b(?:for a|a small|small|my|delivery|courier|transport|shipping|handling|finders?"
        r"|finder's|return|release|boarding|rehoming) fees?\b|\bfees? of\b"
        r"|\b(?:a|small|the) deposit\b|\bdeposit (?:of|first)\b",
    ),
    # "Unaprijed" or "in advance" only next to money or transport: "hvala
    # unaprijed" and "thanks in advance" are polite.
    (
        "money",
        rf"\b{_MONEY_OR_TRANSPORT}\w*\W+(?:\w+\W+){{0,4}}unaprijed\b"
        rf"|\bunaprijed\W+(?:\w+\W+){{0,4}}{_MONEY_OR_TRANSPORT}"
        rf"|{_MONEY_OR_TRANSPORT_EN}\W+(?:\w+\W+){{0,4}}?{_IN_ADVANCE_EN}"
        rf"|\b{_IN_ADVANCE_EN}\W*(?:\w+\W+){{0,4}}?{_MONEY_OR_TRANSPORT_EN}",
    ),
    # Wanting money or a reward: "tražim nagradu", "I expect 50 euros".
    (
        "money",
        r"\b(?:trazi\w*|ocekuj\w*|zeli\w*|hocu|treba\w*|trebat\w*|potrebn\w*|want\w*"
        r"|expect\w*|requir\w*|ask\w*|need\w*|demand\w*)" + _WORDS_BETWEEN + _WANTED,
    ),
    # The animal back for money: "vratit ću je za 50 eura", "return him for a reward".
    (
        "money",
        r"\b(?:vrac\w*|vrati\w*|dovez\w*|dovoz\w*|donij\w*|donos\w*|preda\w*|return\w*|bring"
        r"|give|hand|deliver\w*)"
        + _WORDS_BETWEEN
        + r"(?:uz|za|nakon|kad|ako|tek|for|after|once|when|if)"
        + _WORDS_BETWEEN
        + r"(?:nagrad\w*|reward|naknad\w*|novac|novc\w*|pare|money|cash|fee\b|"
        + _AMOUNT
        + ")",
    ),
    # Telling where to pay: a payment service has no harmless use in a report.
    ("payment", _PAYMENT_SERVICES),
    ("payment", r"\b(?:via|on|by|through|with|to|na|preko|putem) wise\b"),
    # Buying or sending a gift card: "kupi bon", "send me an iTunes card".
    (
        "giftcard",
        r"\b(?:kupi|kupite|posalji|posaljite|buy|send|get)\w*" + _WORDS_BETWEEN + _GIFT_CARDS,
    ),
    # Croatian codes asked for in context.
    (
        "code",
        r"\b(?:sms|verifikacijsk\w*|potvrdn\w*|aktivacijsk\w*|sigurnosn\w*|jednokratn\w*"
        r"|autorizacijsk\w*) ?kod\w*"
        r"|\bkod\w* (?:iz|sa|s|sto|koji|kojeg|za potvrdu|za prijavu|od) ?(?:\w+ )?"
        r"(?:poruk\w*|sms\w*|mobitel\w*|stigao|stigne|dobi\w*)"
        r"|\b(?:posalji|proslijedi|reci|napisi|procitaj|javi|prepisi|daj)\w* (?:mi |nam )?"
        r"(?:taj |ovaj |onaj |svoj |tvoj )?kod\w*"
        # "Poslat ću ti kod na mobitel", "proslijedi mi ga", "pročitaj mi te brojeve".
        r"|\bkod\w* na (?:mobitel|mob|broj|telefon)\w*"
        r"|\b(?:proslijedi|procitaj|javi|reci|prepisi)\w* mi"
        r" (?:ga|ih|te brojeve|brojeve|taj broj|broj koji|broj sto)\b"
        rf"|\b{_CODE_DIGITS}\W+(?:\w+\W+){{0,4}}?{_ARRIVES}\b"
        rf"|\bporuk\w*\W+(?:\w+\W+){{0,3}}?{_CODE_DIGITS}",
    ),
    # English codes asked for: "send me the code", "the 6 digits you get by
    # text", "the number that arrives by SMS", "your verification code".
    (
        "code",
        r"\b(?:sms|text|verification|security|confirmation|activation|one ?time|one-time|login"
        r"|access|whatsapp) codes?\b"
        r"|\b(?:send|tell|give|read|forward|text|type|share|say|write|enter|pass)\w*"
        r" (?:it |them )?(?:to )?(?:me |us )?(?:the |that |this |your |those |these |a )?"
        r"(?:\w+ )?(?:codes?|otp|pin|password|passcode|digits)\b"
        rf"|{_CODE_DIGITS_EN}\W+(?:\w+\W+){{0,4}}?{_ARRIVES_EN}\b",
    ),
]

# Words that turn a request round: "ne šalji novac", "I don't want a
# reward", "never send anyone the code". They count in the request itself
# and in the four words before it, within its clause.
NEGATIONS = frozenset(
    {"ne", "nemoj", "nemojte", "nisam", "nije", "nema", "bez", "nikad", "nikada", "nikome"}
    | {"don't", "dont", "not", "no", "never", "without", "won't", "wont", "needn't"}
)
_CLAUSE_BREAK = re.compile(r"[.!?;:,]")
_WORD = re.compile(r"[\w']+")

_COMPILED = [(cat, re.compile(pattern)) for cat, pattern in RISK_RULES + REQUEST_RULES]
_REQUESTS = [(cat, re.compile(pattern)) for cat, pattern in REQUEST_RULES]
_FOLD = str.maketrans({"đ": "d", "Đ": "d"})


def normalise(text: str) -> str:
    """The text as the warning patterns see it, so "ŠIFRA" and "sifra" are one word."""
    # "đ" has no Unicode decomposition, so it is folded by hand; NFKD splits
    # č, ć, š and ž into a letter and a combining mark, which is then dropped.
    folded = unicodedata.normalize("NFKD", text.translate(_FOLD))
    ascii_ish = "".join(c for c in folded if not unicodedata.combining(c))
    return " ".join(ascii_ish.lower().split())


def risk_categories(text: str) -> list[str]:
    """Categories of risky wording found in the text, in the order of ``CATEGORIES``."""
    norm = normalise(text)
    found = {cat for cat, pattern in _COMPILED if pattern.search(norm)}
    return [cat for cat in CATEGORIES if cat in found]


def _is_negated(norm: str, match: re.Match) -> bool:
    """Whether a negation sits in the request or in the four words before
    it, within its clause: "ne šalji novac", "I don't want a reward"."""
    clause_before = _CLAUSE_BREAK.split(norm[: match.start()])[-1]
    words = _WORD.findall(clause_before)[-NEGATION_WORDS_BEFORE:] + _WORD.findall(match.group())
    return not NEGATIONS.isdisjoint(words)


def request_categories(text: str) -> list[str]:
    """Categories in which the text asks somebody to pay, send or transfer
    money, buy a gift card or pass on a code (``REQUEST_RULES``), in the
    order of ``CATEGORIES``. A word that only occurs ("found near the bank",
    "I paid the vet") is no request."""
    norm = normalise(text)
    found = {
        cat
        for cat, pattern in _REQUESTS
        if any(not _is_negated(norm, match) for match in pattern.finditer(norm))
    }
    return [cat for cat in CATEGORIES if cat in found]
