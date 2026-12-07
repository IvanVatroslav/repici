"""The first-aid and food guide pages in /sitemap.xml: each list in each
language where it is shown, and each published entry in the languages it
exists in. Nothing while no language has the part (public.section_shown,
public.guide_shown); never a draft."""

from django.conf import settings
from django.urls import reverse

from reports.sitemaps import _SiteUrlSitemap

from .models import FirstAidEntry, GuideEntry
from .public import guide_shown, section_shown, sitemap_items


class _CuratedPages(_SiteUrlSitemap):
    # Set by each part: its model, its two url names and whether it is shown.
    model: type
    list_name: str
    detail_name: str
    is_shown: staticmethod

    def items(self):
        shown = tuple(code for code, _name in settings.LANGUAGES if self.is_shown(code))
        if not shown:
            return []
        return [("", shown, None), *sitemap_items(self.model)]

    def get_languages_for_item(self, item):
        return list(item[1])

    def location(self, item):
        slug = item[0]
        if not slug:
            return reverse(self.list_name)
        return reverse(self.detail_name, args=[slug])

    def lastmod(self, item):
        _slug, _languages, changed = item
        return changed


class FirstAidPages(_CuratedPages):
    model = FirstAidEntry
    list_name = "firstaid:list"
    detail_name = "firstaid:detail"
    is_shown = staticmethod(section_shown)


class GuidePages(_CuratedPages):
    model = GuideEntry
    list_name = "firstaid:guide_list"
    detail_name = "firstaid:guide_detail"
    is_shown = staticmethod(guide_shown)
