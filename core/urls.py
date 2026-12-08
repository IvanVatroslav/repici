from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path, re_path
from django.views.static import serve

from core import search_engines
from firstaid.sitemaps import FirstAidPages, GuidePages
from reports import codes
from reports.sitemaps import SITEMAPS
from reports.views_public import short_code

# The admin's header and tab carry the site's name, not Django's.
admin.site.site_header = settings.SITE_NAME
admin.site.site_title = settings.SITE_NAME
# Without the models' sidebar a list has room for its columns on a desk
# (beside it and the filters the vets list had about 630 px and was cut);
# the breadcrumb's first link leads to the same list of models.
admin.site.enable_nav_sidebar = False

# Outside the /en/ prefix, so always Croatian.
urlpatterns = [
    path("robots.txt", search_engines.robots_txt, name="robots_txt"),
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": {**SITEMAPS, "first-aid": FirstAidPages, "guide": GuidePages}},
        name="sitemap",
    ),
    path("admin/", admin.site.urls),
    path("", include("operations.urls")),
]

# Croatian at the plain address, English under /en/ (core/languages.py).
urlpatterns += i18n_patterns(
    path("", include("reports.urls")),
    path("", include("messaging.urls")),
    path("", include("alerts.urls")),
    path("", include("flags.urls")),
    path("", include("places.urls")),
    path("", include("firstaid.urls")),
    # Last: a report's short address typed from an image or a poster, "/QD7JM8".
    # No fixed page address can match it (reports/tests/test_codes.py).
    re_path(rf"^(?P<code>{codes.CODE_PATTERN})/?$", short_code, name="short_code"),
    prefix_default_language=False,
)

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
