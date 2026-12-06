"""The public representation of a first-aid entry, in one language.

Pages only ever receive ``PublicEntry`` objects, never ``FirstAidEntry``
instances (the idea of reports/public.py and places/public.py). Each field
is copied explicitly: the editor's note and the words people type are not
among them. Visitors' pages load only published entries; the staff's view
(``staff_section``, ``staff_entry``) loads drafts too, marked ``is_draft``
and without a vet's date. An entry exists in a language only when that
language's name, line and "do" are filled.
"""

from dataclasses import dataclass
from datetime import date
from urllib.parse import urlsplit

from django.conf import settings
from django.utils.translation import gettext_lazy as _

from .models import LANGUAGES, FirstAidEntry, Kind, Urgency, lines
from .search import Document

# Columns a public query may load. editor_note is deliberately absent.
PUBLIC_FIELDS = (
    "slug",
    "kind",
    "animal",
    "urgency",
    "sources",
    "vet_read_on",
    "is_published",
    "updated_at",
    *(
        f"{field}_{language}"
        for language in LANGUAGES
        for field in ("name", "summary", "do", "dont", "how_fast", "tell_vet", "search_words")
    ),
)
# The order of the kinds on the list page.
KIND_ORDER = (Kind.POISON, Kind.EMERGENCY, Kind.FOUND_INJURED, Kind.PREVENTION)
# The chip in lists and under an entry's title: one or two words of one
# pattern, so the chips line up (the admin keeps the model's longer labels).
URGENCY_CHIP = {
    Urgency.VET_NOW: _("Vet now"),
    Urgency.VET_TODAY: _("Vet today"),
    Urgency.WATCH: _("Watch closely"),
}
# The sentence under an entry's title, where there is room for it.
URGENCY_ADVICE = {
    Urgency.VET_NOW: _("Go to a vet now."),
    Urgency.VET_TODAY: _("Call a vet today."),
    Urgency.WATCH: _("Watch your pet, and call a vet if anything changes."),
}


@dataclass(frozen=True)
class Source:
    url: str
    # The site's name as the address shows it: "pdsa.org.uk".
    host: str


def source(url: str) -> Source:
    host = urlsplit(url).hostname or url
    return Source(url=url, host=host.removeprefix("www."))


@dataclass(frozen=True)
class PublicEntry:
    slug: str
    kind: str
    kind_label: str
    animal: str
    animal_label: str
    urgency: str
    urgency_label: str
    urgency_advice: str
    name: str
    summary: str
    do: tuple[str, ...]
    dont: tuple[str, ...]
    how_fast: tuple[str, ...]
    tell_vet: tuple[str, ...]
    sources: tuple[Source, ...]
    # None for a draft: a page says "read by a vet" only for a published entry.
    vet_read_on: date | None
    # Shown only to staff, under the staff band.
    is_draft: bool


def to_public(entry: FirstAidEntry, language: str) -> PublicEntry:
    return PublicEntry(
        slug=entry.slug,
        kind=entry.kind,
        kind_label=str(entry.get_kind_display()),
        animal=entry.animal,
        animal_label=str(entry.get_animal_display()),
        urgency=entry.urgency,
        urgency_label=str(URGENCY_CHIP[entry.urgency]),
        urgency_advice=str(URGENCY_ADVICE[entry.urgency]),
        name=entry.text("name", language).strip(),
        summary=entry.text("summary", language).strip(),
        do=tuple(lines(entry.text("do", language))),
        dont=tuple(lines(entry.text("dont", language))),
        how_fast=tuple(lines(entry.text("how_fast", language))),
        tell_vet=tuple(lines(entry.text("tell_vet", language))),
        sources=tuple(source(url) for url in lines(entry.sources)),
        # An unpublished entry may carry a date, but no vet's reading is
        # claimed for anything visitors cannot see as published.
        vet_read_on=entry.vet_read_on if entry.is_published else None,
        is_draft=not entry.is_published,
    )


def to_document(entry: FirstAidEntry, language: str) -> Document:
    """What the search reads of the entry: its words people type included."""
    return Document(
        slug=entry.slug,
        name=entry.text("name", language),
        words=entry.text("search_words", language),
        summary=entry.text("summary", language),
        animal=entry.animal,
    )


def _every_entry():
    """Drafts included: for the staff's view only."""
    return FirstAidEntry.objects.only(*PUBLIC_FIELDS)


def _published():
    return _every_entry().filter(is_published=True)


def section_shown(language: str) -> bool:
    """Whether visitors have a first-aid section in ``language``, and so
    whether anything links to it: FIRST_AID_VISIBLE is on and at least one
    published entry exists in that language. No page is an empty shell
    (docs/DECISIONS.md, "No empty shell"); the views, the sitemap and the
    context processor ask this, never a template on its own."""
    if not settings.FIRST_AID_VISIBLE:
        return False
    return any(row.has_language(language) for row in _published())


@dataclass(frozen=True)
class Section:
    entries: list[PublicEntry]
    documents: list[Document]

    @property
    def has_drafts(self) -> bool:
        return any(entry.is_draft for entry in self.entries)


def _section(rows, language: str) -> Section:
    """The entries of ``rows`` that exist in ``language``, by kind, then name."""
    rows = [row for row in rows if row.has_language(language)]
    rows.sort(key=lambda row: (KIND_ORDER.index(row.kind), row.text("name", language).casefold()))
    return Section(
        entries=[to_public(row, language) for row in rows],
        documents=[to_document(row, language) for row in rows],
    )


def published_section(language: str) -> Section:
    """Every published entry that exists in ``language``."""
    return _section(_published(), language)


def staff_section(language: str) -> Section:
    """Every entry that exists in ``language``, drafts included."""
    return _section(_every_entry(), language)


def _entry(rows, slug: str, language: str) -> tuple[PublicEntry, bool] | None:
    row = rows.filter(slug=slug).first()
    if row is None or not row.has_language(language):
        return None
    other = next(code for code in LANGUAGES if code != language)
    return to_public(row, language), row.has_language(other)


def published_entry(slug: str, language: str) -> tuple[PublicEntry, bool] | None:
    """The published entry in ``language`` and whether it also exists in the
    other one; None when it is not published or not in this language."""
    return _entry(_published(), slug, language)


def staff_entry(slug: str, language: str) -> tuple[PublicEntry, bool] | None:
    """The same as ``published_entry``, drafts included."""
    return _entry(_every_entry(), slug, language)


def sitemap_items() -> list[tuple[str, tuple[str, ...], object]]:
    """(slug, the languages it exists in, when it last changed) per published entry."""
    return [
        (row.slug, tuple(code for code in LANGUAGES if row.has_language(code)), row.updated_at)
        for row in _published().order_by("slug")
    ]
