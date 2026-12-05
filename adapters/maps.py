"""Map adapter.

The browser draws maps with Leaflet (vendored under static/vendor/leaflet).
Tile source and attribution come from settings so the tile provider can be
swapped (OpenStreetMap's public tiles are fine for low traffic; a self-hosted
or commercial EU tile server can be configured later). No geocoding service
is used yet.
"""

from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.translation import gettext


def map_config() -> dict:
    """What static/js/map-base.js needs to draw a map, the words of Leaflet's
    own controls in the visitor's language included."""
    return {
        "tileUrl": settings.MAP_TILE_URL,
        "attribution": settings.MAP_TILE_ATTRIBUTION,
        "center": [settings.MAP_DEFAULT_LAT, settings.MAP_DEFAULT_LNG],
        "zoom": settings.MAP_DEFAULT_ZOOM,
        "maxZoom": settings.MAP_MAX_ZOOM,
        "labels": {
            "zoomIn": gettext("Zoom in"),
            "zoomOut": gettext("Zoom out"),
            "close": gettext("Close"),
        },
    }


def tile_source(tile_url: str) -> str:
    """The tile server as a Content-Security-Policy source ("https://host").

    A Leaflet "{s}" subdomain placeholder becomes a wildcard. Takes the
    address as an argument because the settings module calls it while loading.
    """
    parts = urlsplit(tile_url)
    host = parts.netloc.replace("{s}", "*")
    if parts.scheme not in ("https", "http") or not host or "{" in host:
        raise ImproperlyConfigured(
            f"MAP_TILE_URL must be an http(s) address with a host, got {tile_url!r}"
        )
    return f"{parts.scheme}://{host}"
