"""The first-aid list and the food guide's list, with their one search, and one entry of each.

Public and read-only. They work only with firstaid.public's PublicEntry and
PublicGuideEntry objects; do not pass model instances to templates. Each
part answers 404 while it is not shown in the page's language
(public.section_shown, public.guide_shown): until FIRST_AID_VISIBLE is on,
and while nothing of that part is published in the language, because a
page with nothing on it is never shown. Nothing typed into the search is
stored: the phrase lives only in the address (docs/ARCHITECTURE.md, "First aid").

The search on either list answers from both parts, each result marked by
its chip (an urgency or a verdict; a prevention entry has none).

Staff (the admin's view permission on entries) see both lists and every
entry whatever FIRST_AID_VISIBLE says, drafts included, under the staff
band; those pages are never cached, never indexed and never in the sitemap.
"""

from dataclasses import dataclass
from urllib.parse import urlencode

from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import translation
from django.utils.cache import add_never_cache_headers
from django.views.decorators.http import require_safe

from core.languages import leave_out_twin
from core.search_engines import mark_indexable
from places.filters import TILE_SHOWN

from .models import LANGUAGES, Animal, Kind
from .public import (
    KIND_ORDER,
    VERDICT_CHIP,
    VERDICT_ORDER,
    Section,
    aid_links,
    first_aid_entry,
    first_aid_section,
    guide_entry,
    guide_links,
    guide_section,
    guide_shown,
    section_shown,
)
from .search import MAX_QUERY_LENGTH, rank

QUERY_PARAMETER = "q"
ANIMAL_PARAMETER = "zivotinja"
# The guide's filter: the address's value and the animal it keeps.
ANIMAL_FILTERS = {"macka": Animal.CAT, "pas": Animal.DOG}
STAFF_PERMISSIONS = ("firstaid.view_firstaidentry", "firstaid.view_guideentry")


def _is_staff(request) -> bool:
    """Whether the browser is signed in to the admin with access to entries.
    Asked only of a browser that sends a session cookie, so a visitor's page
    never loads a session (and never varies on Cookie)."""
    if settings.SESSION_COOKIE_NAME not in request.COOKIES:
        return False
    return request.user.has_perms(STAFF_PERMISSIONS)


def _other(language: str) -> str:
    return next(code for code in LANGUAGES if code != language)


def _staff_band(*, has_draft: bool, is_shown: bool) -> dict | None:
    """What the staff band says, or None when the page is what visitors see."""
    if not has_draft and is_shown:
        return None
    return {"has_draft": has_draft, "is_switched_off": not is_shown}


def _staff_response(response):
    # A draft is never kept by a cache, and never opened to search engines.
    add_never_cache_headers(response)
    return response


def _groups(entries, order, labels, attribute: str) -> list[dict]:
    """The entries under their kinds or verdicts, in the list's order; empty groups left out."""
    groups = []
    for key in order:
        members = [entry for entry in entries if getattr(entry, attribute) == key]
        if members:
            groups.append({"key": key, "label": labels[key], "entries": members})
    return groups


@dataclass(frozen=True)
class _Lists:
    """Both parts as the request may see them."""

    first_aid: Section
    guide: Section
    is_staff: bool


def _lists(request, language: str) -> _Lists:
    is_staff = _is_staff(request)
    return _Lists(
        first_aid=first_aid_section(language, staff=is_staff),
        guide=guide_section(language, staff=is_staff),
        is_staff=is_staff,
    )


def _keeps_animal(entry, animal: str | None) -> bool:
    return animal is None or entry.animal in (animal, Animal.BOTH)


def _found(query: str, lists: _Lists, animal: str | None) -> list:
    """What the phrase finds in both parts, best first."""
    if not query:
        return []
    by_key = {
        (entry.section, entry.slug): entry
        for entry in [*lists.first_aid.entries, *lists.guide.entries]
    }
    found = [
        by_key[key] for key in rank(query, [*lists.first_aid.documents, *lists.guide.documents])
    ]
    return [entry for entry in found if _keeps_animal(entry, animal)]


def _query(request) -> str:
    return request.GET.get(QUERY_PARAMETER, "").strip()[:MAX_QUERY_LENGTH]


def _respond(request, template: str, context: dict, *, is_staff_view: bool):
    response = render(request, template, context)
    if is_staff_view:
        return _staff_response(response)
    return mark_indexable(request, response)


@require_safe
def entry_list(request):
    """The first-aid list, and the search when the address has ?q= (which
    search engines do not index, core/search_engines.py)."""
    language = translation.get_language()
    is_shown = section_shown(language)
    lists = _lists(request, language)
    if not lists.is_staff and not is_shown:
        raise Http404
    if not lists.is_staff and not section_shown(_other(language)):
        # No list in the other language to offer (core/languages.py).
        leave_out_twin(request)
    query = _query(request)
    has_drafts = lists.first_aid.has_drafts or lists.guide.has_drafts
    context = {
        "query": query,
        "query_max_length": MAX_QUERY_LENGTH,
        # How many vets the tile (firstaid/_vet_first.html) shows.
        "tile_shown": TILE_SHOWN,
        "found": _found(query, lists, None),
        "whole_list_url": reverse("firstaid:list"),
        "groups": _groups(lists.first_aid.entries, KIND_ORDER, dict(Kind.choices), "kind"),
        "has_entries": bool(lists.first_aid.entries),
        "has_guide": bool(lists.guide.entries),
        "staff_band": _staff_band(has_draft=has_drafts, is_shown=is_shown)
        if lists.is_staff
        else None,
    }
    return _respond(request, "firstaid/list.html", context, is_staff_view=lists.is_staff)


@require_safe
def entry_detail(request, slug):
    language = translation.get_language()
    is_shown = section_shown(language)
    answer = first_aid_entry(slug, language, staff=False) if is_shown else None
    is_staff_view = answer is None and _is_staff(request)
    if is_staff_view:
        answer = first_aid_entry(slug, language, staff=True)
    if answer is None:
        raise Http404
    entry, has_twin = answer
    if not has_twin:
        # No address in the other language to offer (core/languages.py).
        leave_out_twin(request)
    context = {
        "entry": entry,
        "tile_shown": TILE_SHOWN,
        # A published entry's page is the visitors' page, for staff too: it
        # links only published guide entries.
        "guide_links": guide_links(entry.slug, language, staff=is_staff_view),
        "staff_band": _staff_band(has_draft=entry.is_draft, is_shown=is_shown)
        if is_staff_view
        else None,
    }
    return _respond(request, "firstaid/entry.html", context, is_staff_view=is_staff_view)


def _guide_list_url(animal_slug: str) -> str:
    address = reverse("firstaid:guide_list")
    if not animal_slug:
        return address
    return f"{address}?{urlencode({ANIMAL_PARAMETER: animal_slug})}"


@require_safe
def guide_list(request):
    """The food guide's list by verdict, filtered by animal, with the same search."""
    language = translation.get_language()
    is_shown = guide_shown(language)
    lists = _lists(request, language)
    if not lists.is_staff and not is_shown:
        raise Http404
    if not lists.is_staff and not guide_shown(_other(language)):
        leave_out_twin(request)
    animal_slug = request.GET.get(ANIMAL_PARAMETER, "")
    animal = ANIMAL_FILTERS.get(animal_slug)
    if animal is None:
        animal_slug = ""
    query = _query(request)
    entries = [entry for entry in lists.guide.entries if _keeps_animal(entry, animal)]
    has_drafts = lists.first_aid.has_drafts or lists.guide.has_drafts
    context = {
        "query": query,
        "query_max_length": MAX_QUERY_LENGTH,
        "found": _found(query, lists, animal),
        # The list as it was before the search: the chosen animal stays.
        "whole_list_url": _guide_list_url(animal_slug),
        "animal_parameter": ANIMAL_PARAMETER,
        "animal_slug": animal_slug,
        "animal_choices": [("macka", Animal.CAT.label), ("pas", Animal.DOG.label)],
        "groups": _groups(entries, VERDICT_ORDER, VERDICT_CHIP, "verdict"),
        "has_entries": bool(entries),
        "has_first_aid": bool(lists.first_aid.entries),
        "staff_band": _staff_band(has_draft=has_drafts, is_shown=is_shown)
        if lists.is_staff
        else None,
    }
    return _respond(request, "firstaid/guide_list.html", context, is_staff_view=lists.is_staff)


@require_safe
def guide_detail(request, slug):
    language = translation.get_language()
    is_shown = guide_shown(language)
    answer = guide_entry(slug, language, staff=False) if is_shown else None
    is_staff_view = answer is None and _is_staff(request)
    if is_staff_view:
        answer = guide_entry(slug, language, staff=True)
    if answer is None:
        raise Http404
    entry, has_twin = answer
    if not has_twin:
        leave_out_twin(request)
    context = {
        "entry": entry,
        "aid_links": aid_links(entry.see_also, language, staff=is_staff_view),
        "staff_band": _staff_band(has_draft=entry.is_draft, is_shown=is_shown)
        if is_staff_view
        else None,
    }
    return _respond(request, "firstaid/guide_entry.html", context, is_staff_view=is_staff_view)
