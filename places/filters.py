"""The filters of the vets and shelters page, read from the address.

Plain GET parameters, so the filters work without JavaScript and a filtered
page can be linked to: ``?otvoreno=1`` (open now), ``?0-24=1`` (round the
clock), ``?vrsta=veterinar`` or ``?vrsta=skloniste`` and ``?zupanija=`` with
a county's code (places/counties.py).
"""

from dataclasses import dataclass
from urllib.parse import urlencode

from django.utils.translation import gettext_lazy as _

from . import counties
from .models import PlaceKind
from .public import PublicPlace

OPEN_PARAMETER = "otvoreno"
ROUND_THE_CLOCK_PARAMETER = "0-24"
KIND_PARAMETER = "vrsta"
COUNTY_PARAMETER = "zupanija"
ON = "1"
# The words in the address are Croatian, like the paths.
KIND_BY_SLUG = {"veterinar": PlaceKind.VET.value, "skloniste": PlaceKind.SHELTER.value}
# The filter picks many places, so its choices are plural.
KIND_CHOICES = (("veterinar", _("Vets")), ("skloniste", _("Shelters")))


@dataclass(frozen=True)
class PlaceFilter:
    open_now: bool = False
    round_the_clock: bool = False
    # A key of KIND_BY_SLUG, or "" for every kind.
    kind_slug: str = ""
    # A code of places/counties.py, or "" for every county.
    county: str = ""

    @classmethod
    def from_query(cls, query) -> "PlaceFilter":
        """From a request's GET. Anything unreadable means "not filtered"."""
        slug = query.get(KIND_PARAMETER, "")
        county = query.get(COUNTY_PARAMETER, "")
        return cls(
            open_now=query.get(OPEN_PARAMETER) == ON,
            round_the_clock=query.get(ROUND_THE_CLOCK_PARAMETER) == ON,
            kind_slug=slug if slug in KIND_BY_SLUG else "",
            county=county if county in counties.CODES else "",
        )

    def keeps(self, place: PublicPlace) -> bool:
        if self.open_now and not place.is_open:
            return False
        if self.round_the_clock and not place.is_round_the_clock:
            return False
        if self.county and place.county != self.county:
            return False
        return not self.kind_slug or place.kind == KIND_BY_SLUG[self.kind_slug]

    @property
    def is_set(self) -> bool:
        return self.open_now or self.round_the_clock or bool(self.kind_slug or self.county)

    @property
    def query_string(self) -> str:
        """The same filters as an address query, for the map data."""
        pairs = []
        if self.open_now:
            pairs.append((OPEN_PARAMETER, ON))
        if self.round_the_clock:
            pairs.append((ROUND_THE_CLOCK_PARAMETER, ON))
        if self.kind_slug:
            pairs.append((KIND_PARAMETER, self.kind_slug))
        if self.county:
            pairs.append((COUNTY_PARAMETER, self.county))
        return urlencode(pairs)


# A county's list on /hitno/ shows this many places first, then this many
# more each time "Show more" is pressed (``?broj=``), so a long county is
# never one very tall page. A list only one longer than that is shown whole
# (places/views.py, _paged), so "Show more" never hides a single place.
SHOWN_PARAMETER = "broj"
FIRST_SHOWN = 5
MORE_SHOWN = 10
# The vet tile on the first-aid pages (places/_nearest.html with tile)
# shows only the nearest few: it stands before the page's own content.
TILE_SHOWN = 3
# A ?broj= with more digits than this counts as unreadable.
SHOWN_MAX_DIGITS = 4


def shown_count(raw: str | None) -> int:
    """How many places of a list to show, from ``?broj=``: at least
    FIRST_SHOWN; anything unreadable means FIRST_SHOWN."""
    if raw is None or not (raw.isascii() and raw.isdigit()) or len(raw) > SHOWN_MAX_DIGITS:
        return FIRST_SHOWN
    return max(FIRST_SHOWN, int(raw))
