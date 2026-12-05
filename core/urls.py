from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from reports import codes
from reports.views_public import short_code

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("reports.urls")),
    path("", include("messaging.urls")),
    path("", include("alerts.urls")),
    path("", include("flags.urls")),
    path("", include("places.urls")),
    # Last: a report's short address typed from an image or a poster, "/QD7JM8".
    # No fixed page address can match it (reports/tests/test_codes.py).
    re_path(rf"^(?P<code>{codes.CODE_PATTERN})/?$", short_code, name="short_code"),
]

if settings.SERVE_MEDIA:
    media_prefix = settings.MEDIA_URL.lstrip("/")
    # Not "private/": message photos are served only by messaging.views.message_photo.
    urlpatterns += [
        re_path(
            rf"^{media_prefix}(?!private/)(?P<path>.*)$",
            serve,
            {"document_root": settings.MEDIA_ROOT},
        ),
    ]
