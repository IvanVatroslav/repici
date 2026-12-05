from django.conf import settings
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path, re_path
from django.views.static import serve

from core import search_engines
from reports import codes
from reports.sitemaps import SITEMAPS
from reports.views_public import short_code

urlpatterns = [
    path("robots.txt", search_engines.robots_txt, name="robots_txt"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="sitemap"),
    path("admin/", admin.site.urls),
    path("", include("reports.urls")),
    path("", include("messaging.urls")),
    path("", include("alerts.urls")),
    path("", include("flags.urls")),
    path("", include("places.urls")),
    path("", include("operations.urls")),
    # Last: a report's short address typed from an image or a poster, "/QD7JM8".
    # No fixed page address can match it (reports/tests/test_codes.py).
    re_path(rf"^(?P<code>{codes.CODE_PATTERN})/?$", short_code, name="short_code"),
]

if settings.SERVE_MEDIA:
    media_prefix = settings.MEDIA_URL.lstrip("/")
    # Public report photos only: message photos are in a storage of their own,
    # outside MEDIA_ROOT, served only by messaging.views.message_photo.
    urlpatterns += [
        re_path(
            rf"^{media_prefix}(?P<path>.*)$",
            serve,
            {"document_root": settings.MEDIA_ROOT},
        ),
    ]
