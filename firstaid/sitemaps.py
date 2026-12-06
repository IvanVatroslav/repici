"""The first-aid pages in /sitemap.xml: the list in each language where it
is shown, and each published entry in the languages it exists in. Nothing
while no language has the section (public.section_shown); never a draft."""

from django.conf import settings
from django.urls import reverse

from reports.sitemaps import _SiteUrlSitemap

from .public import section_shown, sitemap_items


class FirstAidPages(_SiteUrlSitemap):
    def items(self):
        shown = tuple(code for code, _name in settings.LANGUAGES if section_shown(code))
        if not shown:
            return []
        return [("", shown, None), *sitemap_items()]

    def get_languages_for_item(self, item):
        return list(item[1])

    def location(self, item):
        slug = item[0]
        if not slug:
            return reverse("firstaid:list")
        return reverse("firstaid:detail", args=[slug])

    def lastmod(self, item):
        return item[2]
