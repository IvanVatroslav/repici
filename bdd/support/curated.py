"""Vets and shelters: what staff enter in the administration and where the
public pages are. Every place, address and number here is invented.

The app's clock is never faked. To get a place that is open (or closed) at
this very moment, the hours are entered relative to the real time in Zagreb,
the same on every day of the week, so the answer does not depend on the day
the suite runs or on public holidays.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from playwright.sync_api import Page, expect

from . import ui

EMERGENCY_PATH = "/hitno/"
LIST_PATH = "/veterinari/"
GEOJSON_PATH = "/veterinari/karta.geojson"
ADMIN_LIST_PATH = "/admin/places/curatedplace/"
ADMIN_ADD_PATH = ADMIN_LIST_PATH + "add/"

EMERGENCY_TITLE = "Hitno: veterinari i skloništa"
LIST_TITLE = "Veterinari i skloništa"
KIND_LABEL = {"vet": "Veterinar", "shelter": "Sklonište"}
WEEK = range(7)
# Around the centre of Zagreb, a few hundred metres apart.
FIRST_POINT = (45.8100, 15.9700)
POINT_STEP = 0.0040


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
    checked_days_ago: int
    checked_by: str
    is_published: bool
    hours_note: str = ""
    # (opens, closes) as entered, "HH:MM"; None when no rows were entered.
    entered_hours: tuple[str, str] | None = None

    @property
    def checked_on(self) -> datetime:
        return zagreb_now() - timedelta(days=self.checked_days_ago)


def zagreb_now() -> datetime:
    return datetime.now(ui.ZAGREB)


def numbered(index: int, name: str, **fields) -> Place:
    """A place with an invented address, number and point of its own."""
    values = {
        "kind": "vet",
        "address": f"Izmišljena ulica {index}, Zagreb",
        "phone": f"091 555 01{index:02d}",
        "latitude": round(FIRST_POINT[0] + POINT_STEP * index, 6),
        "longitude": round(FIRST_POINT[1] + POINT_STEP * index, 6),
        "hours": "round the clock",
        "checked_days_ago": 0,
        "checked_by": "Dežurna Provjera",
        "is_published": True,
    }
    values.update(fields)
    return Place(name=name, **values)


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
        start, end = now + timedelta(hours=2), now + timedelta(hours=3)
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
    _field(p, "Zadnja provjera telefonom").fill(place.checked_on.strftime("%Y-%m-%d"))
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
