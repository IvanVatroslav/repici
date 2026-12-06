"""Load the first-aid entries and the food guide from their data files.

Used by ``manage.py load_first_aid`` and ``manage.py load_guide``. A record
becomes an unsaved model instance (``first_aid_entry_from``,
``guide_entry_from``: pure, unit-tested) and is validated like the admin
validates it before anything is saved; one invalid record adds nothing.

A file can publish an entry one way only: a record that carries
``sources_checked_on``, the day someone who did not write it compared every
shown line with its sources, is added published that way. A file never
says a vet read anything: ``vet_read_on`` and ``published`` are refused,
and a vet's reading is entered in the admin.

An entry whose address is already in the database is left exactly as it
is, unless ``replace_drafts`` is set: then an entry that is unpublished and
still as the loader added it (``loaded_from_file``, cleared by any save in
the admin) is replaced by the file's record. Published entries, entries
added or saved in the admin, and entries the file does not name are never
touched, and nothing is ever deleted.
"""

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import CommandError
from django.db import transaction

from .models import (
    GUIDE_TEXT_FIELDS,
    LANGUAGES,
    TEXT_FIELDS,
    CuratedText,
    FirstAidEntry,
    GuideEntry,
)

DATA = Path(__file__).resolve().parent / "data"
FIRST_AID_FILE = DATA / "drafts.json"
GUIDE_FILE = DATA / "guide-drafts.json"
# Keys every record may have, whatever its kind.
SHARED_KEYS = frozenset({"slug", "animal", "sources", "claims", "editor_note", "hr", "en"})
CHECKED_KEY = "sources_checked_on"
FIRST_AID_KEYS = SHARED_KEYS | {"kind", "urgency", CHECKED_KEY}
GUIDE_KEYS = SHARED_KEYS | {"verdict", "see_also", CHECKED_KEY}
# Only the admin records these: a vet's reading, or publishing without one.
REFUSED_KEYS = {
    "vet_read_on": "a file never says a vet read an entry; enter a vet's reading in the admin",
    "published": f"a file publishes only through {CHECKED_KEY}; leave published out",
    "is_published": f"a file publishes only through {CHECKED_KEY}; leave is_published out",
}
# Fields of a language whose value is a list: stored one item per line.
FIRST_AID_LISTS = ("do", "dont", "how_fast", "tell_vet")
GUIDE_LISTS = ("why", "instead", "if_eaten")


def _check_keys(record: dict, known: frozenset) -> None:
    for key, reason in REFUSED_KEYS.items():
        if key in record:
            raise ValidationError({key: [reason]})
    unknown = sorted(set(record) - known)
    if unknown:
        raise ValidationError({unknown[0]: ["is not a field of this data file"]})


def _apply_common(entry: CuratedText, record: dict) -> None:
    entry.sources = "\n".join(record.get("sources", []))
    entry.claims = record.get("claims", [])
    entry.editor_note = record.get("editor_note", "")
    checked = record.get(CHECKED_KEY)
    entry.sources_checked_on = date.fromisoformat(checked) if checked else None
    entry.is_published = entry.sources_checked_on is not None
    entry.loaded_from_file = True


def _apply_texts(entry: CuratedText, record: dict, fields: tuple, list_fields: tuple) -> None:
    for language in LANGUAGES:
        texts = record.get(language, {})
        for field in fields:
            key = "words" if field == "search_words" else field
            is_list = field in list_fields
            value = texts.get(key, [] if is_list else "")
            setattr(entry, f"{field}_{language}", "\n".join(value) if is_list else value)


def first_aid_entry_from(record: dict) -> FirstAidEntry:
    """A first-aid entry, not saved, from one record of the data file."""
    _check_keys(record, FIRST_AID_KEYS)
    entry = FirstAidEntry(
        slug=record["slug"],
        kind=record["kind"],
        animal=record["animal"],
        urgency=record["urgency"],
    )
    _apply_common(entry, record)
    _apply_texts(entry, record, TEXT_FIELDS, FIRST_AID_LISTS)
    return entry


def guide_entry_from(record: dict) -> GuideEntry:
    """A guide entry, not saved, from one record of the data file."""
    _check_keys(record, GUIDE_KEYS)
    entry = GuideEntry(
        slug=record["slug"],
        animal=record["animal"],
        verdict=record["verdict"],
        see_also="\n".join(record.get("see_also", [])),
    )
    _apply_common(entry, record)
    _apply_texts(entry, record, GUIDE_TEXT_FIELDS, GUIDE_LISTS)
    return entry


@dataclass(frozen=True)
class Loaded:
    added: int
    replaced: int
    kept: int

    def summary(self, what: str) -> str:
        return (
            f"Added {self.added} {what}, replaced {self.replaced} unchanged drafts; "
            f"{self.kept} were already there and were left as they are."
        )


def read_records(file: Path) -> list[dict]:
    try:
        records = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CommandError(f"Cannot read the data file {file}: {error}") from error
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise CommandError(f"The data file {file} must hold a list of records.")
    return records


def load(records: list[dict], build, *, file: Path, replace_drafts: bool) -> Loaded:
    """Add (and with ``replace_drafts`` replace) the entries ``build`` makes of ``records``."""
    added = replaced = kept = 0
    with transaction.atomic():
        for record in records:
            try:
                entry = build(record)
            except (KeyError, ValueError, ValidationError) as error:
                raise CommandError(
                    f"Record {record.get('slug')!r} in {file} is not valid: {error!r}"
                ) from error
            existing = type(entry).objects.filter(slug=entry.slug).first()
            replaceable = (
                existing is not None
                and replace_drafts
                and existing.loaded_from_file
                and not existing.is_published
            )
            if existing is not None and not replaceable:
                kept += 1
                continue
            if replaceable:
                entry.pk = existing.pk
                entry.created_at = existing.created_at
                # An update, so full_clean's unique check leaves this row out.
                entry._state.adding = False
            try:
                entry.full_clean()
            except ValidationError as error:
                raise CommandError(
                    f"Entry {entry.slug!r} in {file} is not valid: {error}"
                ) from error
            entry.save()
            if replaceable:
                replaced += 1
            else:
                added += 1
    return Loaded(added=added, replaced=replaced, kept=kept)
