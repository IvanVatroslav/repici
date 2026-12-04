from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("reports.urls")),
    path("", include("messaging.urls")),
    path("", include("alerts.urls")),
    path("", include("flags.urls")),
    path("", include("places.urls")),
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
