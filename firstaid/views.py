"""The first-aid list with its search, and one entry.

Public and read-only. They work only with firstaid.public.PublicEntry
objects; do not pass FirstAidEntry instances to templates. Every view
answers 404 while public.section_shown() is false for the page's language:
until FIRST_AID_VISIBLE is on and while no entry is published in it, because
a page with nothing on it is never shown. Nothing typed into the search is
stored: the phrase lives only in the address (docs/ARCHITECTURE.md, "First aid").
"""

from django.http import Http404
from django.shortcuts import render
from django.utils import translation
from django.views.decorators.http import require_safe

from core.languages import leave_out_twin
from core.search_engines import open_to_search_engines

from .models import LANGUAGES, Kind
from .public import KIND_ORDER, published_entry, published_section, section_shown
from .search import MAX_QUERY_LENGTH, rank

QUERY_PARAMETER = "q"


def _visible_or_404(language: str) -> None:
    if not section_shown(language):
        raise Http404


def _other(language: str) -> str:
    return next(code for code in LANGUAGES if code != language)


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
@open_to_search_engines
def entry_list(request):
    """The list, and the search when the address has ?q= (which search
    engines do not index, core/search_engines.py)."""
    language = translation.get_language()
    _visible_or_404(language)
    if not section_shown(_other(language)):
        # No list in the other language to offer (core/languages.py).
        leave_out_twin(request)
    section = published_section(language)
    query = request.GET.get(QUERY_PARAMETER, "").strip()[:MAX_QUERY_LENGTH]
    found = []
    if query:
        by_slug = {entry.slug: entry for entry in section.entries}
        found = [by_slug[slug] for slug in rank(query, section.documents)]
    return render(
        request,
        "firstaid/list.html",
        {
            "query": query,
            "found": found,
            "groups": _groups(section.entries),
            "has_entries": bool(section.entries),
        },
    )


@require_safe
@open_to_search_engines
def entry_detail(request, slug):
    language = translation.get_language()
    _visible_or_404(language)
    answer = published_entry(slug, language)
    if answer is None:
        raise Http404
    entry, has_twin = answer
    if not has_twin:
        # No address in the other language to offer (core/languages.py).
        leave_out_twin(request)
    return render(request, "firstaid/entry.html", {"entry": entry})
