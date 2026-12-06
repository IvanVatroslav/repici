"""firstaid/public.py: what a page may say about an entry."""

import json
from datetime import date

from django.test import SimpleTestCase

from firstaid.management.commands.load_first_aid import DRAFTS, entry_from
from firstaid.public import to_public

READ_ON = date(2026, 12, 1)


def lilies():
    record = next(
        r for r in json.loads(DRAFTS.read_text(encoding="utf-8")) if r["slug"] == "ljiljani"
    )
    return entry_from(record)


class ToPublicTests(SimpleTestCase):
    def test_a_draft_with_a_date_typed_in_claims_no_vet_reading(self):
        """A page never says "read by a vet" for an entry that is not published."""
        entry = lilies()
        entry.vet_read_on = READ_ON
        public = to_public(entry, "hr")
        self.assertEqual((public.vet_read_on, public.is_draft), (None, True))

    def test_a_published_entry_keeps_its_vet_date(self):
        """Visitors see the real day a vet read a published entry."""
        entry = lilies()
        entry.vet_read_on = READ_ON
        entry.is_published = True
        public = to_public(entry, "hr")
        self.assertEqual((public.vet_read_on, public.is_draft), (READ_ON, False))
