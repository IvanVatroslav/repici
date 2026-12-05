"""The emergency page and the page of vets and shelters.

Public and read-only. They work only with places.public.PublicPlace objects;
do not pass CuratedPlace instances to templates. Every view answers 404
until PLACES_VISIBLE is on: staff fill in and phone-check the list first.
"""

from django.conf import settings
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_safe

from adapters.maps import map_config
from core.search_engines import open_to_search_engines

from .filters import KIND_CHOICES, PlaceFilter
from .public import public_places


def _visible_or_404() -> None:
    if not settings.PLACES_VISIBLE:
        raise Http404


@require_safe
@open_to_search_engines
def emergency(request):
    _visible_or_404()
    now = timezone.localtime()
    return render(request, "places/emergency.html", {"places": public_places(now), "now": now})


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
        },
    )


@require_GET
def place_geojson(request):
    _visible_or_404()
    _chosen, places = _filtered(request, timezone.localtime())
    features = [place.as_geojson_feature() for place in places]
    return JsonResponse({"type": "FeatureCollection", "features": features})
