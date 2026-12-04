"""The filters of the vets and shelters page, read from the address.

Plain GET parameters, so the filters work without JavaScript and a filtered
page can be linked to: ``?otvoreno=1`` (open now), ``?0-24=1`` (round the
clock) and ``?vrsta=veterinar`` or ``?vrsta=skloniste``.
"""

from dataclasses import dataclass
from urllib.parse import urlencode

from django.utils.translation import gettext_lazy as _

from .models import PlaceKind
from .public import PublicPlace

OPEN_PARAMETER = "otvoreno"
ROUND_THE_CLOCK_PARAMETER = "0-24"
KIND_PARAMETER = "vrsta"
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

    @classmethod
    def from_query(cls, query) -> "PlaceFilter":
        """From a request's GET. Anything unreadable means "not filtered"."""
        slug = query.get(KIND_PARAMETER, "")
        return cls(
            open_now=query.get(OPEN_PARAMETER) == ON,
            round_the_clock=query.get(ROUND_THE_CLOCK_PARAMETER) == ON,
            kind_slug=slug if slug in KIND_BY_SLUG else "",
        )

    def keeps(self, place: PublicPlace) -> bool:
        if self.open_now and not place.is_open:
            return False
        if self.round_the_clock and not place.is_round_the_clock:
            return False
        return not self.kind_slug or place.kind == KIND_BY_SLUG[self.kind_slug]

    @property
    def is_set(self) -> bool:
        return self.open_now or self.round_the_clock or bool(self.kind_slug)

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
        return urlencode(pairs)
