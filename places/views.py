"""The emergency page and the page of vets and shelters.

Public and read-only. They work only with places.public.PublicPlace objects;
do not pass CuratedPlace instances to templates. Every view answers 404
while places.public.places_shown() is false: until PLACES_VISIBLE is on
(staff fill in and phone-check the list first) and while no place is
published, because a page with nothing on it is never shown.
"""

from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.utils import dateformat, timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET, require_safe

from adapters.maps import map_config
from core.dates import TIME_FORMAT, full_date, full_date_before_stop
from core.search_engines import open_to_search_engines

from . import registers
from .filters import KIND_CHOICES, PlaceFilter
from .public import credits_register, places_shown, public_places


def _visible_or_404() -> None:
    if not places_shown():
        raise Http404


def _register_credit(places) -> dict:
    """What the register's credit says, when a place on the page uses the
    register: the dataset's address and how old the data is. Else nothing."""
    if not credits_register(places):
        return {}
    return {
        "register_dataset_url": registers.DATASET_URL,
        "register_oldest_version": full_date(min(registers.FILE_VERSIONS)),
        "register_newest_version": full_date(max(registers.FILE_VERSIONS)),
        "register_downloaded_on": full_date_before_stop(registers.DAY_OF_DOWNLOAD),
    }


@require_safe
@open_to_search_engines
def emergency(request):
    _visible_or_404()
    now = timezone.localtime()
    places = public_places(now)
    return render(
        request,
        "places/emergency.html",
        {"places": places, "now": now, **_register_credit(places)},
    )


def _filtered(request, now):
    chosen = PlaceFilter.from_query(request.GET)
    return chosen, [place for place in public_places(now) if chosen.keeps(place)]


@require_safe
@open_to_search_engines
def place_list(request):
    _visible_or_404()
    now = timezone.localtime()
    chosen, places = _filtered(request, now)
    return render(
        request,
        "places/list.html",
        {
            "places": places,
            "now": now,
            "filter": chosen,
            "kind_choices": KIND_CHOICES,
            "map_config": map_config(),
            **_register_credit(places),
        },
    )


# The open state is worked out when the data is built: a minute old at most.
@require_GET
@cache_control(max_age=60)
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
