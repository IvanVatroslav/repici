"""Which of Zagreb's 17 city districts (gradske četvrti) a point lies in.

Most posters leave "Neighbourhood or street" empty, and a report that says
only "Zagreb" is scrolled past in a city-wide group. So the public "where"
of a report is filled in from its place: ``public_area()`` joins what the
poster typed with the district of the report's public point.

Privacy: callers pass the snapped public point, never the exact pin. If the
district came from the exact pin while the public circle sat across a
boundary, the mismatch would say which side the pin is on. The only caller
is ``reports.public.to_public``, whose queryset does not even load the pin.

The boundaries are in ``data/zagreb_districts.geojson`` (the City of
Zagreb's own file, see ``data/README.md``). They are read once, when this
module is imported, into a tuple that nothing changes afterwards: 17
polygons need no table, no migration and no deploy step, a lookup takes
some tens of microseconds, and a missing or broken file stops the app at
startup instead of on the first report page. No network, no outside service.
"""

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from django.contrib.gis.geos import GEOSGeometry, Point

from .geo import WGS84_SRID

DISTRICTS_PATH = Path(__file__).resolve().parent / "data" / "zagreb_districts.geojson"
NAME_SEPARATOR = " - "  # as the city writes them: "Trešnjevka - sjever"
# Parts of official names that say which half, not which place: typing
# "sjever" alone does not name "Trešnjevka - sjever".
COMPASS_WORDS = frozenset({"sjever", "jug", "istok", "zapad"})
_FOLD = str.maketrans({"đ": "d", "Đ": "d"})


@dataclass(frozen=True)
class District:
    name: str
    # (west, south, east, north) in degrees: a cheap test before the exact one.
    bounds: tuple[float, float, float, float]
    shape: GEOSGeometry


def load_districts(path: Path) -> tuple[District, ...]:
    """The districts in the file's order (by the city's code), which is the
    order ``district_name`` tries them in."""
    with path.open(encoding="utf-8") as file:
        features = json.load(file)["features"]
    if not features:
        raise ValueError(f"No districts in {path}")
    districts = []
    for feature in features:
        shape = GEOSGeometry(json.dumps(feature["geometry"]), srid=WGS84_SRID)
        districts.append(District(feature["properties"]["name"], shape.extent, shape))
    return tuple(districts)


DISTRICTS = load_districts(DISTRICTS_PATH)


def district_name(point: Point) -> str:
    """The official name of the district the WGS 84 point is in, or "".

    A point exactly on a shared edge belongs to both neighbours; it gets the
    one that comes first in the file, so the answer is always the same.
    """
    for district in DISTRICTS:
        west, south, east, north = district.bounds
        if west <= point.x <= east and south <= point.y <= north and district.shape.covers(point):
            return district.name
    return ""


def _folded(text: str) -> str:
    """Lower case, without diacritics, punctuation as single spaces: how
    people type place names ("tresnjevka-sjever")."""
    # "đ" has no Unicode decomposition, so it is folded by hand.
    decomposed = unicodedata.normalize("NFKD", text.translate(_FOLD))
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", plain.casefold()))


def _names_district(typed: str, district: str) -> bool:
    """Whether the typed text already says the district, or one of the places
    in its name: "Trešnjevka" is enough for "Trešnjevka - sjever", and
    "Žitnjak" for "Peščenica - Žitnjak"."""
    typed_folded = _folded(typed)
    places = [
        folded
        for part in district.split(NAME_SEPARATOR)
        if (folded := _folded(part)) and folded not in COMPASS_WORDS
    ]
    return any(place in typed_folded for place in places)


def public_area(typed: str, district: str) -> str:
    """The public "where" of a report: the poster's words, then the district
    ("Kod Cvjetnog placa, Trešnjevka - sjever"). Only one of them when the
    other adds nothing: the typed text alone when it already names the
    district ("Trešnjevka, kod tržnice"), the district alone when it only
    completes what was typed ("Dubrava" in Gornja Dubrava). Either may be
    empty; outside Zagreb there is no district."""
    typed = typed.strip()
    if not typed or not district:
        return typed or district
    if _names_district(typed, district):
        return typed
    if _folded(typed) in _folded(district):
        return district
    return f"{typed}, {district}"


def district_hashtag(area: str) -> str:
    """The first place of a district's name that a public area mentions, as a
    hashtag word without diacritics or spaces ("tresnjevka"), or "".

    Only names from the city's list count, so a hashtag never repeats a
    street or anything else the poster typed."""
    folded_area = f" {_folded(area)} "
    for district in DISTRICTS:
        for part in district.name.split(NAME_SEPARATOR):
            place = _folded(part)
            if place and place not in COMPASS_WORDS and f" {place} " in folded_area:
                return place.replace(" ", "")
    return ""
