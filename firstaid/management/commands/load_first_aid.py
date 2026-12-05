"""Add the first-aid entries of a data file that the database does not have yet.

    python manage.py load_first_aid [--file PATH]

Safe to run again: an entry whose address (slug) is already in the database
is left exactly as it is, so nothing edited in the admin is ever
overwritten. The file in the repository (firstaid/data/drafts.json) holds
unpublished drafts that no vet has read; a vet reads and publishes them in
the admin. Every entry is validated like the admin validates it, so a file
cannot publish an entry without the date a vet read it.

A management command, not a data migration: the codebase's data migrations
only fill in columns of existing rows, and drafts that the editor deletes
should not come back on the next deploy.
"""

import json
from datetime import date
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from firstaid.models import LANGUAGES, TEXT_FIELDS, FirstAidEntry

DRAFTS = Path(__file__).resolve().parents[2] / "data" / "drafts.json"
# Fields of the file whose value is a list: stored one item per line.
LIST_FIELDS = ("do", "dont", "how_fast", "tell_vet")


def entry_from(record: dict) -> FirstAidEntry:
    """A model instance, not saved, from one record of the data file."""
    entry = FirstAidEntry(
        slug=record["slug"],
        kind=record["kind"],
        animal=record["animal"],
        urgency=record["urgency"],
        sources="\n".join(record.get("sources", [])),
        editor_note=record.get("editor_note", ""),
        vet_read_on=date.fromisoformat(record["vet_read_on"])
        if record.get("vet_read_on")
        else None,
        is_published=bool(record.get("published", False)),
    )
    for language in LANGUAGES:
        texts = record.get(language, {})
        for field in TEXT_FIELDS:
            key = "words" if field == "search_words" else field
            value = texts.get(key, [] if field in LIST_FIELDS else "")
            setattr(
                entry, f"{field}_{language}", "\n".join(value) if field in LIST_FIELDS else value
            )
    return entry


class Command(BaseCommand):
    help = "Add the first-aid entries of a data file that are not in the database yet."

    def add_arguments(self, parser):
        parser.add_argument("--file", type=Path, default=DRAFTS, help="The data file (JSON).")

    def handle(self, *args, file: Path, **options):
        try:
            records = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise CommandError(f"Cannot read the first-aid data file {file}: {error}") from error
        existing = set(FirstAidEntry.objects.values_list("slug", flat=True))
        added = 0
        with transaction.atomic():
            for record in records:
                if record["slug"] in existing:
                    continue
                entry = entry_from(record)
                try:
                    entry.full_clean()
                except ValidationError as error:
                    raise CommandError(
                        f"First-aid entry {record['slug']!r} in {file} is not valid: {error}"
                    ) from error
                entry.save()
                existing.add(entry.slug)
                added += 1
        kept = len(records) - added
        self.stdout.write(
            f"Added {added} first-aid entries; {kept} were already there and were left as they are."
        )
