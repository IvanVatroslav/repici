"""firstaid/search.py: what a typed phrase finds among the drafts, best first.

The first tables run over the real first-aid drafts (firstaid/data/drafts.json)
as the list page would see them if every draft were published. The tables
of both parts add the guide's test entries (tests/data/guide-sample.json,
test wording only: the real guide file is written elsewhere). Each row names
the entry the phrase must find first, or among the first three.
"""

import json
from pathlib import Path

from django.test import SimpleTestCase

from firstaid.loading import FIRST_AID_FILE as DRAFTS
from firstaid.loading import first_aid_entry_from as entry_from
from firstaid.loading import guide_entry_from
from firstaid.public import to_document
from firstaid.search import AID, GUIDE, fold, rank, read_query, word_match

GUIDE_SAMPLE = Path(__file__).resolve().parent / "data" / "guide-sample.json"
# A phrase may find its entry anywhere among the first three results.
NEAR_THE_TOP = 3


def documents(language: str):
    records = json.loads(DRAFTS.read_text(encoding="utf-8"))
    return [to_document(entry_from(record), language) for record in records]


def guide_documents(language: str):
    records = json.loads(GUIDE_SAMPLE.read_text(encoding="utf-8"))
    return [to_document(guide_entry_from(record), language) for record in records]


def slugs(found):
    return [slug for _section, slug in found]


HR = documents("hr")
EN = documents("en")
BOTH_HR = HR + guide_documents("hr")
BOTH_EN = EN + guide_documents("en")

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
    ("dog is vomiting", "napuhnut-trbuh", "first"),
]

# Both parts: (phrase, (part, entry) it must find first).
BOTH_CROATIAN = [
    ("pas pojeo čokoladu", (AID, "cokolada")),
    ("čokolada", (AID, "cokolada")),
    ("smije li mačka tunu", (GUIDE, "probna-tuna")),
    ("tuna", (GUIDE, "probna-tuna")),
    ("smije li pas čokoladu", (GUIDE, "probna-cokolada")),
    ("mogu li psu dati mrkvu", (GUIDE, "probna-mrkva")),
    ("može li pas jesti čokoladu", (GUIDE, "probna-cokolada")),
]
BOTH_ENGLISH = [
    ("dog ate chocolate", (AID, "cokolada")),
    ("my dog swallowed chocolate", (AID, "cokolada")),
    ("can my cat have tuna", (GUIDE, "probna-tuna")),
    ("is chocolate safe for dogs", (GUIDE, "probna-cokolada")),
    ("can I give my dog carrots", (GUIDE, "probna-mrkva")),
    ("can my dog eat chocolate", (GUIDE, "probna-cokolada")),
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
            found = slugs(rank(phrase, docs))
            wanted = found[:1] if place == "first" else found[:NEAR_THE_TOP]
            if slug not in wanted:
                failures.append(f"{phrase!r}: wanted {slug} {place}, got {found[:NEAR_THE_TOP]}")
        self.assertEqual(failures, [])

    def test_croatian_phrases_find_their_entry(self):
        """A Croatian phrase without accents, with a typo, an ending or as a sentence finds it."""
        self._check(CROATIAN, HR)

    def test_english_phrases_find_their_entry(self):
        """An English phrase finds the right entry on the English page."""
        self._check(ENGLISH, EN)

    def test_both_parts_lead_with_what_the_phrase_asks(self):
        """ "Ate it" leads with first aid, "may it have it" with the guide, in both languages."""
        failures = [
            f"{phrase!r}: wanted {wanted}, got {rank(phrase, docs)[:NEAR_THE_TOP]}"
            for rows, docs in ((BOTH_CROATIAN, BOTH_HR), (BOTH_ENGLISH, BOTH_EN))
            for phrase, wanted in rows
            if rank(phrase, docs)[:1] != [wanted]
        ]
        self.assertEqual(failures, [])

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
        self.assertEqual((query.words, query.animal, query.favours), (("ljiljan",), "cat", AID))

    def test_side_word_matches_stay_out_of_the_results(self):
        """Entries that share only "auto" with the phrase do not bury the answer."""
        found = slugs(rank("udario ga auto", HR))
        self.assertEqual(
            (found[0], [s for s in found if s in ("antifriz", "krpelj")]), ("udario-ga-auto", [])
        )

    def test_words_that_only_look_alike_do_not_match(self):
        """ "Povraća" is not "povrće", "smije" is not "zmije", "breathing" is not "eating"."""
        self.assertEqual(
            [word_match(*pair) for pair in (("povraca", "povrce"), ("smije", "zmije"))]
            + [word_match("breathing", "eating"), word_match("povraca", "povratiti") > 0],
            [0, 0, 0, True],
        )

    def test_question_words_are_not_searched_for(self):
        """ "Smije li" only says the phrase asks the guide; it finds no snake bite."""
        self.assertEqual(rank("smije li pas mrkvu", BOTH_HR), [(GUIDE, "probna-mrkva")])

    def test_allowed_food_never_stands_above_first_aid_for_a_symptom(self):
        """A safe food that matches better still comes after the vomiting dog's first aid."""
        self.assertEqual(
            rank("my dog is vomiting carrots", BOTH_EN),
            [(AID, "napuhnut-trbuh"), (GUIDE, "probna-mrkva")],
        )
