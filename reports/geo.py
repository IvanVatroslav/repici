"""Location helpers. The exact pin is private; only a grid-snapped point is public."""

import math

from django.conf import settings
from django.contrib.gis.geos import Point

METERS_PER_DEGREE_LAT = 111_320.0
METRES_PER_KM = 1000
# The spatial reference of every stored point: WGS 84 latitude and longitude.
WGS84_SRID = 4326
# The largest latitude and longitude in degrees, north or south, east or west.
LATITUDE_LIMIT = 90
LONGITUDE_LIMIT = 180
# Decimal places a coordinate is rounded to (about 11 cm).
COORDINATE_DECIMALS = 6
# A grid cell's centre is half a step past its lower edge.
CELL_CENTRE = 0.5
ZAGREB_BOUNDS = (45.6, 15.7, 46.0, 16.3)  # rough box, used only for UI hints


def make_point(lat: float, lng: float) -> Point:
    """A WGS 84 point. PostGIS and GEOS take (x, y), which is (longitude, latitude)."""
    return Point(float(lng), float(lat), srid=WGS84_SRID)


def snap_to_grid(lat: float, lng: float, meters: int | None = None) -> tuple[float, float]:
    """Snap a coordinate to the centre of a grid cell of about ``meters``.

    Latitude rows are ``meters`` tall. Within a row, the longitude step is
    computed at the row's centre latitude so cells stay roughly square. The
    result depends only on the cell, so nearby pins in the same cell produce
    the same public point and the exact pin cannot be recovered from it.
    """
    meters = meters or settings.PUBLIC_GRID_METERS
    lat_step = meters / METERS_PER_DEGREE_LAT
    # floor() and the cell's centre, not round() to the nearest line: rounding
    # would publish a pin that sits on a grid line unchanged, and int() would
    # make the cells that touch the equator or Greenwich twice as large.
    row = math.floor(lat / lat_step)
    snapped_lat = (row + CELL_CENTRE) * lat_step
    lng_step = meters / (METERS_PER_DEGREE_LAT * math.cos(math.radians(snapped_lat)))
    col = math.floor(lng / lng_step)
    snapped_lng = (col + CELL_CENTRE) * lng_step
    return round(snapped_lat, COORDINATE_DECIMALS), round(snapped_lng, COORDINATE_DECIMALS)


def public_point_for(point: Point) -> Point:
    """What is stored as ``Report.public_location``, the point public pages are built from."""
    lat, lng = snap_to_grid(point.y, point.x)
    return make_point(lat, lng)
