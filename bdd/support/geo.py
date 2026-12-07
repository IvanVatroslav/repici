"""Distances, and where the public map data puts a report."""

import math

from . import web

EARTH_RADIUS_M = 6_371_000


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance in metres between two (lat, lng) points."""
    lat1, lng1 = map(math.radians, a)
    lat2, lng2 = map(math.radians, b)
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def public_point(base_url: str, public_id: str) -> tuple[float, float]:
    """The (lat, lng) the public map data gives for a report."""
    data = web.get(base_url + "/oglasi/karta.geojson?scope=all").json()
    for feature in data["features"]:
        if feature["properties"]["id"] == public_id:
            lng, lat = feature["geometry"]["coordinates"]
            return lat, lng
    raise AssertionError(f"The report {public_id} is not in the map data")


METRES_PER_DEGREE = 2 * math.pi * EARTH_RADIUS_M / 360


def moved(point: tuple[float, float], north_m: float, east_m: float) -> tuple[float, float]:
    """The point ``north_m`` metres north and ``east_m`` metres east of ``point``
    (a flat approximation, good to well under a metre at these distances)."""
    lat, lng = point
    return (
        lat + north_m / METRES_PER_DEGREE,
        lng + east_m / (METRES_PER_DEGREE * math.cos(math.radians(lat))),
    )


def beyond(start: tuple[float, float], through: tuple[float, float], metres: float):
    """The point ``metres`` past ``through`` on the line from ``start`` through it."""
    north = (through[0] - start[0]) * METRES_PER_DEGREE
    east = (through[1] - start[1]) * METRES_PER_DEGREE * math.cos(math.radians(start[0]))
    length = math.hypot(north, east)
    return moved(through, north / length * metres, east / length * metres)
