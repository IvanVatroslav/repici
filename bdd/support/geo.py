"""Distances, and where the public map data puts a report."""

import math

from . import web


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance in metres between two (lat, lng) points."""
    lat1, lng1 = map(math.radians, a)
    lat2, lng2 = map(math.radians, b)
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def public_point(base_url: str, public_id: str) -> tuple[float, float]:
    """The (lat, lng) the public map data gives for a report."""
    data = web.get(base_url + "/oglasi/karta.geojson?scope=all").json()
    for feature in data["features"]:
        if feature["properties"]["id"] == public_id:
            lng, lat = feature["geometry"]["coordinates"]
            return lat, lng
    raise AssertionError(f"The report {public_id} is not in the map data")
