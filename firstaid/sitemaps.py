"""The first-aid pages in /sitemap.xml: the list, and each published entry
in the languages it exists in. Nothing while FIRST_AID_VISIBLE is off."""

from django.conf import settings
from django.urls import reverse

from reports.sitemaps import _SiteUrlSitemap

from .public import sitemap_items


class FirstAidPages(_SiteUrlSitemap):
    def items(self):
        if not settings.FIRST_AID_VISIBLE:
            return []
        return [("", tuple(code for code, _name in settings.LANGUAGES), None), *sitemap_items()]

    def get_languages_for_item(self, item):
        return list(item[1])

    def location(self, item):
        slug = item[0]
        if not slug:
            return reverse("firstaid:list")
        return reverse("firstaid:detail", args=[slug])

    def lastmod(self, item):
        return item[2]
