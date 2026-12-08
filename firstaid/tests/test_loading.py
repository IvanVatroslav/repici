"""firstaid/loading.py and the publishing rule: what a data file may and may not say."""

import json
from datetime import date

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from firstaid.loading import first_aid_entry_from, guide_entry_from

from .test_search import GUIDE_SAMPLE

CHECKED_ON = "2026-12-01"
CHECKED_ON_DATE = date(2026, 12, 1)


def guide_record(**changes) -> dict:
    return {**json.loads(GUIDE_SAMPLE.read_text(encoding="utf-8"))[0], **changes}


def first_aid_record(**changes) -> dict:
    record = {
        "slug": "probni-unos",
        "kind": "poison",
        "animal": "dog",
        "urgency": "vet_now",
        "sources": ["https://izvor.example.test/probna-stranica"],
        "hr": {"name": "Probni unos", "summary": "Probni redak.", "do": ["Probni korak."]},
    }
    return {**record, **changes}


class LoadingTests(SimpleTestCase):
    def test_a_file_never_says_a_vet_read_an_entry(self):
        """Only the admin records a vet's reading; a file with one is refused, both kinds."""
        for build, record in (
            (first_aid_entry_from, first_aid_record(vet_read_on=CHECKED_ON)),
            (guide_entry_from, guide_record(vet_read_on=CHECKED_ON)),
        ):
            with self.subTest(build.__name__), self.assertRaises(ValidationError):
                build(record)

    def test_a_file_cannot_publish_without_the_source_check(self):
        """ "published": true alone is refused; the source check's date is the only way."""
        with self.assertRaises(ValidationError):
            guide_entry_from(guide_record(published=True))

    def test_the_source_check_publishes_and_its_absence_does_not(self):
        """A record with the day of the source check is added published; without it, a draft."""
        checked = guide_entry_from(guide_record(sources_checked_on=CHECKED_ON))
        draft = guide_entry_from(guide_record())
        self.assertEqual(
            [(e.is_published, e.sources_checked_on, e.vet_read_on) for e in (checked, draft)],
            [(True, CHECKED_ON_DATE, None), (False, None, None)],
        )

    def test_an_unknown_field_is_refused(self):
        """A misspelt key would be lost without a word; the loader stops instead."""
        with self.assertRaises(ValidationError):
            guide_entry_from(guide_record(sources_checked="2026-12-01"))

    def test_loaded_entries_are_marked_as_from_the_file(self):
        """Only an entry the loader made, and nobody saved since, may be replaced later."""
        self.assertTrue(guide_entry_from(guide_record()).loaded_from_file)

    def test_list_fields_become_one_line_each(self):
        """The guide's "why" and "see also" are stored one item per line."""
        record = json.loads(GUIDE_SAMPLE.read_text(encoding="utf-8"))[1]
        record["see_also"] = ["cokolada", "ljiljani"]
        record["hr"]["why"] = ["Prvi probni redak.", "Drugi probni redak."]
        entry = guide_entry_from(record)
        self.assertEqual(
            (entry.see_also, entry.why_hr, entry.instead_en),
            ("cokolada\nljiljani", "Prvi probni redak.\nDrugi probni redak.", ""),
        )


class PublishingRuleTests(SimpleTestCase):
    def test_publishing_needs_a_vet_or_a_source_check(self):
        """No entry reaches visitors that nobody read or compared with its sources."""
        entry = guide_entry_from(guide_record())
        entry.is_published = True
        with self.assertRaises(ValidationError) as caught:
            entry.clean()
        self.assertEqual(caught.exception.error_dict["is_published"][0].code, "not_read")

    def test_publishing_needs_the_sources(self):
        """ "Put together from the sources below" is never said of an entry with none."""
        entry = guide_entry_from(guide_record(sources=[], sources_checked_on=CHECKED_ON))
        with self.assertRaises(ValidationError) as caught:
            entry.clean()
        self.assertEqual(caught.exception.error_dict["sources"][0].code, "no_sources")

    def test_either_date_is_enough(self):
        """A vet's date alone, or a source check alone, lets a complete entry be published."""
        by_sources = guide_entry_from(guide_record(sources_checked_on=CHECKED_ON))
        by_vet = guide_entry_from(guide_record())
        by_vet.vet_read_on = CHECKED_ON_DATE
        by_vet.is_published = True
        self.assertEqual([entry.clean() for entry in (by_sources, by_vet)], [None, None])
