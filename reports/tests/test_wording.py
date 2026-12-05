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
        """The poster speaks to strangers ("vi"): "ovu mačku", "ovog mačka", "ovog psa"."""
        cases = {
            CAT_F: "Jeste li vidjeli ovu mačku? Javite se.",
            CAT_M: "Jeste li vidjeli ovog mačka? Javite se.",
            DOG_F: "Jeste li vidjeli ovog psa? Javite se.",
            OTHER_M: "Jeste li vidjeli ovu životinju? Javite se.",
        }
        for arguments, text in cases.items():
            with self.subTest(arguments=arguments):
                self.assertEqual(wording.poster_question(*arguments), text)

    def test_the_poster_tip_agrees_with_the_animal(self):
        """ "Ne lovite je" for a cat, "ne lovite ga" for a tomcat or a dog."""
        self.assertIn("ne lovite je.", wording.poster_tip(*CAT_F))
        self.assertIn("ne lovite ga.", wording.poster_tip(*CAT_M))
        self.assertIn("ne lovite ga.", wording.poster_tip(*DOG_F))

    def test_the_report_page_question_speaks_to_one_visitor(self):
        """The report page uses the site's "ti", in the past: has the visitor seen it."""
        cases = {
            CAT_F: "Jesi li vidio/la ovu mačku?",
            CAT_M: "Jesi li vidio/la ovog mačka?",
            DOG_F: "Jesi li vidio/la ovog psa?",
            OTHER_M: "Jesi li vidio/la ovu životinju?",
        }
        for arguments, text in cases.items():
            with self.subTest(arguments=arguments):
                self.assertEqual(wording.seen_question(*arguments), text)

    def test_share_image_asks_the_finder_for_lost_and_the_owner_otherwise(self):
        """A lost report looks for someone who saw the animal, the others for its owner."""
        cases = {
            ("lost", *CAT_F): "Jeste li je vidjeli? Javite se:",
            ("lost", *DOG_F): "Jeste li ga vidjeli? Javite se:",
            ("found", *CAT_F): "Je li vaša? Javite se:",
            ("found", *CAT_M): "Je li vaš? Javite se:",
            ("spotted", *DOG_F): "Je li vaš? Javite se:",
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

    def test_title_is_the_name_or_what_happened(self):
        """A found animal has no name, so the title says what it is; never the place."""
        self.assertEqual(wording.title("Mrvica", "found", *CAT_F), "Mrvica")
        self.assertEqual(wording.title("", "found", *CAT_F), "Pronađena mačka")
        self.assertEqual(wording.title("", "spotted", *DOG_F), "Viđen pas")

    def test_colours_follow_boja_after_a_masculine_noun(self):
        """Colour words are feminine ("siva"); "Rex, smeđa" would be wrong, "boja: smeđa" is not."""
        self.assertEqual(
            wording.looks("Mrvica", ["Siva", "Bijela"], *CAT_F), "Mrvica, siva, bijela"
        )
        self.assertEqual(wording.looks("Rex", ["Smeđa"], *DOG_F), "Rex, boja: smeđa")
        self.assertEqual(wording.looks("", ["Crna"], *CAT_M), "Boja: crna")

    def test_english_takes_no_gender_from_croatian_grammar(self):
        """ "Seen him?" under a female dog's photo: Croatian's "pas" must not leak into English."""
        asks = (
            wording.call_to_action,
            wording.group_ask,
            wording.short_ask,
            wording.group_text_ask,
            wording.caption_ask,
        )
        pronouns = {"he", "him", "his", "she", "her", "hers"}
        with translation.override("en"):
            for animal in (CAT_F, CAT_M, DOG_F, ("dog", "male"), OTHER_M):
                texts = [wording.poster_tip(*animal)]
                kinds = ("lost", "found", "spotted")
                texts += [ask(kind, *animal) for ask in asks for kind in kinds]
                for text in texts:
                    with self.subTest(animal=animal, text=text):
                        words = {w.strip(".,:?!").lower() for w in text.split()}
                        self.assertEqual(words & pronouns, set())
            self.assertEqual(wording.looks("Rex", ["Black", "White"], *DOG_F), "Rex, black, white")

    def test_looks_starts_a_sentence(self):
        """The text is one sentence of a post, so it starts with a capital also without a name."""
        self.assertEqual(wording.looks("", ["Siva"], *CAT_F), "Siva")
        self.assertEqual(wording.looks("rex", [], *DOG_F), "Rex")
        self.assertEqual(wording.looks("", [], *DOG_F), "")


class NoLongerAliveWordingTests(SimpleTestCase):
    def test_the_kind_is_dead_only_for_found_and_spotted(self):
        """A lost report saying "uginula" would tell its own owner something nobody reported."""
        self.assertEqual(wording.kind("found", True), "found_dead")
        self.assertEqual(wording.kind("spotted", True), "spotted_dead")
        self.assertEqual(wording.kind("lost", True), "lost")
        self.assertEqual(wording.kind("found", False), "found")

    def test_croatian_says_it_plainly_and_agrees_with_the_animal(self):
        """An owner must understand at once, and "Pronađen uginula mačka" reads as a mistake."""
        cases = {
            ("found_dead", *CAT_F): "Pronađena uginula mačka",
            ("found_dead", *CAT_M): "Pronađen uginuli mačak",
            ("found_dead", *DOG_F): "Pronađen uginuli pas",
            ("found_dead", *OTHER_M): "Pronađena uginula životinja",
            ("spotted_dead", *CAT_F): "Viđena uginula mačka",
            ("spotted_dead", *DOG_F): "Viđen uginuli pas",
        }
        with translation.override("hr"):
            for (kind, species, sex), expected in cases.items():
                with self.subTest(kind=kind, species=species, sex=sex):
                    self.assertEqual(wording.headline(kind, species, sex), expected)
            self.assertEqual(wording.chip("found_dead", *CAT_F), "Uginula")
            self.assertEqual(wording.chip("spotted_dead", *DOG_F), "Uginuo")
            self.assertEqual(wording.event_label("found_dead", *CAT_F), "Pronađena")
            self.assertEqual(wording.about("found_dead", *DOG_F), "pronađenom uginulom psu")

    def test_english_says_found_dead_and_seen_dead(self):
        """The English page must say it as plainly as the Croatian one."""
        with translation.override("en"):
            self.assertEqual(wording.headline("found_dead", *CAT_F), "Cat found dead")
            self.assertEqual(wording.headline("spotted_dead", *DOG_F), "Dog seen dead")
            self.assertEqual(wording.chip("found_dead", *DOG_F), "Found dead")

    def test_a_pet_found_no_longer_alive_is_said_quietly_and_in_agreement(self):
        """The owner's own ending: "Mrkva je pronađen" or a cheerful word would hurt."""
        with translation.override("hr"):
            self.assertEqual(
                wording.died_title("Mrkva", *CAT_F), "Mrkva je pronađena, ali više nije živa"
            )
            self.assertEqual(wording.died_title("", *DOG_F), "Pas je pronađen, ali više nije živ")
            self.assertEqual(wording.died_chip(*CAT_M), "Pronađen, nije živ")
        with translation.override("en"):
            self.assertEqual(
                wording.died_title("", *CAT_F), "The cat was found, but is no longer alive"
            )
