"""reports/wording.py: Croatian words that must agree with the animal's grammatical gender."""

from django.test import SimpleTestCase
from django.utils import translation

from reports import wording

# (species, sex) for each noun: "mačka", "mačak", "pas", "životinja".
CAT_F = ("cat", "female")
CAT_UNKNOWN = ("cat", "unknown")
CAT_M = ("cat", "male")
DOG_F = ("dog", "female")
OTHER_M = ("other", "male")


class WordingTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(translation.override("hr"))

    def test_the_noun_decides_the_gender_not_the_sex(self):
        """Grammar follows the noun: a female dog is still "pas", a male rabbit "životinja"."""
        cases = {
            CAT_F: wording.CAT_F,
            CAT_UNKNOWN: wording.CAT_F,
            ("cat", ""): wording.CAT_F,
            CAT_M: wording.CAT_M,
            DOG_F: wording.DOG,
            ("dog", "male"): wording.DOG,
            OTHER_M: wording.OTHER,
        }
        for (species, sex), noun in cases.items():
            with self.subTest(species=species, sex=sex):
                self.assertEqual(wording.noun(species, sex), noun)

    def test_headline_agrees_with_the_animal(self):
        """ "Nestao mačka" on a poster reads as a mistake and costs the report its credibility."""
        cases = {
            ("lost", *CAT_F): "Nestala mačka",
            ("lost", *CAT_UNKNOWN): "Nestala mačka",
            ("lost", *CAT_M): "Nestao mačak",
            ("lost", *DOG_F): "Nestao pas",
            ("lost", *OTHER_M): "Nestala životinja",
            ("found", *CAT_F): "Pronađena mačka",
            ("found", *CAT_M): "Pronađen mačak",
            ("found", *DOG_F): "Pronađen pas",
            ("found", *OTHER_M): "Pronađena životinja",
            ("spotted", *CAT_F): "Viđena mačka",
            ("spotted", *CAT_M): "Viđen mačak",
            ("spotted", *DOG_F): "Viđen pas",
            ("spotted", *OTHER_M): "Viđena životinja",
        }
        for arguments, text in cases.items():
            with self.subTest(arguments=arguments):
                self.assertEqual(wording.headline(*arguments), text)

    def test_chip_on_a_card_agrees_with_the_animal(self):
        """The chip stands on the photo next to the headline; the two must not disagree."""
        cases = {
            ("lost", *CAT_F): "Nestala",
            ("lost", *CAT_M): "Nestao",
            ("found", *DOG_F): "Pronađen",
            ("found", *OTHER_M): "Pronađena",
            ("spotted", *CAT_UNKNOWN): "Viđena",
            ("spotted", *DOG_F): "Viđen",
        }
        for arguments, text in cases.items():
            with self.subTest(arguments=arguments):
                self.assertEqual(wording.chip(*arguments), text)

    def test_date_label_agrees_with_the_animal(self):
        """The label before the date is a participle too: "Zadnji put viđena" or "viđen"."""
        cases = {
            ("lost", *CAT_F): "Zadnji put viđena",
            ("lost", *CAT_M): "Zadnji put viđen",
            ("found", *CAT_F): "Pronađena",
            ("found", *DOG_F): "Pronađen",
            ("spotted", *OTHER_M): "Viđena",
            ("spotted", *CAT_M): "Viđen",
        }
        for arguments, text in cases.items():
            with self.subTest(arguments=arguments):
                self.assertEqual(wording.event_label(*arguments), text)

    def test_an_unknown_report_type_reads_as_a_sighting(self):
        """A type added later must not break every page; "seen" claims the least."""
        self.assertEqual(wording.headline("adoption", *CAT_M), "Viđen mačak")
        self.assertEqual(wording.chip("adoption", *CAT_F), "Viđena")
        self.assertEqual(wording.event_label("adoption", *DOG_F), "Viđen")

    def test_the_poster_question_names_the_animal_in_the_right_case(self):
        """The poster's largest line: "ovu mačku", "ovog mačka", "ovog psa", "ovu životinju"."""
        cases = {
            CAT_F: "Vidiš li ovu mačku? Javi se.",
            CAT_M: "Vidiš li ovog mačka? Javi se.",
            DOG_F: "Vidiš li ovog psa? Javi se.",
            OTHER_M: "Vidiš li ovu životinju? Javi se.",
        }
        for arguments, text in cases.items():
            with self.subTest(arguments=arguments):
                self.assertEqual(wording.seen_question(*arguments), text)

    def test_share_image_asks_the_finder_for_lost_and_the_owner_otherwise(self):
        """A lost report looks for someone who saw the animal, the others for its owner."""
        cases = {
            ("lost", *CAT_F): "Vidiš li je? Javi se:",
            ("lost", *DOG_F): "Vidiš li ga? Javi se:",
            ("found", *CAT_F): "Je li tvoja? Javi se:",
            ("found", *CAT_M): "Je li tvoj? Javi se:",
            ("spotted", *DOG_F): "Je li tvoj? Javi se:",
        }
        for arguments, text in cases.items():
            with self.subTest(arguments=arguments):
                self.assertEqual(wording.call_to_action(*arguments), text)

    def test_group_post_speaks_to_many_people(self):
        """A post in a Facebook group addresses the group: plural "vidite", "javite se"."""
        cases = {
            ("lost", *CAT_F): "Ako je vidite, javite se ovdje:",
            ("lost", *CAT_M): "Ako ga vidite, javite se ovdje:",
            ("found", *OTHER_M): "Ako je vaša, javite se ovdje:",
            ("spotted", *DOG_F): "Ako je vaš, javite se ovdje:",
        }
        for arguments, text in cases.items():
            with self.subTest(arguments=arguments):
                self.assertEqual(wording.group_ask(*arguments), text)

    def test_title_is_the_name_or_what_happened_and_where(self):
        """A found animal has no name, so the title says what and where instead of nothing."""
        self.assertEqual(wording.title("Mrvica", "found", *CAT_F, "Maksimir"), "Mrvica")
        self.assertEqual(
            wording.title("", "found", *CAT_F, "Maksimir"), "Pronađena mačka · Maksimir"
        )
        self.assertEqual(wording.title("", "found", *CAT_F, ""), "Pronađena mačka")

    def test_colours_follow_boja_after_a_masculine_noun(self):
        """Colour words are feminine ("siva"); "Rex, smeđa" would be wrong, "boja: smeđa" is not."""
        self.assertEqual(
            wording.looks("Mrvica", ["Siva", "Bijela"], *CAT_F), "Mrvica, siva, bijela"
        )
        self.assertEqual(wording.looks("Rex", ["Smeđa"], *DOG_F), "Rex, boja: smeđa")
        self.assertEqual(wording.looks("", ["Crna"], *CAT_M), "Boja: crna")

    def test_looks_starts_a_sentence(self):
        """The text is one sentence of a post, so it starts with a capital also without a name."""
        self.assertEqual(wording.looks("", ["Siva"], *CAT_F), "Siva")
        self.assertEqual(wording.looks("rex", [], *DOG_F), "Rex")
        self.assertEqual(wording.looks("", [], *DOG_F), "")
