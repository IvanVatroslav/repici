"""firstaid/search.py: what a typed phrase finds among the drafts, best first.

The table runs over the real drafts (firstaid/data/drafts.json) as the list
page would see them if every draft were published. Each row names the entry
the phrase must find first, or among the first three.
"""

import json

from django.test import SimpleTestCase

from firstaid.management.commands.load_first_aid import DRAFTS, entry_from
from firstaid.public import to_document
from firstaid.search import fold, rank, read_query, word_match


def documents(language: str):
    records = json.loads(DRAFTS.read_text(encoding="utf-8"))
    return [to_document(entry_from(record), language) for record in records]


HR = documents("hr")
EN = documents("en")

# (phrase, the entry it must find, "first" or "top3")
CROATIAN = [
    ("čokolada", "cokolada", "first"),
    ("cokolada", "cokolada", "first"),
    ("čokoladu", "cokolada", "first"),
    ("pas pojeo čokoladu", "cokolada", "first"),
    ("cokloada", "cokolada", "first"),
    ("kava", "cokolada", "first"),
    ("ksilitol", "ksilitol", "first"),
    ("brezov šećer", "ksilitol", "first"),
    ("grožđe", "grozde-i-grozdice", "first"),
    ("grozde", "grozde-i-grozdice", "first"),
    ("grozdje", "grozde-i-grozdice", "first"),
    ("pojeo grožđice", "grozde-i-grozdice", "first"),
    ("češnjak", "luk-i-cesnjak", "first"),
    ("macka pojela luk", "luk-i-cesnjak", "first"),
    ("paracetamol", "paracetamol", "first"),
    ("dala sam mački paracetamol", "paracetamol", "first"),
    ("ibuprofen", "lijekovi-protiv-bolova", "first"),
    ("minoksidil", "minoksidil", "first"),
    ("minoxidil", "minoksidil", "first"),
    ("ljiljan", "ljiljani", "first"),
    ("ljiljane", "ljiljani", "first"),
    ("mačka lizala ljiljan", "ljiljani", "first"),
    ("antifriz", "antifriz", "first"),
    ("otrov za štakore", "otrov-za-glodavce", "first"),
    ("kapi protiv buha za psa na mački", "sredstva-protiv-buha-za-pse", "first"),
    ("e cigareta", "nikotin", "first"),
    ("marihuana", "kanabis", "first"),
    ("kapsula za pranje", "deterdzenti", "first"),
    ("progutao bateriju", "baterije", "first"),
    ("krema za psorijazu", "kreme-i-flasteri", "first"),
    ("udario ga auto", "udario-ga-auto", "first"),
    ("pala s balkona", "pad-s-visine", "first"),
    ("krvari", "krvarenje", "first"),
    ("pas u vrućem autu", "toplinski-udar", "first"),
    ("guši se", "gusenje", "top3"),
    ("napadaj", "napadaj", "first"),
    ("mačka drhti", "napadaj", "top3"),
    ("opekla se", "opekline", "first"),
    ("ugrizla ga zmija", "ugriz-zmije", "first"),
    ("poskok", "ugriz-zmije", "first"),
    ("krpelj", "krpelj", "first"),
    ("izvaditi krpelja", "krpelj", "first"),
    ("ubola ga osa", "ubod-i-oteklina", "first"),
    ("macka dise na usta", "otezano-disanje", "first"),
    ("mačak ne može piškiti", "ne-moze-mokriti", "first"),
    ("napuhnut trbuh", "napuhnut-trbuh", "first"),
    ("ne diše", "ne-dise", "first"),
    ("našla sam ozlijeđenu mačku", "pronasao-sam-ozlijedenu-zivotinju", "first"),
    ("vatromet", "vatromet", "first"),
    ("petarde", "vatromet", "first"),
    ("slomio nogu", "prijelom", "first"),
]

ENGLISH = [
    ("chocolate", "cokolada", "first"),
    ("dog ate chocolate", "cokolada", "first"),
    ("chocolat", "cokolada", "first"),
    ("my dog ate grapes", "grozde-i-grozdice", "first"),
    ("raisin", "grozde-i-grozdice", "first"),
    ("xylitol", "ksilitol", "first"),
    ("lily", "ljiljani", "first"),
    ("lillies", "ljiljani", "first"),
    ("my cat is having tremors", "napadaj", "top3"),
    ("seizure", "napadaj", "first"),
    ("antifreeze", "antifriz", "first"),
    ("rat poison", "otrov-za-glodavce", "first"),
    ("hit by a car", "udario-ga-auto", "first"),
    ("heatstroke", "toplinski-udar", "first"),
    ("snake bite", "ugriz-zmije", "first"),
    ("tick", "krpelj", "first"),
    ("bee sting", "ubod-i-oteklina", "first"),
    ("cat cannot pee", "ne-moze-mokriti", "first"),
    ("bloat", "napuhnut-trbuh", "first"),
    ("I found an injured cat", "pronasao-sam-ozlijedenu-zivotinju", "first"),
    ("fireworks", "vatromet", "first"),
    ("ibuprofen", "lijekovi-protiv-bolova", "first"),
    ("minoxidil", "minoksidil", "first"),
    ("burnt", "opekline", "first"),
]

NOTHING = [
    ("nogomet", HR),
    ("rođendanska zabava", HR),
    ("qwertz", HR),
    ("football", EN),
    ("birthday party", EN),
    ("", HR),
    ("pas", HR),
    ("my cat", EN),
]


class SearchTableTests(SimpleTestCase):
    def _check(self, rows, docs):
        failures = []
        for phrase, slug, place in rows:
            found = rank(phrase, docs)
            wanted = found[:1] if place == "first" else found[:3]
            if slug not in wanted:
                failures.append(f"{phrase!r}: wanted {slug} {place}, got {found[:3]}")
        self.assertEqual(failures, [])

    def test_croatian_phrases_find_their_entry(self):
        """A Croatian phrase without accents, with a typo, an ending or as a sentence finds it."""
        self._check(CROATIAN, HR)

    def test_english_phrases_find_their_entry(self):
        """An English phrase finds the right entry on the English page."""
        self._check(ENGLISH, EN)

    def test_unrelated_phrases_find_nothing(self):
        """A phrase about nothing on the list, or only filler and an animal, finds no entry."""
        self.assertEqual(
            {phrase: rank(phrase, docs) for phrase, docs in NOTHING},
            {phrase: [] for phrase, _docs in NOTHING},
        )


class SearchRuleTests(SimpleTestCase):
    def test_fold_drops_case_and_croatian_letters(self):
        """ "Đ", "dj" and the háček letters fold, so a phrase typed without them matches."""
        self.assertEqual(fold("ČOKOLADU Grožđe grozdje ŠĆŽ"), "cokoladu grozde grozde scz")

    def test_case_ending_matches_but_a_different_short_word_does_not(self):
        """Endings count for long words; short words must be exact, so "sol" is not "sok"."""
        self.assertGreater(word_match("ljiljane", "ljiljan"), 0)
        self.assertEqual(word_match("sol", "sok"), 0)

    def test_named_animal_is_not_searched_for(self):
        """ "Mačka" names the animal: it is kept aside, not matched against text."""
        query = read_query("Mačka je pojela ljiljan")
        self.assertEqual((query.words, query.animal), (("ljiljan",), "cat"))

    def test_side_word_matches_stay_out_of_the_results(self):
        """Entries that share only "auto" with the phrase do not bury the answer."""
        found = rank("udario ga auto", HR)
        self.assertEqual(
            (found[0], [s for s in found if s in ("antifriz", "krpelj")]), ("udario-ga-auto", [])
        )
