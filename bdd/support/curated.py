"""Vets and shelters: what staff enter in the administration, the drafts the
app's own loader adds (`manage.py load_places --file`, the way first aid's
drafts are loaded, never through the database) and where the public pages
are. Every place, address, number and source here is invented.

The app's clock is never faked. To get a place that is open (or closed) at
this very moment, the hours are entered relative to the real time in Zagreb,
the same on every day of the week, so the answer does not depend on the day
the suite runs or on public holidays.
"""

import json
import re
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from playwright.sync_api import Page, expect

from . import manage, ui

# Coordinates are rounded to a millionth of a degree, as the admin keeps them.
COORDINATE_DECIMALS = 6
# Place n of the invented register is on row n + this of its file.
REGISTER_ROW_OFFSET = 7
# A place "closed now" opens in two hours and closes in three.
CLOSED_OPENS_IN_H = 2
CLOSED_CLOSES_IN_H = 3

EMERGENCY_PATH = "/hitno/"
LIST_PATH = "/veterinari/"
GEOJSON_PATH = "/veterinari/karta.geojson"
ADMIN_LIST_PATH = "/admin/places/curatedplace/"
ADMIN_ADD_PATH = ADMIN_LIST_PATH + "add/"

EMERGENCY_TITLE = "Hitno: veterinari"
LIST_TITLE = "Veterinari i skloništa"
KIND_LABEL = {"vet": "Veterinar", "shelter": "Sklonište"}
COUNTY_LABEL = {
    "grad-zagreb": "Grad Zagreb",
    "istarska": "Istarska županija",
    "splitsko-dalmatinska": "Splitsko-dalmatinska županija",
}
# The register's dataset page: the sources of a register draft start with
# it, and a page that shows such a place links it (its licence's credit).
REGISTER_DATASET_URL = "https://data.gov.hr/ckan/dataset/upisnik-veterinarskih-sluzbi"
# Around the centre of Pula, in Istria.
PULA_POINT = (44.8700, 13.8500)
WEEK = range(7)
# Around the centre of Zagreb, a few hundred metres apart.
FIRST_POINT = (45.8100, 15.9700)
POINT_STEP = 0.0040
# The visitor's position (Trg bana Jelačića) and a degree of latitude in km
# on the page's 6371 km sphere.
HERE = (45.8131, 15.9772)
KM_PER_DEGREE = 6371 * 3.141592653589793 / 180


@dataclass
class Place:
    """What a scenario knows about a place it entered."""

    name: str
    kind: str
    address: str
    phone: str
    latitude: float
    longitude: float
    # "round the clock", "open now", "closed now" or "none".
    hours: str
    # None: nobody phoned the place.
    checked_days_ago: int | None
    checked_by: str
    is_published: bool
    hours_note: str = ""
    # (opens, closes) as entered, "HH:MM"; None when no rows were entered.
    entered_hours: tuple[str, str] | None = None
    # A draft loaded from a file (load_places): where it says it came from.
    key: str = ""
    sources: tuple[str, ...] = ()
    source_note: str = ""
    website: str = ""
    # False: the file gives no point (both coordinates null).
    point_in_file: bool = True
    # The county's code (places/counties.py); its admin label is COUNTY_LABEL's.
    county: str = "grad-zagreb"
    # "website" or "register": what a draft nobody phoned is known from.
    known_from: str = "website"

    @property
    def checked_on(self) -> datetime:
        return zagreb_now() - timedelta(days=self.checked_days_ago)


def zagreb_now() -> datetime:
    return datetime.now(ui.ZAGREB)


def south_of_here(km: float) -> tuple[float, float]:
    """A point this many km in a straight line due south of HERE."""
    return round(HERE[0] - km / KM_PER_DEGREE, COORDINATE_DECIMALS), HERE[1]


def numbered(index: int, name: str, **fields) -> Place:
    """A place with an invented address, number and point of its own."""
    values = {
        "kind": "vet",
        "address": f"Izmišljena ulica {index}, Zagreb",
        "phone": f"091 555 01{index:02d}",
        "latitude": round(FIRST_POINT[0] + POINT_STEP * index, COORDINATE_DECIMALS),
        "longitude": round(FIRST_POINT[1] + POINT_STEP * index, COORDINATE_DECIMALS),
        "hours": "round the clock",
        "checked_days_ago": 0,
        "checked_by": "Dežurna Provjera",
        "is_published": True,
    }
    values.update(fields)
    return Place(name=name, **values)


# --- Drafts loaded from a file (manage.py load_places --file) --------------------

# A day that is never in the future, whenever the suite runs.
SOURCES_READ_ON = date(2026, 11, 30)


def draft(index: int, name: str, *, has_point: bool = True) -> Place:
    """A draft as the loader adds it: unpublished, never checked by phone,
    with invented sources on a host that does not exist (example.test)."""
    place = numbered(
        index,
        name,
        hours="round the clock",
        checked_days_ago=None,
        checked_by="",
        is_published=False,
    )
    place.key = f"probni-nacrt-{index}"
    place.sources = (
        f"https://izvor-{index}.example.test/kontakt",
        f"https://izvor-{index}.example.test/radno-vrijeme",
    )
    place.source_note = f"Probna bilješka izvora {index}: na stranici piše samo broj telefona."
    place.website = f"https://ambulanta-{index}.example.test/"
    place.point_in_file = has_point
    return place


def register_draft(index: int, name: str, *, has_point: bool = True, county: str = "") -> Place:
    """A draft as convert_vet_registers writes it: known only from the
    register, no website read, no hours, its register row only in the note
    (as the converter writes it: never the row's OIB or e-mail)."""
    place = draft(index, name, has_point=has_point)
    place.key = f"register-probni-{index}"
    place.known_from = "register"
    # The register gives no hours, and the converter never claims 0-24.
    place.hours = "none"
    row = index + REGISTER_ROW_OFFSET
    place.sources = (f"{REGISTER_DATASET_URL}#probni-upisnik-{index}.xlsx,row={row}",)
    place.source_note = (
        f'probni-upisnik-{index}.xlsx row {row} (Br. {index}): "PROBNA AMBULANTA {index}", '
        f'address "PROBNA ULICA {index}, 10000 ZAGREB", phone "{place.phone}"'
    )
    place.website = ""
    if county == "istarska":
        place.county = county
        place.address = f"Izmišljena ulica {index}, Pula"
        place.latitude = round(PULA_POINT[0] + POINT_STEP * index, COORDINATE_DECIMALS)
        place.longitude = round(PULA_POINT[1] + POINT_STEP * index, COORDINATE_DECIMALS)
    return place


def also_in_register(place: Place) -> Place:
    """A website draft whose register row was found too: the register is a
    further source, and it is still known from its website."""
    place.sources = (*place.sources, f"{REGISTER_DATASET_URL}#probni-upisnik.xlsx,row=9")
    return place


def draft_record(place: Place) -> dict:
    """The record of the drafts file (places/data/drafts.json's shape) for ``place``."""
    return {
        "key": place.key,
        "name": place.name,
        "kind": place.kind,
        "address": place.address,
        "county": place.county,
        "known_from": place.known_from,
        "latitude": place.latitude if place.point_in_file else None,
        "longitude": place.longitude if place.point_in_file else None,
        "phone": place.phone,
        "website": place.website,
        "is_round_the_clock": place.hours == "round the clock",
        "holiday_rule": None,
        "hours": [],
        "sources": list(place.sources),
        "source_read_on": SOURCES_READ_ON.isoformat(),
        "source_note": place.source_note,
    }


def load_drafts(manage_command: list[str], places: list[Place]) -> str:
    """Run the app's own loader on a file of these drafts; its output."""
    records = [draft_record(place) for place in places]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False)
    try:
        return manage.run(manage_command, "load_places", "--file", file.name)
    finally:
        Path(file.name).unlink()


def open_in_admin(p: Page, base_url: str, name: str) -> None:
    """The place's own page in the administration, from the list."""
    p.goto(base_url + ADMIN_LIST_PATH)
    ui.click_and_wait(p, p.locator("#result_list").get_by_role("link", name=name, exact=True))


def fill_phone_check(p: Page, checked_by: str) -> None:
    """Today's phone check, who made it, and the tick that publishes."""
    _field(p, "Zadnja provjera telefonom").fill(zagreb_now().strftime("%Y-%m-%d"))
    _field(p, "Provjerio/la").fill(checked_by)
    tick_published(p)


def tick_published(p: Page) -> None:
    _tick_box(p, "Objavljeno").check()


def fill(p: Page, label: str, value: str) -> None:
    _field(p, label).fill(value)


def field_value(p: Page, label: str) -> str:
    return _field(p, label).input_value()


def fill_point(p: Page, place: Place) -> None:
    _field(p, "Geografska širina").fill(str(place.latitude))
    _field(p, "Geografska dužina").fill(str(place.longitude))


def field_error(p: Page, label: str) -> str:
    """The error the administration shows at a field: the element its
    aria-describedby names, as Django's forms write it."""
    field = _field(p, label)
    expect(field).to_have_attribute("aria-describedby", re.compile(r"_error\b"))
    ids = field.get_attribute("aria-describedby").split()
    return " ".join(p.locator(f"#{i}").inner_text() for i in ids if i.endswith("_error"))


def hours_for(kind: str) -> tuple[str, str] | None:
    """(opens, closes) that make a place open or closed at this moment.

    "open now" runs from an hour ago to an hour ahead, "closed now" from two
    to three hours ahead. Either may run past midnight; the app reads a
    closing time before the opening time as the next day.
    """
    now = zagreb_now().replace(second=0, microsecond=0)
    if kind == "open now":
        start, end = now - timedelta(hours=1), now + timedelta(hours=1)
    elif kind == "closed now":
        start = now + timedelta(hours=CLOSED_OPENS_IN_H)
        end = now + timedelta(hours=CLOSED_CLOSES_IN_H)
    else:
        return None
    return start.strftime("%H:%M"), end.strftime("%H:%M")


def _field(p: Page, label: str):
    """A field of the administration's form, by its label (which ends in a colon)."""
    return p.get_by_label(f"{label}:", exact=True)


def _tick_box(p: Page, label: str):
    # The administration writes a tick box's label after it, without a colon.
    return p.get_by_label(label, exact=True)


def _fill_hours(p: Page, opens: str, closes: str) -> None:
    # The rows of the hours table have column headings, not labels of their own.
    for day in WEEK:
        p.locator(f'[name="hours-{day}-weekday"]').select_option(value=str(day))
        p.locator(f'[name="hours-{day}-opens"]').fill(opens)
        p.locator(f'[name="hours-{day}-closes"]').fill(closes)


def fill_form(p: Page, base_url: str, place: Place) -> None:
    p.goto(base_url + ADMIN_ADD_PATH)
    _field(p, "Naziv").fill(place.name)
    _field(p, "Vrsta").select_option(label=KIND_LABEL[place.kind])
    _field(p, "Adresa").fill(place.address)
    _field(p, "Županija").select_option(label=COUNTY_LABEL[place.county])
    _field(p, "Geografska širina").fill(str(place.latitude))
    _field(p, "Geografska dužina").fill(str(place.longitude))
    _field(p, "Telefon").fill(place.phone)
    if place.hours == "round the clock":
        _tick_box(p, "Radi 0-24").check()
    place.entered_hours = hours_for(place.hours)
    if place.entered_hours:
        _fill_hours(p, *place.entered_hours)
    if place.hours_note:
        _field(p, "Napomena o radnom vremenu").fill(place.hours_note)
    # None and "": a place nobody phoned.
    if place.checked_days_ago is not None:
        _field(p, "Zadnja provjera telefonom").fill(place.checked_on.strftime("%Y-%m-%d"))
    if place.checked_by:
        _field(p, "Provjerio/la").fill(place.checked_by)
    if place.is_published:
        _tick_box(p, "Objavljeno").check()


def save(p: Page) -> None:
    ui.click_and_wait(p, p.get_by_role("button", name="Spremi", exact=True))


def add(p: Page, base_url: str, place: Place) -> None:
    """Enter a place in the administration and make sure it was saved."""
    fill_form(p, base_url, place)
    save(p)
    saved = p.locator(".messagelist .success")
    try:
        expect(saved).to_contain_text(place.name)
    except AssertionError as exc:
        errors = p.locator(".errornote, .errorlist").all_inner_texts()
        raise AssertionError(f"The place {place.name!r} was not saved: {errors}") from exc


def cards(p: Page):
    return p.locator("ul.places > li.place")


def card(p: Page, name: str):
    """The one place on the page with this name."""
    found = cards(p).filter(has=p.get_by_role("heading", name=name, exact=True))
    expect(found).to_have_count(1)
    return found


def names(p: Page) -> list[str]:
    return [text.strip() for text in cards(p).locator(".place-name").all_inner_texts()]
