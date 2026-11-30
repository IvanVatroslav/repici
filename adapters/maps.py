"""Map adapter.

The browser draws maps with Leaflet (vendored under static/vendor/leaflet).
Tile source and attribution come from settings so the tile provider can be
swapped (OpenStreetMap's public tiles are fine for low traffic; a self-hosted
or commercial EU tile server can be configured later). No geocoding service
is used yet.
"""

from django.conf import settings


def map_config() -> dict:
    return {
        "tileUrl": settings.MAP_TILE_URL,
        "attribution": settings.MAP_TILE_ATTRIBUTION,
        "center": [settings.MAP_DEFAULT_LAT, settings.MAP_DEFAULT_LNG],
        "zoom": settings.MAP_DEFAULT_ZOOM,
        "maxZoom": settings.MAP_MAX_ZOOM,
    }
