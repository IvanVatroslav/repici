"""reports/sharing.py: the texts each channel shares, the link preview and download names."""

from dataclasses import replace
from datetime import UTC, datetime
from urllib.parse import unquote

from django.test import SimpleTestCase, override_settings
from django.utils import translation

from reports import sharing
from reports.tests.test_public import ACTIVE_LOST_CAT

SHORT = "https://repici.example/ABC234"
T1 = (
    "NESTALA MAČKA, Trešnjevka, Zagreb. Mrvica, siva. Zadnji put viđena 4. 12. oko 9:30. "
    f"Ako je vidite, javite se ovdje: {SHORT}"
)
LONG_NAME = "Čupko Ćiro Đurđević od Šalate, Ksaverske ceste i Mlinova sa žutom"  # 65 characters
LONG_AREA = "Kod Cvjetnog placa, iza tržnice, pored stare pekare, Trešnjevka - sjever"

HUGE_NAME = LONG_NAME * 3
MANY_COLOURS = ["Siva"] * 12
# The caption's lines: the warning that the link cannot be tapped, then the address.
TAP_WARNING_LINE = 2
ADDRESS_LINE = 3
EXPIRED_AT = datetime(2027, 2, 3, 9, 0, tzinfo=UTC)
CUT_LENGTH = 10


@override_settings(SITE_URL="https://repici.example", TIME_ZONE="Europe/Zagreb")
class ShareTextTests(SimpleTestCase):
    def test_the_message_says_what_where_who_when_and_ends_with_the_short_link(self):
        """The time is stored in UTC; a post saying 8:30 for 9:30 sends searchers out late."""
        self.assertEqual(sharing.message_text(ACTIVE_LOST_CAT), T1)

    def test_unknown_parts_leave_no_gaps(self):
        """A sighting often has no name, colour or area; the sentence must still read whole."""
        bare = replace(
            ACTIVE_LOST_CAT, report_type="spotted", name="", colour_labels=[], area_name=""
        )
        self.assertTrue(
            sharing.message_text(bare).startswith("VIĐENA MAČKA, Zagreb. Viđena 4. 12. oko 9:30. ")
        )

    def test_the_viber_text_is_the_short_form(self):
        """Viber cuts a forwarded text at 200 characters, so it gets its own short form."""
        self.assertEqual(
            sharing.viber_text(ACTIVE_LOST_CAT),
            f"Nestala mačka Mrvica, Trešnjevka, Zagreb, 4. 12. Ako je vidite, javite se: {SHORT}",
        )

    def test_the_viber_text_never_passes_200_and_keeps_the_whole_link(self):
        """A long name or area must be shortened, never the link at the end."""
        long = replace(ACTIVE_LOST_CAT, name=LONG_NAME, area_name=LONG_AREA)
        text = sharing.viber_text(long)
        self.assertLessEqual(len(text), sharing.VIBER_LIMIT)
        self.assertTrue(text.endswith(f"javite se: {SHORT}"), text)
        self.assertIn("…", text)
        huge_name = replace(ACTIVE_LOST_CAT, name=HUGE_NAME, area_name=LONG_AREA)
        text = sharing.viber_text(huge_name)
        self.assertLessEqual(len(text), sharing.VIBER_LIMIT)
        self.assertTrue(text.endswith(f"javite se: {SHORT}"), text)

    def test_the_group_text_is_lines_with_the_ask_and_the_link(self):
        """A Facebook group post must work alone: what, the ask not to chase, where to write."""
        self.assertEqual(
            sharing.group_text(ACTIVE_LOST_CAT),
            "NESTALA MAČKA, Trešnjevka (Zagreb)\n"
            "Mrvica, siva. Zadnji put viđena 4. 12. oko 9:30.\n"
            "Ako je vidite, ne lovite je: zapamtite mjesto i javite se ovdje, "
            "besplatno i bez registracije:\n"
            f"{SHORT}\n"
            "Hvala svima koji podijele!",
        )

    def test_the_instagram_caption_has_the_address_to_type_and_hashtags(self):
        """A link in an Instagram caption cannot be tapped: people must be able to type it."""
        caption = sharing.caption_text(ACTIVE_LOST_CAT)
        lines = caption.split("\n")
        self.assertEqual(lines[ADDRESS_LINE], "repici.example/ABC234")
        self.assertNotIn("https://", caption)
        self.assertIn("ne može dodirnuti", lines[TAP_WARNING_LINE])
        self.assertEqual(lines[-1], "#nestalamacka #zagreb #tresnjevka")

    def test_a_male_dog_gets_masculine_words(self):
        """ "Ako je vidite" about a male dog reads as a mistake and is shared less."""
        dog = replace(ACTIVE_LOST_CAT, species="dog", sex="male", name="Rex", colour_labels=[])
        self.assertIn("Ako ga vidite, ne lovite ga:", sharing.group_text(dog))
        self.assertIn("Ako ga vidite, javite se:", sharing.viber_text(dog))

    def test_the_email_subject(self):
        """The subject is what an inbox shows: what, who and where."""
        self.assertEqual(
            sharing.email_subject(ACTIVE_LOST_CAT), "Nestala mačka Mrvica, Trešnjevka (Zagreb)"
        )

    def test_whatsapp_and_viber_carry_their_texts_encoded(self):
        """Unencoded, "&" or "#" in a name would cut the message short in the address."""
        with_ampersand = replace(ACTIVE_LOST_CAT, name="Tom & Jerry #1")
        context = sharing.share_context(with_ampersand)
        for key, prefix, text in (
            ("whatsapp_url", "https://wa.me/?text=", context["message_text"]),
            ("viber_url", "viber://forward?text=", context["viber_text"]),
        ):
            encoded = context[key].removeprefix(prefix)
            self.assertTrue(context[key].startswith(prefix))
            self.assertNotIn("&", encoded)
            self.assertNotIn("#", encoded)
            self.assertEqual(unquote(encoded), text)

    def test_the_shown_phone_never_goes_into_a_shared_text(self):
        """A post in a group outlives the report; the number must stop showing when it ends."""
        context = sharing.share_context(ACTIVE_LOST_CAT)
        for key, value in context.items():
            if isinstance(value, str):
                self.assertNotIn("778", unquote(value), key)
                self.assertNotIn("385", unquote(value), key)

    def test_the_poster_is_offered_only_when_there_is_one(self):
        """The share box links to the poster; a resolved report has none to print."""
        self.assertEqual(
            sharing.share_context(ACTIVE_LOST_CAT)["poster_url"], "/oglas/abc234defg/plakat/"
        )
        resolved = sharing.share_context(
            replace(ACTIVE_LOST_CAT, status="resolved", outcome="home")
        )
        self.assertEqual((resolved["can_poster"], resolved["poster_url"]), (False, ""))


@override_settings(SITE_URL="https://repici.example", TIME_ZONE="Europe/Zagreb")
class EnglishShareTextTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(translation.override("en"))
        self.cat = replace(ACTIVE_LOST_CAT, colour_labels=["Grey"])

    def test_the_english_message_links_to_the_english_page(self):
        """An English reader who taps the link must land on the English page."""
        self.assertEqual(
            sharing.message_text(self.cat),
            "LOST CAT, Trešnjevka, Zagreb. Mrvica, grey. Last seen 4 Dec around 9:30. "
            "If you see this pet, get in touch here: https://repici.example/en/ABC234",
        )

    def test_the_english_caption_keeps_the_one_address_to_type(self):
        """Printed and typed addresses never carry a prefix (D4): one address to remember."""
        lines = sharing.caption_text(self.cat).split("\n")
        self.assertEqual(lines[ADDRESS_LINE], "repici.example/ABC234")
        self.assertEqual(sharing.share_context(self.cat)["typed_address"], "repici.example/ABC234")

    def test_a_dog_has_no_croatian_gender_in_english(self):
        """ "Rex, colour: black" and "If you see him" about a female dog read as broken English."""
        dog = replace(self.cat, species="dog", sex="female", name="Rex", colour_labels=["Black"])
        self.assertIn("Rex, black. Last seen", sharing.message_text(dog))
        self.assertIn("do not chase it:", sharing.group_text(dog))


@override_settings(SITE_URL="https://repici.example", TIME_ZONE="Europe/Zagreb")
class PreviewTests(SimpleTestCase):
    def test_an_active_report_previews_what_where_and_when(self):
        """Apps cut a long title; what and where must come first."""
        self.assertEqual(
            sharing.preview_title(ACTIVE_LOST_CAT), "Nestala mačka Mrvica · Trešnjevka, Zagreb"
        )
        self.assertEqual(
            sharing.preview_description(ACTIVE_LOST_CAT),
            "Siva. Zadnji put viđena 4. 12. oko 9:30. Ako je vidite, javite se.",
        )

    def test_titles_stay_under_60_and_descriptions_under_110(self):
        """Previews cut longer text wherever they like, also in the middle of the name."""
        long = replace(
            ACTIVE_LOST_CAT, name=LONG_NAME, area_name=LONG_AREA, colour_labels=MANY_COLOURS
        )
        for report in (
            long,
            replace(long, status="resolved", outcome="home"),
            replace(long, status="expired"),
        ):
            self.assertLessEqual(
                len(sharing.preview_title(report)), sharing.TITLE_LIMIT, report.status
            )
            self.assertLessEqual(
                len(sharing.preview_description(report)), sharing.DESCRIPTION_LIMIT, report.status
            )
        self.assertTrue(
            sharing.preview_title(long).startswith("Nestala mačka Čupko Ćiro Đurđević od")
        )
        self.assertNotIn(",…", sharing.preview_title(long))

    def test_a_resolved_lost_report_previews_as_home(self):
        """An old share that still says "NESTALA" sends people out looking for nothing."""
        home = replace(ACTIVE_LOST_CAT, status="resolved", outcome="home")
        self.assertEqual(sharing.preview_title(home), "Mrvica je kod kuće")
        self.assertEqual(
            sharing.preview_description(home),
            "Mrvica je kod kuće (Trešnjevka, Zagreb). Hvala svima koji su dijelili i tražili!",
        )
        closed = replace(ACTIVE_LOST_CAT, status="resolved", outcome="closed", report_type="found")
        self.assertEqual(sharing.preview_title(closed), "Oglas je zatvoren: pronađena mačka Mrvica")

    def test_a_lost_report_closed_without_coming_home_never_says_home(self):
        """ "Kod kuće" over a sad ending hurts the owner and misleads the neighbours."""
        closed = replace(ACTIVE_LOST_CAT, status="resolved", outcome="closed")
        self.assertEqual(sharing.preview_title(closed), "Oglas je zatvoren: nestala mačka Mrvica")
        self.assertEqual(
            sharing.preview_description(closed),
            "Oglas o nestaloj mački (Trešnjevka, Zagreb) je zatvoren. "
            "Hvala svima koji su dijelili.",
        )
        self.assertNotIn("kuć", sharing.update_text(closed))

    def test_the_update_text_tells_the_places_shared_in_to_stop_sharing(self):
        """A group that never hears the end keeps a lost-cat post going for weeks."""
        home = replace(ACTIVE_LOST_CAT, status="resolved", outcome="home")
        self.assertEqual(
            sharing.update_text(home),
            "NOVOST: Mrvica je kod kuće! (nestala mačka, Trešnjevka, Zagreb) Hvala svima koji "
            f"su dijelili i tražili, oglas više ne treba dijeliti. {SHORT}",
        )
        closed = replace(ACTIVE_LOST_CAT, status="resolved", outcome="closed")
        self.assertEqual(
            sharing.update_text(closed),
            "NOVOST: oglas je zatvoren (nestala mačka Mrvica, Trešnjevka, Zagreb). Hvala svima "
            f"koji su dijelili, oglas više ne treba dijeliti. {SHORT}",
        )
        with self.assertRaises(ValueError):
            sharing.update_text(ACTIVE_LOST_CAT)

    def test_an_expired_report_says_so_with_the_date(self):
        """An expired report may be stale; the preview must not look like a fresh alarm."""
        expired = replace(ACTIVE_LOST_CAT, status="expired", expires_at=EXPIRED_AT)
        self.assertEqual(
            sharing.preview_title(expired), "Istekao oglas: nestala mačka Mrvica · Trešnjevka"
        )
        self.assertEqual(
            sharing.preview_description(expired),
            "Oglas je istekao 3. 2. 2027. i možda više nije aktualan.",
        )

    def test_download_names_are_made_of_public_details_without_diacritics(self):
        """Every download called slika.jpg is lost in a phone's gallery."""
        self.assertEqual(sharing.file_name(ACTIVE_LOST_CAT), "nestala-macka-mrvica-tresnjevka.jpg")
        self.assertEqual(
            sharing.file_name(replace(ACTIVE_LOST_CAT, name="Đuro"), "prica"),
            "nestala-macka-duro-tresnjevka-prica.jpg",
        )

    def test_an_english_page_offers_the_croatian_set_first_built_in_croatian(self):
        """The people who may see the animal read Croatian (D6): their set comes first."""
        built_under = []

        def build_local():
            built_under.append(translation.get_language())
            return {"set": "hr"}

        with translation.override("hr"):
            self.assertEqual(sharing.offered({"set": "page"}, build_local), ({"set": "page"}, None))
        self.assertEqual(built_under, [])
        with translation.override("en"):
            self.assertEqual(
                sharing.offered({"set": "page"}, build_local), ({"set": "hr"}, {"set": "page"})
            )
        self.assertEqual(built_under, ["hr"])

    def test_cut_drops_punctuation_before_the_ellipsis(self):
        """ "Trešnjevka,…" looks broken; the cut ends on a word."""
        self.assertEqual(sharing.cut("Jarun, Trešnjevka - jug", CUT_LENGTH), "Jarun…")
        self.assertEqual(sharing.cut("kratko", CUT_LENGTH), "kratko")


@override_settings(SITE_URL="https://repici.example", TIME_ZONE="Europe/Zagreb")
class NoLongerAliveShareTests(SimpleTestCase):
    def test_a_dead_animal_is_named_plainly_and_never_shouted(self):
        """ "PRONAĐENA UGINULA MAČKA" in capitals in a neighbour's chat reads as a headline."""
        dead = replace(ACTIVE_LOST_CAT, report_type="found", is_dead=True)
        message = sharing.message_text(dead)
        self.assertTrue(message.startswith("Pronađena uginula mačka, Trešnjevka, Zagreb."))
        self.assertNotIn("UGINULA", sharing.group_text(dead))
        self.assertEqual(
            sharing.email_subject(dead), "Pronađena uginula mačka Mrvica, Trešnjevka (Zagreb)"
        )

    def test_the_group_text_of_a_dead_animal_thanks_without_an_exclamation(self):
        """A cheerful "Hvala svima koji podijele!" under a dead animal reads as a celebration."""
        dead = replace(ACTIVE_LOST_CAT, report_type="found", is_dead=True)
        self.assertTrue(sharing.group_text(dead).endswith("\nHvala svima koji podijele."))
        self.assertTrue(
            sharing.group_text(ACTIVE_LOST_CAT).endswith("\nHvala svima koji podijele!")
        )

    def test_a_pet_found_no_longer_alive_ends_quietly(self):
        """An owner's sad news posted as "NOVOST: ...!" would read as a celebration."""
        died = replace(ACTIVE_LOST_CAT, status="resolved", outcome="died")
        self.assertEqual(sharing.preview_title(died), "Mrvica je pronađena, ali više nije živa")
        self.assertEqual(
            sharing.update_text(died),
            "Novost: Mrvica je pronađena, ali više nije živa (nestala mačka, Trešnjevka, "
            "Zagreb). Hvala svima koji su dijelili i tražili, oglas više ne treba dijeliti. "
            f"{SHORT}",
        )
        self.assertNotIn("!", sharing.preview_description(died))
        self.assertNotIn("kuć", sharing.update_text(died))
