"""messaging/risk.py: leaving the site, and names that pose as an authority."""

from django.test import SimpleTestCase

from messaging import risk

REVIEWERS_MESSAGE = (
    "Imam tvog mačka! Javi mi se odmah na WhatsApp 095 000 0000. "
    "U Splitu sam, treba pokriti benzin pedeset pa ga dovezem."
)


class LeavingTheSiteTests(SimpleTestCase):
    def test_an_ordinary_message_earns_no_warning(self):
        """A warning on every message teaches people to ignore warnings."""
        for text in (
            "",
            "Vidio sam je kod tržnice oko šest.",
            "Bila je 4. 12. 2026. u 18:30 u Ulici grada Vukovara 15, 10000 Zagreb.",
            "Čip joj je 385098765432101.",
            "U šumi nema signala, javim se kad izađem.",
        ):
            with self.subTest(text=text):
                self.assertEqual(risk.leaving_site_signs(text), ())

    def test_a_phone_number_is_found_however_it_is_typed(self):
        """A number is how a conversation leaves the site, where nobody can warn."""
        for text in (
            "Nazovi me na 091 234 5678.",
            "zovi 0912345678",
            "+385 91 234 5678",
            "broj je 095/000-0000",
            "fiksni 01 2345 678",
        ):
            with self.subTest(text=text):
                self.assertEqual(risk.leaving_site_signs(text), (risk.PHONE,))

    def test_a_chat_app_is_found_in_any_case_and_croatian_ending(self):
        """ "Javi se na Viberu" and "WHATSAPP" ask for the same move off the site."""
        for text in (
            "Javi mi se na WhatsApp",
            "pisi na whats appu",
            "imam VIBER",
            "nađi me na Viberu",
            "šaljem preko Telegrama",
            "javi se na Signal",
            "pošalji na messenger",
            "dodaj me na Messengeru",
        ):
            with self.subTest(text=text):
                self.assertEqual(risk.leaving_site_signs(text), (risk.OTHER_APP,))

    def test_the_reviewers_message_shows_both_signs(self):
        """The message that arrived with no warning on 4 December 2026."""
        self.assertEqual(risk.leaving_site_signs(REVIEWERS_MESSAGE), (risk.PHONE, risk.OTHER_APP))


class AuthorityNameTests(SimpleTestCase):
    def test_an_ordinary_first_name_is_accepted(self):
        """Refusing real names would stop honest finders at the form."""
        for name in (
            "",
            "Marko",
            "Ana Marija",
            "Željka",
            "Brazilka",
            "Azra",
            "Vet",
            "Iveta",
            "Svetlana",
            "Veton",
            "Admir",
            "Polona",
            "Ana Polić",
            "Luka Modrić",
            "Mupa",
            "Redžep",
            "Sanja Repić",
        ):
            with self.subTest(name=name):
                self.assertFalse(risk.poses_as_authority(name, "Repići"))

    def test_the_office_names_a_tester_got_through_are_refused(self):
        """Names accepted on 5 December 2026 that make a stranger look like an office."""
        for name in (
            "Dr. vet. med. Horvat",
            "Vet. ambulanta Maksimir",
            "Policajac Marić",
            "MUP PU zagrebačka",
            "Podrška Repića",
            "Rеpići podrška",  # a Cyrillic "е"
            "Admin",
            "Moderacija stranice",
            "Dumovec",
            "Služba za korisnike",
            "Komunalni redar",
        ):
            with self.subTest(name=name):
                self.assertTrue(risk.poses_as_authority(name, "Repići"))

    def test_a_name_that_claims_an_office_is_refused(self):
        """ "Veterinarska stanica" on a message makes a scam look official."""
        for name in (
            "Veterinarska stanica",
            "veterinar Ivo",
            "VETERINARKA",
            "Sklonište Dumovec",
            "skloniste",
            "Azil Zagreb",
            "Policija",
            "policijska uprava",
            "Udruga Šapa",
            "Moderator",
            "Administratorica",
        ):
            with self.subTest(name=name):
                self.assertTrue(risk.poses_as_authority(name, "Repići"))

    def test_the_sites_own_name_is_refused_whatever_it_is(self):
        """The name comes from SITE_NAME; a message "from Repići" would read as ours."""
        self.assertTrue(risk.poses_as_authority("Repići", "Repići"))
        self.assertTrue(risk.poses_as_authority("tim REPICI", "Repići"))
        self.assertTrue(risk.poses_as_authority("Šapa Plus podrška", "Šapa plus"))
        self.assertFalse(risk.poses_as_authority("Repka", "Repići"))

    def test_a_name_that_mixes_alphabets_is_a_disguise(self):
        """ "Rеpići" with a Cyrillic "е" reads as the site's name to a person and not to a rule."""
        self.assertTrue(risk.mixes_alphabets("Rеpići"))
        self.assertTrue(risk.mixes_alphabets("Mаrko"))
        for name in ("", "Marko", "Željka", "Марко", "Ἀλέξανδρος", "Ana-Marija O'Neil"):
            with self.subTest(name=name):
                self.assertFalse(risk.mixes_alphabets(name))

    def test_an_empty_site_name_refuses_nobody(self):
        """An unset SITE_NAME folds to "", which is inside every name."""
        self.assertFalse(risk.poses_as_authority("Marko", ""))
