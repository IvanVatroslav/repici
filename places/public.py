"""The public representation of a curated place.

Pages and the map data only ever receive ``PublicPlace`` objects, never
``CuratedPlace`` instances (the same idea as reports/public.py). Each field
is copied explicitly: ``checked_by`` is not among them, and only published
places are loaded at all.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.db.models import BooleanField, ExpressionWrapper, Prefetch, Q
from django.utils.translation import gettext as _

from contacts import phones
from core.dates import full_date
from reports.geo import COORDINATE_DECIMALS
from reports.public import PublicPhone

from . import counties, opening, registers
from .models import CuratedHours, CuratedPlace, KnownFrom, PlaceKind

# Columns a public query may load. checked_by, sources, source_note and
# import_key are deliberately absent.
PUBLIC_FIELDS = (
    "id",
    "name",
    "kind",
    "address",
    "county",
    "location",
    "phone",
    "website",
    "is_round_the_clock",
    "holiday_rule",
    "hours_note",
    "note",
    "last_checked",
    "source_read_on",
    "known_from",
)

# A plain link: nothing is requested from Google until the visitor follows it.
DIRECTIONS_URL = "https://www.google.com/maps/dir/"
# A closing time is named only this close to it; "until 08:00" three days
# ahead would read as today.
CLOSING_TIME_SHOWN_WITHIN = timedelta(hours=24)
# The order of the lists: what can help right now comes first.
STATE_ORDER = {opening.OPEN: 0, opening.UNKNOWN: 1, opening.CLOSED: 2}


@dataclass(frozen=True)
class PublicPlace:
    name: str
    kind: str
    kind_label: str
    address: str
    # A code of places/counties.py.
    county: str
    lat: float
    lng: float
    # None only if a stored number can no longer be read.
    phone: PublicPhone | None
    website: str
    hours_note: str
    note: str
    # True: phoned on checked_on. False: its website read, or the register
    # downloaded (is_from_register), on checked_on.
    is_phone_checked: bool
    checked_on: date
    # Nobody phoned it and it is known only from the Ministry of
    # Agriculture's register, not from its own website.
    is_from_register: bool
    # Something shown of it comes from the register, so the page credits
    # the register (Otvorena dozvola).
    uses_register: bool
    # How the data is known, in the page's language (known_line).
    known_line: str
    # opening.OPEN, CLOSED or UNKNOWN, at the moment the page was built.
    state: str
    state_line: str
    # The "0-24" chip: the place is marked round the clock and its check is
    # still valid. Old data never claims it.
    is_round_the_clock: bool

    @property
    def is_open(self) -> bool:
        return self.state == opening.OPEN

    @property
    def directions_url(self) -> str:
        query = urlencode({"api": 1, "destination": f"{self.lat},{self.lng}"}, safe=",")
        return f"{DIRECTIONS_URL}?{query}"

    def as_geojson_feature(self) -> dict:
        return {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [self.lng, self.lat]},
            "properties": {
                "name": self.name,
                "kind": self.kind,
                "kindLabel": self.kind_label,
                "address": self.address,
                "state": self.state,
                "stateLine": self.state_line,
                "roundTheClock": self.is_round_the_clock,
                "phone": self.phone.display if self.phone else "",
                "phoneHref": self.phone.href if self.phone else "",
                "directions": self.directions_url,
                "hoursNote": self.hours_note,
                "note": self.note,
                "website": self.website,
                "knownLine": self.known_line,
                "usesRegister": self.uses_register,
            },
        }


def state_line(state: opening.OpenState, now: datetime) -> str:
    """What a page says about the state. Always worded as "our data", never as a fact."""
    if state.state == opening.OPEN:
        closes = state.closes_at
        if closes is None or closes - now > CLOSING_TIME_SHOWN_WITHIN:
            return _("According to our data: open now")
        return _("According to our data: open now (until %(time)s)") % {
            "time": closes.strftime("%H:%M")
        }
    if state.state == opening.CLOSED:
        return _("According to our data: closed")
    if state.reason == opening.STALE:
        return _("Data is old, call first")
    return _("Hours not confirmed, call first")


def known_line(*, is_phone_checked: bool, is_from_register: bool, checked_on: date) -> str:
    """How a place's data is known, never more: a phone call only where
    someone phoned, the register only for a place known from nothing else."""
    if is_phone_checked:
        return _("Checked by phone on %(date)s") % {"date": full_date(checked_on)}
    if is_from_register:
        return _(
            "According to the Ministry of Agriculture's register, downloaded %(date)s. "
            "Call before you go."
        ) % {"date": full_date(checked_on)}
    return _("According to their website, read on %(date)s. Call before you go.") % {
        "date": full_date(checked_on)
    }


def _public_phone(stored: str) -> PublicPhone | None:
    number = phones.parse(stored)
    if number is None:
        return None
    return PublicPhone(display=phones.display(number), href=phones.tel_href(number))


def to_public(place: CuratedPlace, now: datetime) -> PublicPlace:
    """The public representation of ``place`` at the moment ``now`` (with a
    time zone). ``place`` comes from ``public_places``, which annotates
    ``uses_register`` without loading the sources."""
    rows = tuple(opening.Hours(row.weekday, row.opens, row.closes) for row in place.hours.all())
    # Check constraints: a phone check is whole, else sources were read.
    is_phone_checked = place.last_checked is not None
    checked_on = place.last_checked if is_phone_checked else place.source_read_on
    is_from_register = not is_phone_checked and place.known_from == KnownFrom.REGISTER
    state = opening.open_state(
        opening.PlaceHours(
            is_round_the_clock=place.is_round_the_clock,
            holiday_rule=place.holiday_rule,
            confirmed_on=checked_on,
            hours=rows,
        ),
        now,
        valid_days=settings.PLACES_CHECK_VALID_DAYS,
    )
    return PublicPlace(
        name=place.name,
        kind=place.kind,
        kind_label=str(place.get_kind_display()),
        address=place.address,
        county=place.county,
        lat=round(place.location.y, COORDINATE_DECIMALS),
        lng=round(place.location.x, COORDINATE_DECIMALS),
        phone=_public_phone(place.phone),
        website=place.website,
        hours_note=place.hours_note,
        note=place.note,
        is_phone_checked=is_phone_checked,
        checked_on=checked_on,
        is_from_register=is_from_register,
        uses_register=place.uses_register,
        known_line=known_line(
            is_phone_checked=is_phone_checked,
            is_from_register=is_from_register,
            checked_on=checked_on,
        ),
        state=state.state,
        state_line=state_line(state, now),
        is_round_the_clock=place.is_round_the_clock and state.reason != opening.STALE,
    )


def sort_key(place: PublicPlace) -> tuple:
    """Round-the-clock places that are open first, then open ones, then the
    ones to call and ask, closed ones last; by name within each group."""
    return (
        not (place.is_round_the_clock and place.is_open),
        STATE_ORDER[place.state],
        place.name.casefold(),
    )


def places_shown() -> bool:
    """Whether the vets and shelters pages exist, and so whether anything
    links to them: PLACES_VISIBLE is on and at least one vet is published
    (/hitno/ lists vets only, so a shelter alone would leave it empty). No
    page is an empty shell: with nothing to show they answer 404 as if
    switched off (docs/DECISIONS.md, "No empty shell")."""
    return (
        settings.PLACES_VISIBLE
        and CuratedPlace.objects.filter(is_published=True, kind=PlaceKind.VET).exists()
    )


def public_places(now: datetime) -> list[PublicPlace]:
    """Every published place as it stands at ``now``, most useful first."""
    hours = CuratedHours.objects.only("place_id", "weekday", "opens", "closes")
    # Whether the register is among the sources, asked of the database so
    # the sources themselves never reach a public page.
    uses_register = ExpressionWrapper(
        Q(sources__contains=registers.DATASET_URL), output_field=BooleanField()
    )
    places = (
        CuratedPlace.objects.filter(is_published=True)
        .only(*PUBLIC_FIELDS)
        .annotate(uses_register=uses_register)
        .prefetch_related(Prefetch("hours", queryset=hours))
    )
    return sorted((to_public(place, now) for place in places), key=sort_key)


def county_choices(places: list[PublicPlace]) -> list[tuple[str, str, int]]:
    """(code, name, how many) of every county with one of ``places``: the
    City of Zagreb first, the rest by name in the page's language. A county
    without a place is never offered."""
    counted: dict[str, int] = {}
    for place in places:
        counted[place.county] = counted.get(place.county, 0) + 1
    names = dict(counties.COUNTIES)
    chosen = [(code, str(names[code]), count) for code, count in counted.items()]
    zagreb = counties.CITY_OF_ZAGREB
    return sorted(chosen, key=lambda row: (row[0] != zagreb, counties.fold(row[1])))


def shows_open_state(places: list[PublicPlace]) -> bool:
    """Whether a list of ``places`` needs the line saying when "open" and
    "closed" were worked out: only if one of them is known to be either."""
    return any(place.state != opening.UNKNOWN for place in places)


def credits_register(places: list[PublicPlace]) -> bool:
    """Whether a page showing ``places`` must credit the register."""
    return any(place.uses_register for place in places)
