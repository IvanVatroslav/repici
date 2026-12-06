"""Croatia's twenty counties and the City of Zagreb, as a place's county.

Pure: no models, so the register converter (places/registers.py) and its
unit tests can use it without a database. ``CuratedPlace.county`` takes its
choices from here.
"""

import unicodedata

from django.utils.translation import gettext_lazy as _

# (code, name). The codes are the Croatian names without diacritics; the
# names are the official English ones, translated into Croatian in locale/hr.
COUNTIES = (
    ("zagrebacka", _("Zagreb County")),
    ("krapinsko-zagorska", _("Krapina-Zagorje County")),
    ("sisacko-moslavacka", _("Sisak-Moslavina County")),
    ("karlovacka", _("Karlovac County")),
    ("varazdinska", _("Varaždin County")),
    ("koprivnicko-krizevacka", _("Koprivnica-Križevci County")),
    ("bjelovarsko-bilogorska", _("Bjelovar-Bilogora County")),
    ("primorsko-goranska", _("Primorje-Gorski Kotar County")),
    ("licko-senjska", _("Lika-Senj County")),
    ("viroviticko-podravska", _("Virovitica-Podravina County")),
    ("pozesko-slavonska", _("Požega-Slavonia County")),
    ("brodsko-posavska", _("Brod-Posavina County")),
    ("zadarska", _("Zadar County")),
    ("osjecko-baranjska", _("Osijek-Baranja County")),
    ("sibensko-kninska", _("Šibenik-Knin County")),
    ("vukovarsko-srijemska", _("Vukovar-Srijem County")),
    ("splitsko-dalmatinska", _("Split-Dalmatia County")),
    ("istarska", _("Istria County")),
    ("dubrovacko-neretvanska", _("Dubrovnik-Neretva County")),
    ("medimurska", _("Međimurje County")),
    ("grad-zagreb", _("City of Zagreb")),
)
CODES = frozenset(code for code, _name in COUNTIES)
# Offered first wherever a visitor chooses a county (the owner: Zagreb first).
CITY_OF_ZAGREB = "grad-zagreb"
MAX_CODE_LENGTH = max(len(code) for code in CODES)


def fold(text: str) -> str:
    """Lower case without diacritics: "Osječko-Baranjska" -> "osjecko-baranjska".
    (firstaid.search.fold also merges "dj", which is right for searching only.)"""
    # NFKD splits "č" into "c" and its mark; "đ" has no such split.
    folded = text.casefold().replace("đ", "d")
    decomposed = unicodedata.normalize("NFKD", folded)
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def code_for(written: str) -> str:
    """The code of a county as a register writes it ("Osječko-Baranjska",
    "Grad Zagreb", "Zagrebačka županija"). Raises ValueError for any other
    text: a county is never guessed."""
    words = fold(written).replace("-", " ").split()
    if words and words[-1] == "zupanija":
        words = words[:-1]
    code = "-".join(words)
    if code not in CODES:
        raise ValueError(f"not a Croatian county: {written!r}")
    return code
