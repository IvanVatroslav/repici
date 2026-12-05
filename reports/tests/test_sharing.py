"""reports/sharing.py: the one text that link previews, WhatsApp and group posts share."""

from dataclasses import replace
from urllib.parse import unquote

from django.test import SimpleTestCase, override_settings

from reports import sharing
from reports.tests.test_public import ACTIVE_LOST_CAT

TEXT = "NESTALA MAČKA, Trešnjevka. Mrvica, siva. Zadnji put viđena 4. 12. oko 9:30."


@override_settings(SITE_URL="https://repici.example", TIME_ZONE="Europe/Zagreb")
class ShareTextTests(SimpleTestCase):
    def test_what_where_who_and_when_in_zagreb_time(self):
        """The time is stored in UTC; a post saying 8:30 for 9:30 sends searchers out late."""
        self.assertEqual(sharing.share_text(ACTIVE_LOST_CAT), TEXT)

    def test_unknown_parts_leave_no_gaps(self):
        """A sighting often has no name, colour or area; the sentence must still read whole."""
        bare = replace(
            ACTIVE_LOST_CAT, report_type="spotted", name="", colour_labels=[], area_name=""
        )
        self.assertEqual(sharing.share_text(bare), "VIĐENA MAČKA. Viđena 4. 12. oko 9:30.")

    def test_the_group_post_ends_with_the_ask_and_the_full_address(self):
        """A post copied into a Facebook group must work alone: what to do and where."""
        context = sharing.share_context(ACTIVE_LOST_CAT)
        self.assertEqual(
            context["group_text"],
            f"{TEXT} Ako je vidite, javite se ovdje: https://repici.example/oglas/abc234defg/",
        )

    def test_whatsapp_carries_the_same_text_encoded(self):
        """Unencoded, "&" or "#" in a name would cut the message short in the wa.me address."""
        with_ampersand = replace(ACTIVE_LOST_CAT, name="Tom & Jerry #1")
        context = sharing.share_context(with_ampersand)
        prefix = "https://wa.me/?text="
        encoded = context["whatsapp_url"].removeprefix(prefix)
        self.assertTrue(context["whatsapp_url"].startswith(prefix))
        self.assertNotIn("&", encoded)
        self.assertNotIn("#", encoded)
        self.assertEqual(unquote(encoded), context["group_text"])

    def test_the_shown_phone_never_goes_into_a_shared_text(self):
        """A post in a group outlives the report; the number must stop showing when it ends."""
        context = sharing.share_context(ACTIVE_LOST_CAT)
        for value in (
            context["share_text"],
            context["group_text"],
            unquote(context["whatsapp_url"]),
        ):
            self.assertNotIn("091", value)
            self.assertNotIn("385", value)

    def test_the_poster_is_offered_only_when_there_is_one(self):
        """The share box links to the poster; a resolved report has none to print."""
        self.assertEqual(
            sharing.share_context(ACTIVE_LOST_CAT)["poster_url"], "/oglas/abc234defg/plakat/"
        )
        resolved = sharing.share_context(replace(ACTIVE_LOST_CAT, status="resolved"))
        self.assertEqual((resolved["can_poster"], resolved["poster_url"]), (False, ""))
