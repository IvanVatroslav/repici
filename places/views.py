"""The emergency page and the page of vets and shelters.

The emergency page (/hitno/) lists vets only. Without a county it offers
the counties and, with JavaScript, the nearest vets (js/nearest-vets.js,
which sorts the map data in the browser: the visitor's position never
reaches the server). With ``?zupanija=`` it lists that county's vets, a few
at a time (``?broj=``), so it works without JavaScript and without a
position. The page of vets and shelters pages a county's places the same
way (``_paged``).

Public and read-only. They work only with places.public.PublicPlace objects;
do not pass CuratedPlace instances to templates. Every view answers 404
while places.public.places_shown() is false: until PLACES_VISIBLE is on
(staff fill in and phone-check the list first) and while no vet is
published, because a page with nothing on it is never shown.
"""

from urllib.parse import urlencode

from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.utils import dateformat, timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET, require_safe

from adapters.maps import map_config
from core.dates import TIME_FORMAT
from core.search_engines import open_to_search_engines

from . import counties
from .filters import (
    COUNTY_PARAMETER,
    FIRST_SHOWN,
    KIND_CHOICES,
    MORE_SHOWN,
    SHOWN_PARAMETER,
    PlaceFilter,
    shown_count,
)
from .models import PlaceKind
from .public import county_choices, credits_register, places_shown, public_places, shows_open_state

# How long a browser may keep the places' GeoJSON.
GEOJSON_MAX_AGE_SECONDS = 60


def _visible_or_404() -> None:
    if not places_shown():
        raise Http404


def _paged(request, places, query: str) -> tuple[list, str]:
    """The first few of a list (``?broj=``), and the address that shows more
    while there are more; "query" is the list's own filters, kept in it."""
    count = shown_count(request.GET.get(SHOWN_PARAMETER))
    # "Show more" never hides a single place: a list one longer is shown whole.
    if len(places) <= count + 1:
        return places, ""
    # The anchor is the first place not shown yet, so the page opens there.
    more = urlencode({SHOWN_PARAMETER: count + MORE_SHOWN})
    return places[:count], f"?{query}&{more}#place-{count + 1}"


def _county_list(request, vets) -> dict:
    """One county's vets for the emergency page, a few at a time. Nothing
    without a county."""
    county = PlaceFilter.from_query(request.GET).county
    if not county:
        return {}
    in_county = [place for place in vets if place.county == county]
    shown, more_url = _paged(request, in_county, urlencode({COUNTY_PARAMETER: county}))
    return {
        "county": county,
        "county_name": dict(counties.COUNTIES)[county],
        "places": shown,
        "more_url": more_url,
        "show_snapshot": shows_open_state(shown),
        "show_register_credit": credits_register(shown),
    }


@require_safe
@open_to_search_engines
def emergency(request):
    _visible_or_404()
    now = timezone.localtime()
    vets = [place for place in public_places(now) if place.kind == PlaceKind.VET]
    return render(
        request,
        "places/emergency.html",
        {
            "now": now,
            "counties": county_choices(vets),
            # js/nearest-vets.js's "Show more" step, the same as the lists'.
            "more_step": MORE_SHOWN,
            # js/nearest-vets.js's first group, the same as the lists'.
            "first_shown": FIRST_SHOWN,
            **_county_list(request, vets),
        },
    )


def _filtered(request, now):
    chosen = PlaceFilter.from_query(request.GET)
    return chosen, [place for place in public_places(now) if chosen.keeps(place)]


@require_safe
@open_to_search_engines
def place_list(request):
    """Rows only for a chosen county, a few at a time; without one, the
    counties that have a place the other filters keep. The map gets every
    place they keep."""
    _visible_or_404()
    now = timezone.localtime()
    chosen, places = _filtered(request, now)
    shown, more_url = ([], "")
    if chosen.county:
        shown, more_url = _paged(request, places, chosen.query_string)
    prefix = f"?{chosen.query_string}&" if chosen.query_string else "?"
    county_links = [
        (f"{prefix}{COUNTY_PARAMETER}={code}", name, count)
        for code, name, count in county_choices(places)
    ]
    return render(
        request,
        "places/list.html",
        {
            "places": shown,
            "more_url": more_url,
            "any_place": bool(places),
            "county_links": county_links,
            "county_options": county_choices(public_places(now)),
            "now": now,
            "filter": chosen,
            "kind_choices": KIND_CHOICES,
            "map_config": map_config(),
            "show_snapshot": shows_open_state(shown),
            "show_register_credit": credits_register(shown),
        },
    )


# The open state is worked out when the data is built: a minute old at most.
@require_GET
@cache_control(max_age=GEOJSON_MAX_AGE_SECONDS)
def place_geojson(request):
    """Every published place the filters keep, for the map and for the
    nearest vets (js/nearest-vets.js), which sorts them in the browser. The
    snapshot line says when "open" and "closed" were worked out."""
    _visible_or_404()
    now = timezone.localtime()
    _chosen, places = _filtered(request, now)
    snapshot = _("Open and closed as of %(time)s") % {"time": dateformat.format(now, TIME_FORMAT)}
    return JsonResponse(
        {
            "type": "FeatureCollection",
            "generatedAt": now.isoformat(),
            "snapshotLine": snapshot,
            "features": [place.as_geojson_feature() for place in places],
        }
    )
