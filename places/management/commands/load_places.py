"""Add the draft places of a data file that the database does not have yet.

    python manage.py load_places [--file PATH]

The file (places/data/drafts.json by default) holds vets and shelters
collected from each place's own website, each with its sources and the day
they were read; places/data/register-drafts.json (convert_vet_registers)
holds the places known only from the Ministry of Agriculture's register.
Each record names its county and what it is known from ("known_from":
"website" or "register"). Every draft is added unpublished and unchecked: the file
can never publish a place and can never claim a phone check (a record with
"published": true, "last_checked" or "checked_by" is refused). Someone
phones the place, corrects what differs and publishes it in the admin.

Safe to run again: a record whose key is already in the database is left
exactly as it is, so nothing edited in the admin is ever overwritten, and
nothing is ever deleted. Every record is validated like the admin validates
a place, its hours included; one invalid record adds nothing at all.

The same shape of command as load_first_aid, for the same reasons.
"""

import json
import re
from datetime import date, time
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from places.models import LAST_WEEKDAY, CuratedHours, CuratedPlace, is_in_places_area
from reports.geo import make_point

DRAFTS = Path(__file__).resolve().parents[2] / "data" / "drafts.json"
REQUIRED_TEXT = ("key", "name", "kind", "address", "county", "phone", "known_from")
OPTIONAL_TEXT = ("website", "source_note")
OTHER_KEYS = (
    "latitude",
    "longitude",
    "is_round_the_clock",
    "holiday_rule",
    "hours",
    "sources",
    "source_read_on",
)
# Only a person who phoned the place sets these, in the admin.
PHONE_CHECK_KEYS = ("last_checked", "checked_by")
KNOWN_KEYS = {*REQUIRED_TEXT, *OPTIONAL_TEXT, *OTHER_KEYS, *PHONE_CHECK_KEYS, "published"}
HOURS_KEYS = {"weekday", "opens", "closes"}
CLOCK_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d\Z")


def _refuse(field: str, message: str):
    return ValidationError({field: [message]})


def _text(record: dict, field: str, *, required: bool) -> str:
    value = record.get(field, None if required else "")
    if not isinstance(value, str) or (required and not value.strip()):
        raise _refuse(field, "must be a non-empty string" if required else "must be a string")
    return value


def _refuse_publishing(record: dict) -> None:
    unknown = sorted(set(record) - KNOWN_KEYS)
    if unknown:
        raise _refuse(unknown[0], "is not a field of the places file")
    if record.get("published") not in (None, False):
        raise _refuse("published", "a file never publishes; publish in the admin after the call")
    for field in PHONE_CHECK_KEYS:
        if record.get(field) not in (None, ""):
            raise _refuse(field, "only the admin records a phone check, after the call")


def _point(record: dict):
    latitude, longitude = record.get("latitude"), record.get("longitude")
    if latitude is None and longitude is None:
        return None
    for field, value in (("latitude", latitude), ("longitude", longitude)):
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise _refuse(field, "must be a number, or null together with the other coordinate")
    if not is_in_places_area(latitude, longitude):
        raise _refuse("latitude", "the point is outside the area this site covers")
    return make_point(latitude, longitude)


def _clock(row: dict, field: str, index: int) -> time:
    value = row.get(field)
    if not isinstance(value, str) or not CLOCK_TIME.match(value):
        raise _refuse(f"hours[{index}].{field}", 'must be a time written "HH:MM"')
    return time.fromisoformat(value)


def _hours(record: dict) -> list[CuratedHours]:
    rows = record.get("hours", [])
    if not isinstance(rows, list):
        raise _refuse("hours", "must be a list")
    hours = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != HOURS_KEYS:
            raise _refuse(f"hours[{index}]", "must have exactly weekday, opens and closes")
        weekday = row["weekday"]
        if (
            isinstance(weekday, bool)
            or not isinstance(weekday, int)
            or not 0 <= weekday <= LAST_WEEKDAY
        ):
            raise _refuse(f"hours[{index}].weekday", "must be a whole number from 0 (Monday) to 6")
        hours.append(
            CuratedHours(
                weekday=weekday,
                opens=_clock(row, "opens", index),
                closes=_clock(row, "closes", index),
            )
        )
    return hours


def _sources(record: dict) -> str:
    sources = record.get("sources")
    if not isinstance(sources, list) or not sources:
        raise _refuse("sources", "must be a non-empty list of addresses")
    if not all(isinstance(source, str) and source.strip() for source in sources):
        raise _refuse("sources", "every source must be a non-empty string")
    return "\n".join(source.strip() for source in sources)


def _read_on(record: dict) -> date:
    value = record.get("source_read_on")
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise _refuse("source_read_on", 'must be a date written "YYYY-MM-DD"') from error


def place_from(record: dict) -> tuple[CuratedPlace, list[CuratedHours]]:
    """An unpublished, unchecked place and its hours, not saved, from one
    record of the data file. Raises ValidationError keyed by the file's field."""
    if not isinstance(record, dict):
        raise _refuse("record", "must be an object")
    _refuse_publishing(record)
    is_round_the_clock = record.get("is_round_the_clock", False)
    if not isinstance(is_round_the_clock, bool):
        raise _refuse("is_round_the_clock", "must be true or false")
    place = CuratedPlace(
        import_key=_text(record, "key", required=True),
        name=_text(record, "name", required=True),
        kind=_text(record, "kind", required=True),
        address=_text(record, "address", required=True),
        county=_text(record, "county", required=True),
        phone=_text(record, "phone", required=True),
        known_from=_text(record, "known_from", required=True),
        website=_text(record, "website", required=False),
        location=_point(record),
        is_round_the_clock=is_round_the_clock,
        sources=_sources(record),
        source_read_on=_read_on(record),
        source_note=_text(record, "source_note", required=False),
        is_published=False,
    )
    # null: the site does not say; the model's default stays and the note
    # tells the owner to ask.
    if record.get("holiday_rule") is not None:
        place.holiday_rule = _text(record, "holiday_rule", required=True)
    return place, _hours(record)


def _validated(record: dict) -> tuple[CuratedPlace, list[CuratedHours]]:
    """``place_from`` and then every check the admin makes, before anything is saved."""
    place, hours = place_from(record)
    place.full_clean()
    for index, row in enumerate(hours):
        try:
            row.full_clean(exclude=["place"])
        except ValidationError as error:
            raise ValidationError(
                {
                    f"hours[{index}].{field}": messages
                    for field, messages in error.message_dict.items()
                }
            ) from error
    return place, hours


def _describe(error: ValidationError) -> str:
    if not hasattr(error, "error_dict"):
        return "; ".join(error.messages)
    return "; ".join(
        f"{field}: {' '.join(str(message) for message in messages)}"
        for field, messages in error.message_dict.items()
    )


class Command(BaseCommand):
    help = "Add the draft places of a data file that are not in the database yet, unpublished."

    def add_arguments(self, parser):
        parser.add_argument("--file", type=Path, default=DRAFTS, help="The data file (JSON).")

    def handle(self, *args, file: Path, **options):
        try:
            records = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise CommandError(f"Cannot read the places data file {file}: {error}") from error
        if not isinstance(records, list):
            raise CommandError(f"The places data file {file} must hold a list of records.")
        existing = set(
            CuratedPlace.objects.filter(import_key__isnull=False).values_list(
                "import_key", flat=True
            )
        )
        seen = set()
        added = 0
        with transaction.atomic():
            for number, record in enumerate(records, start=1):
                key = record.get("key") if isinstance(record, dict) else None
                name = repr(key) if key else f"number {number}"
                if key in seen:
                    raise CommandError(f"Place {name} in {file} appears twice.")
                seen.add(key)
                if key in existing:
                    continue
                try:
                    place, hours = _validated(record)
                except ValidationError as error:
                    raise CommandError(
                        f"Place {name} in {file} is not valid: {_describe(error)}"
                    ) from error
                place.save()
                for row in hours:
                    row.place = place
                    row.save()
                added += 1
        kept = len(records) - added
        self.stdout.write(
            f"Added {added} draft places, unpublished; {kept} were already there "
            "and were left as they are."
        )
