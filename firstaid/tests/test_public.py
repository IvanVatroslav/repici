"""firstaid/public.py: what a page may say about an entry and how it is known."""

import json
from dataclasses import fields
from datetime import date

from django.test import SimpleTestCase
from django.utils import translation

from firstaid.loading import FIRST_AID_FILE as DRAFTS
from firstaid.loading import first_aid_entry_from as entry_from
from firstaid.loading import guide_entry_from
from firstaid.public import (
    PublicEntry,
    PublicGuideEntry,
    Reading,
    name_order,
    to_public,
    to_public_guide,
)

from .test_search import GUIDE_SAMPLE

READ_ON = date(2026, 12, 1)
CHECKED_ON = date(2026, 12, 2)
NOT_PUBLIC = {"claims", "editor_note", "search_words", "words", "loaded_from_file"}


def lilies():
    record = next(
        r for r in json.loads(DRAFTS.read_text(encoding="utf-8")) if r["slug"] == "ljiljani"
    )
    return entry_from(record)


def tuna():
    record = next(
        r
        for r in json.loads(GUIDE_SAMPLE.read_text(encoding="utf-8"))
        if r["slug"] == "probna-tuna"
    )
    return guide_entry_from(record)


class ToPublicTests(SimpleTestCase):
    def test_a_draft_with_dates_typed_in_claims_no_reading(self):
        """A page never says how an entry is known when it is not published."""
        entry = lilies()
        entry.vet_read_on = READ_ON
        entry.sources_checked_on = CHECKED_ON
        public = to_public(entry, "hr")
        self.assertEqual((public.reading, public.is_draft), (Reading(None, False), True))

    def test_a_published_entry_a_vet_read_keeps_its_vet_date(self):
        """Visitors see the real day a vet read a published entry, even if it was also checked."""
        entry = lilies()
        entry.vet_read_on = READ_ON
        entry.sources_checked_on = CHECKED_ON
        entry.is_published = True
        public = to_public(entry, "hr")
        self.assertEqual((public.reading, public.is_draft), (Reading(READ_ON, False), False))

    def test_an_entry_published_from_its_sources_says_no_vet_read_it(self):
        """Without a vet's date a published guide entry is "put together from the sources"."""
        entry = tuna()
        entry.sources_checked_on = CHECKED_ON
        entry.is_published = True
        self.assertEqual(to_public_guide(entry, "hr").reading, Reading(None, True))

    def test_public_entries_carry_no_internal_field(self):
        """The claims, the editor's note and the words people type never reach a template."""
        names = {field.name for cls in (PublicEntry, PublicGuideEntry) for field in fields(cls)}
        self.assertEqual(names & NOT_PUBLIC, set())

    def test_a_guide_entry_keeps_its_lines_and_first_aid_addresses(self):
        """The guide's page gets each line of "why" and the first-aid entries it points to."""
        record = json.loads(GUIDE_SAMPLE.read_text(encoding="utf-8"))[1]
        record["see_also"] = ["cokolada", "ljiljani"]
        record["en"]["why"] = ["A first test line.", "A second test line."]
        with translation.override("en"):
            public = to_public_guide(guide_entry_from(record), "en")
        self.assertEqual(
            (public.name, public.why, public.instead, public.see_also, public.verdict_label),
            (
                "Chocolate (test entry)",
                ("A first test line.", "A second test line."),
                (),
                ("cokolada", "ljiljani"),
                "Not safe",
            ),
        )


def sorted_names(names: list[str], language: str) -> list[str]:
    return sorted(names, key=lambda name: name_order(name, language))


class NameOrderTests(SimpleTestCase):
    def test_croatian_letters_with_marks_follow_their_base_letter(self):
        """In Croatian, Č and Ć follow C, Đ follows D, Š follows S and Ž follows Z, in any case."""
        names = ["Žaba", "zmija", "Što šteti", "Sol", "đumbir", "Dim", "ćup", "Čokolada", "cvijeće"]
        expected = [
            "cvijeće",
            "Čokolada",
            "ćup",
            "Dim",
            "đumbir",
            "Sol",
            "Što šteti",
            "zmija",
            "Žaba",
        ]
        self.assertEqual(sorted_names(names, "hr"), expected)

    def test_croatian_digraphs_are_one_letter(self):
        """In Croatian, Lj, Nj and Dž are letters of their own: Luk before Ljiljani, Dž after Dz."""
        names = ["Ljiljani", "Luk", "Njuška", "Nos", "Džem", "Dzeta", "Đak"]
        expected = ["Dzeta", "Džem", "Đak", "Luk", "Ljiljani", "Nos", "Njuška"]
        self.assertEqual(sorted_names(names, "hr"), expected)

    def test_english_names_sort_without_their_leading_article(self):
        """In English, "A cat breathing ..." stands under C, not first."""
        names = ["Bleeding", "A cat breathing fast", "The bite", "An antifreeze leak", "Chocolate"]
        expected = [
            "An antifreeze leak",
            "The bite",
            "Bleeding",
            "A cat breathing fast",
            "Chocolate",
        ]
        self.assertEqual(sorted_names(names, "en"), expected)
