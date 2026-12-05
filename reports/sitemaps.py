"""/sitemap.xml: the pages search engines may index (core/search_engines.py).

Each page is listed in Croatian and in English. Built only from the
list's own public query and public columns: the report's public id and
when it last changed. Addresses come from SITE_URL, never from the
request's Host header.
"""

from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from places.public import places_shown

from .public import public_queryset
from .views_post import TYPE_SLUGS


class _SiteUrlSitemap(Sitemap):
    # Every page in Croatian and under /en/, each naming the other as its
    # alternate and the Croatian address as x-default (core/languages.py).
    i18n = True
    alternates = True
    x_default = True

    def get_protocol(self, protocol=None):
        return urlsplit(settings.SITE_URL).scheme

    def get_domain(self, site=None):
        parts = urlsplit(settings.SITE_URL)
        return parts.netloc + parts.path


def static_page_names() -> list[tuple[str, tuple]]:
    """The fixed pages open to search engines, as (url name, arguments)."""
    names = [
        ("reports:home", ()),
        ("reports:list", ()),
        ("reports:map", ()),
        *[("reports:create", (slug,)) for slug in TYPE_SLUGS],
        ("alerts:signup", ()),
        ("reports:about", ()),
        ("reports:privacy", ()),
    ]
    if settings.SUPPORT_PAGE_VISIBLE:
        names.append(("reports:support", ()))
    if places_shown():
        names += [("places:emergency", ()), ("places:list", ())]
    return names


class StaticPages(_SiteUrlSitemap):
    def items(self):
        return static_page_names()

    def location(self, item):
        name, args = item
        return reverse(name, args=args)


class ActiveReports(_SiteUrlSitemap):
    """Active reports only: a resolved or expired report's page says noindex."""

    def items(self):
        return list(
            public_queryset()
            .currently_active()
            .prefetch_related(None)
            .order_by("-updated_at", "-id")
            .values_list("public_id", "updated_at")
        )

    def location(self, item):
        return reverse("reports:detail", args=[item[0]])

    def lastmod(self, item):
        return item[1]


SITEMAPS = {"pages": StaticPages, "reports": ActiveReports}
