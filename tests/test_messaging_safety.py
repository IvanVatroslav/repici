"""The block and warning rules in messaging/safety.py, and address normalisation.

Add an example here whenever you change RISK_RULES.
"""

import pytest

from messaging import safety
from messaging.models import email_hash, normalise_email


@pytest.mark.parametrize(
    "text",
    [
        "https://example.com/macka",
        "http://192.168.0.1/x",
        "Pogledaj www.example.hr",
        "bit.ly/abc123",
        "t.me/prevarant",
        "Slike: primjer.com/foto",
        "HXXP? ne, ovo: ftp://files.example.org",
    ],
)
def test_links_are_blocked(text):
    assert "url" in safety.blocked_reasons(text)


@pytest.mark.parametrize(
    "text",
    [
        "HR1210010051863000160",
        "Uplati na HR12 1001 0051 8630 0016 0",
        "iban: DE89 3704 0044 0532 0130 00",
        "IBAN HR12-1001-0051-8630-0016-0",
    ],
)
def test_ibans_are_blocked(text):
    assert "iban" in safety.blocked_reasons(text)


@pytest.mark.parametrize(
    "text",
    [
        "Nazovi me na 091 555 1234",
        "+385 91 555 1234",
        "Piši mi na ana.finder@gmail.com",
        "Vidimo se u 17.30 kod Konzuma.",
        "Mačka.Ona je siva",
        "Imaš li broj čipa? 191100000123456",
        "Ulica Grada Vukovara 12a",
    ],
)
def test_ordinary_messages_are_not_blocked(text):
    assert safety.blocked_reasons(text) == []


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("Trebam 50 eura za prijevoz", "money"),
        ("Pošalji 100€ unaprijed", "money"),
        ("Moraš platiti veterinara prije nego što ti je vratim", "money"),
        ("Uplati akontaciju", "money"),
        ("Daj mi keš", "money"),
        ("Please send money for the vet fee", "money"),
        ("I want a reward first", "money"),
        ("Pošalji preko Revoluta ili KEKS Pay", "payment"),
        ("Western Union is fine", "payment"),
        ("Kupi mi poklon karticu", "giftcard"),
        ("Google Play gift card", "giftcard"),
        ("Pošalji mi kod iz poruke", "code"),
        ("Molim te, SMS kod koji ti je stigao", "code"),
        ("Reci mi verifikacijski kod", "code"),
        ("Koja je šifra?", "code"),
        ("Send me the code you received", "code"),
        ("What's the OTP?", "code"),
    ],
)
def test_risky_wording_is_detected(text, category):
    assert category in safety.risk_categories(text)


@pytest.mark.parametrize(
    "text",
    [
        "Mačka je kod mene, javi se",
        "Vidio sam ju kod Konzuma",
        "Hvala unaprijed!",
        "Dajem joj kesicu hrane",
        "Mačka je u lovu po dvorištu",
        "I love this cat, she is lovely",
        "Imaš li fotografiju od danas?",
        "Bila je kod susjeda u podrumu",
    ],
)
def test_ordinary_wording_is_not_flagged(text):
    assert safety.risk_categories(text) == []


def test_croatian_letters_are_folded():
    assert safety.normalise("ŠIFRA Čađa") == "sifra cada"
    assert "code" in safety.risk_categories("ŠIFRU mi pošalji")


def test_rules_live_in_one_list():
    categories = {cat for cat, _pattern in safety.RISK_RULES}
    assert categories == {"money", "payment", "code", "giftcard"}


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Ana@Example.org", "ana@example.org"),
        (" ana@example.org ", "ana@example.org"),
        ("ana+lost@example.org", "ana@example.org"),
        ("a.n.a@gmail.com", "ana@gmail.com"),
        ("ana@googlemail.com", "ana@gmail.com"),
    ],
)
def test_email_normalisation(a, b):
    assert normalise_email(a) == normalise_email(b)
    assert email_hash(a) == email_hash(b)


def test_dots_matter_outside_gmail():
    assert normalise_email("a.na@example.org") != normalise_email("ana@example.org")
