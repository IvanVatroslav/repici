"""The first-aid list with its search, and one entry.

Public and read-only. They work only with firstaid.public.PublicEntry
objects; do not pass FirstAidEntry instances to templates. Every view
answers 404 while public.section_shown() is false for the page's language:
until FIRST_AID_VISIBLE is on and while no entry is published in it, because
a page with nothing on it is never shown. Nothing typed into the search is
stored: the phrase lives only in the address (docs/ARCHITECTURE.md, "First aid").

Staff (the admin's view permission on entries) see the list and every entry
whatever FIRST_AID_VISIBLE says, drafts included, under the staff band; those
pages are never cached, never indexed and never in the sitemap.
"""

from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.utils import translation
from django.utils.cache import add_never_cache_headers
from django.views.decorators.http import require_safe

from core.languages import leave_out_twin
from core.search_engines import mark_indexable

from .models import LANGUAGES, Kind
from .public import (
    KIND_ORDER,
    published_entry,
    published_section,
    section_shown,
    staff_entry,
    staff_section,
)
from .search import MAX_QUERY_LENGTH, rank

QUERY_PARAMETER = "q"
STAFF_PERMISSION = "firstaid.view_firstaidentry"


def _is_staff(request) -> bool:
    """Whether the browser is signed in to the admin with access to entries.
    Asked only of a browser that sends a session cookie, so a visitor's page
    never loads a session (and never varies on Cookie)."""
    if settings.SESSION_COOKIE_NAME not in request.COOKIES:
        return False
    return request.user.has_perm(STAFF_PERMISSION)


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


def _groups(entries) -> list[dict]:
    """The entries under their kinds, in the list's order; empty kinds left out."""
    labels = dict(Kind.choices)
    groups = []
    for kind in KIND_ORDER:
        members = [entry for entry in entries if entry.kind == kind]
        if members:
            groups.append({"kind": kind, "label": labels[kind], "entries": members})
    return groups


@require_safe
def entry_list(request):
    """The list, and the search when the address has ?q= (which search
    engines do not index, core/search_engines.py)."""
    language = translation.get_language()
    is_shown = section_shown(language)
    is_staff = _is_staff(request)
    if is_staff:
        section = staff_section(language)
    elif is_shown:
        section = published_section(language)
        if not section_shown(_other(language)):
            # No list in the other language to offer (core/languages.py).
            leave_out_twin(request)
    else:
        raise Http404
    query = request.GET.get(QUERY_PARAMETER, "").strip()[:MAX_QUERY_LENGTH]
    found = []
    if query:
        by_slug = {entry.slug: entry for entry in section.entries}
        found = [by_slug[slug] for slug in rank(query, section.documents)]
    staff_band = _staff_band(has_draft=section.has_drafts, is_shown=is_shown) if is_staff else None
    response = render(
        request,
        "firstaid/list.html",
        {
            "query": query,
            "found": found,
            "groups": _groups(section.entries),
            "has_entries": bool(section.entries),
            "staff_band": staff_band,
        },
    )
    if is_staff:
        return _staff_response(response)
    return mark_indexable(request, response)


@require_safe
def entry_detail(request, slug):
    language = translation.get_language()
    is_shown = section_shown(language)
    answer = published_entry(slug, language) if is_shown else None
    is_staff_view = answer is None and _is_staff(request)
    if is_staff_view:
        answer = staff_entry(slug, language)
    if answer is None:
        raise Http404
    entry, has_twin = answer
    if not has_twin:
        # No address in the other language to offer (core/languages.py).
        leave_out_twin(request)
    staff_band = _staff_band(has_draft=entry.is_draft, is_shown=is_shown) if is_staff_view else None
    response = render(request, "firstaid/entry.html", {"entry": entry, "staff_band": staff_band})
    if is_staff_view:
        return _staff_response(response)
    return mark_indexable(request, response)
