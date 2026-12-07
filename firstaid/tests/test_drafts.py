"""firstaid/data/drafts.json: the drafts a vet has not read yet."""

import json
import re

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from firstaid.loading import FIRST_AID_FILE as DRAFTS
from firstaid.loading import first_aid_entry_from as entry_from
from firstaid.models import LANGUAGES, validate_source_lines
from firstaid.public import source

CROATIAN_LETTERS = re.compile("[čćđšžČĆĐŠŽ]")
# A phone number: a run of digits, perhaps with spaces, slashes or dashes.
PHONE_NUMBER = re.compile(r"\d[\d /-]{6,}\d")
SHOWN_FIELDS = ("name", "summary", "do", "dont", "how_fast", "tell_vet")


def records():
    return json.loads(DRAFTS.read_text(encoding="utf-8"))


def shown_text(entry, language):
    return "\n".join(entry.text(field, language) for field in SHOWN_FIELDS)


class DraftsTests(SimpleTestCase):
    def test_only_a_source_check_publishes_and_no_entry_claims_a_vet(self):
        """The file publishes only what was compared with its sources and never claims a vet."""
        entries = [entry_from(record) for record in records()]
        self.assertEqual(
            [
                e.slug
                for e in entries
                if e.vet_read_on or e.is_published != (e.sources_checked_on is not None)
            ],
            [],
        )

    def test_every_draft_is_complete_in_both_languages_with_sources(self):
        """Each draft can be read by a vet in Croatian and English and says where it comes from."""
        incomplete = [
            record["slug"]
            for record in records()
            if not all(entry_from(record).has_language(code) for code in LANGUAGES)
            or not record["sources"]
        ]
        self.assertEqual(incomplete, [])

    def test_sources_are_web_addresses(self):
        """The admin refuses a source line that is not an address; so must the file."""
        for record in records():
            with self.subTest(record["slug"]):
                try:
                    validate_source_lines("\n".join(record["sources"]))
                except ValidationError as error:
                    self.fail(str(error))

    def test_no_two_sources_of_an_entry_read_the_same(self):
        """A reader can tell each listed source apart, two pages of one site too."""
        repeated = [
            record["slug"]
            for record in records()
            if len({source(url).label for url in record["sources"]}) != len(record["sources"])
        ]
        self.assertEqual(repeated, [])

    def test_english_text_has_no_croatian_letters(self):
        """The English pages show only English (english.feature's crawl checks the same)."""
        entries = [entry_from(record) for record in records()]
        self.assertEqual(
            [e.slug for e in entries if CROATIAN_LETTERS.search(shown_text(e, "en"))], []
        )

    def test_no_phone_number_in_any_entry(self):
        """Numbers come from the checked places list, never from an entry."""
        entries = [entry_from(record) for record in records()]
        found = [
            e.slug
            for e in entries
            for code in LANGUAGES
            if PHONE_NUMBER.search(shown_text(e, code))
        ]
        self.assertEqual(found, [])

    def test_addresses_are_unique(self):
        """Two drafts with one address: the loader would keep only the first."""
        slugs = [record["slug"] for record in records()]
        self.assertEqual(len(slugs), len(set(slugs)))
