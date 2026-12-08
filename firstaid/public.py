"""The public representation of first-aid and guide entries, in one language.

Pages only ever receive ``PublicEntry`` and ``PublicGuideEntry`` objects,
never model instances (the idea of reports/public.py and places/public.py).
Each field is copied explicitly: the editor's note, the claims used for
checking and the words people type are not among them. Visitors' pages
load only published entries; the staff's view (``staff=True``) loads
drafts too, marked ``is_draft`` and with no reading claimed. An entry
exists in a language only when that language's required texts are filled.

How a published entry is known (``Reading``) is the one thing a page says
about its checking: "read by a vet" only with a vet's date, otherwise
"put together from the sources", and nothing at all for a draft.
"""

import unicodedata
from dataclasses import dataclass
from datetime import date
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from .models import (
    GUIDE_TEXT_FIELDS,
    LANGUAGES,
    TEXT_FIELDS,
    CuratedText,
    FirstAidEntry,
    GuideEntry,
    Kind,
    Urgency,
    Verdict,
    lines,
)
from .search import AID, GUIDE, Document

# Columns a public query may load. editor_note and claims are deliberately absent.
REVIEW_COLUMNS = ("slug", "animal", "sources", "vet_read_on", "is_published", "updated_at")
PUBLIC_FIELDS = (
    *REVIEW_COLUMNS,
    "kind",
    "urgency",
    *(f"{field}_{language}" for language in LANGUAGES for field in TEXT_FIELDS),
)
GUIDE_PUBLIC_FIELDS = (
    *REVIEW_COLUMNS,
    "verdict",
    "see_also",
    *(f"{field}_{language}" for language in LANGUAGES for field in GUIDE_TEXT_FIELDS),
)
# The order of the kinds on the first-aid list, and of the verdicts on the guide's.
KIND_ORDER = (Kind.POISON, Kind.EMERGENCY, Kind.FOUND_INJURED, Kind.PREVENTION)
VERDICT_ORDER = (Verdict.NEVER, Verdict.CAREFUL, Verdict.FINE)
# The chip in lists and under an entry's title: one or two words of one
# pattern, so the chips line up (the admin keeps the model's longer labels).
# A prevention entry has none: it says what to do before anything has
# happened, so no urgency is true of it.
URGENCY_CHIP = {
    Urgency.VET_NOW: _("Vet now"),
    Urgency.VET_TODAY: _("Vet today"),
    Urgency.WATCH: _("Watch closely"),
}
VERDICT_CHIP = {
    Verdict.NEVER: _("Not safe"),
    Verdict.CAREFUL: _("Careful"),
    Verdict.FINE: _("Safe"),
}
# No source records its language: a host under .hr is taken as Croatian.
CROATIAN_HOST_SUFFIX = ".hr"
CROATIAN = "hr"
# Names sort as a reader of the page's language expects. Croatian has its
# own alphabet: č and ć after c, dž and đ after d, lj after l, nj after n,
# š after s, ž after z (q, w, x and y come in with foreign names). No
# library installed here collates Croatian, and locale.strxfrm depends on
# the machine's locales, so the order is written out.
CROATIAN_ALPHABET = (
    *("a", "b", "c", "č", "ć", "d", "dž", "đ", "e", "f", "g", "h", "i", "j", "k", "l"),
    *("lj", "m", "n", "nj", "o", "p", "q", "r", "s", "š", "t", "u", "v", "w", "x", "y", "z", "ž"),
)
CROATIAN_LETTER_RANK = {letter: rank for rank, letter in enumerate(CROATIAN_ALPHABET)}
CROATIAN_DIGRAPHS = frozenset(letter for letter in CROATIAN_ALPHABET if len(letter) > 1)
DIGRAPH_LENGTH = 2
# Spaces, digits and punctuation sort before every letter.
OTHER_CHARACTER = 0
LETTER = 1
# An English name sorts by what follows its article: "A cat ..." under C.
ENGLISH_ARTICLES = ("a ", "an ", "the ")
# The sentence under an entry's title, where there is room for it.
URGENCY_ADVICE = {
    Urgency.VET_NOW: _("Go to a vet now."),
    Urgency.VET_TODAY: _("Call a vet today."),
    Urgency.WATCH: _("Watch your pet, and call a vet if anything changes."),
}


@dataclass(frozen=True)
class Source:
    url: str
    # The address shortened to the site and its page's last part,
    # "pdsa.org.uk/…/first-aid-for-burns", so two pages of one site differ.
    # Taken from the address alone: no title is shown that nobody checked.
    label: str
    # Written as lang= on the link; None when unknown.
    language: str | None


def source(url: str) -> Source:
    parts = urlsplit(url)
    host = (parts.hostname or url).removeprefix("www.")
    language = CROATIAN if host.endswith(CROATIAN_HOST_SUFFIX) else None
    segments = [unquote(segment) for segment in parts.path.split("/") if segment]
    if not segments:
        return Source(url=url, label=host, language=language)
    gap = "/…/" if len(segments) > 1 else "/"
    return Source(url=url, label=f"{host}{gap}{segments[-1]}", language=language)


def _croatian_letters(folded: str) -> list[str]:
    """The letters of a folded name, "lj", "nj" and "dž" as one each."""
    # shortcut: a d and a ž that are two letters ("nadživjeti") sort as dž,
    # add a word list of such words when an entry's name has one.
    letters = []
    position = 0
    while position < len(folded):
        pair = folded[position : position + DIGRAPH_LENGTH]
        letter = pair if pair in CROATIAN_DIGRAPHS else folded[position]
        letters.append(letter)
        position += len(letter)
    return letters


def _croatian_rank(letter: str) -> tuple[int, int]:
    # A foreign letter with a mark ("é") sorts as its base letter.
    base = letter if letter in CROATIAN_LETTER_RANK else unicodedata.normalize("NFKD", letter)[0]
    if base in CROATIAN_LETTER_RANK:
        return (LETTER, CROATIAN_LETTER_RANK[base])
    return (OTHER_CHARACTER, ord(letter))


def name_order(name: str, language: str) -> tuple:
    """The key that sorts names in ``language``: by the Croatian alphabet in
    Croatian, plainly in English with a leading article left out; case never counts."""
    folded = unicodedata.normalize("NFC", name.strip().casefold())
    if language == CROATIAN:
        return tuple(_croatian_rank(letter) for letter in _croatian_letters(folded))
    article = next((article for article in ENGLISH_ARTICLES if folded.startswith(article)), "")
    return tuple((OTHER_CHARACTER, ord(char)) for char in folded.removeprefix(article))


@dataclass(frozen=True)
class Reading:
    """How a page may say the entry is known. Both false for a draft."""

    # The day a vet read it, for a published entry a vet read.
    vet_read_on: date | None
    # Published as compared with its sources, and no vet has read it.
    is_from_sources: bool


def reading(entry: CuratedText) -> Reading:
    # An unpublished entry may carry dates, but nothing is claimed for
    # anything visitors cannot see as published.
    if not entry.is_published:
        return Reading(vet_read_on=None, is_from_sources=False)
    return Reading(vet_read_on=entry.vet_read_on, is_from_sources=entry.vet_read_on is None)


@dataclass(frozen=True)
class PublicEntry:
    slug: str
    kind: str
    kind_label: str
    animal: str
    animal_label: str
    urgency: str
    # None for a prevention entry, which shows no urgency.
    urgency_label: str | None
    urgency_advice: str | None
    name: str
    summary: str
    do: tuple[str, ...]
    dont: tuple[str, ...]
    how_fast: tuple[str, ...]
    tell_vet: tuple[str, ...]
    sources: tuple[Source, ...]
    reading: Reading
    # Shown only to staff, under the staff band.
    is_draft: bool

    section = AID

    @property
    def url(self) -> str:
        return reverse("firstaid:detail", args=[self.slug])

    @property
    def chip_label(self) -> str | None:
        return self.urgency_label

    @property
    def chip_class(self) -> str:
        return f"aid-urgency aid-urgency-{self.urgency}"


@dataclass(frozen=True)
class PublicGuideEntry:
    slug: str
    animal: str
    animal_label: str
    verdict: str
    verdict_label: str
    name: str
    summary: str
    why: tuple[str, ...]
    instead: tuple[str, ...]
    if_eaten: tuple[str, ...]
    # First-aid addresses; a page links only those it may show (``aid_links``).
    see_also: tuple[str, ...]
    sources: tuple[Source, ...]
    reading: Reading
    is_draft: bool

    section = GUIDE

    @property
    def url(self) -> str:
        return reverse("firstaid:guide_detail", args=[self.slug])

    @property
    def chip_label(self) -> str:
        return self.verdict_label

    @property
    def chip_class(self) -> str:
        return f"aid-verdict aid-verdict-{self.verdict}"


def to_public(entry: FirstAidEntry, language: str) -> PublicEntry:
    has_urgency = entry.kind != Kind.PREVENTION
    return PublicEntry(
        slug=entry.slug,
        kind=entry.kind,
        kind_label=str(entry.get_kind_display()),
        animal=entry.animal,
        animal_label=str(entry.get_animal_display()),
        urgency=entry.urgency,
        urgency_label=str(URGENCY_CHIP[entry.urgency]) if has_urgency else None,
        urgency_advice=str(URGENCY_ADVICE[entry.urgency]) if has_urgency else None,
        name=entry.text("name", language).strip(),
        summary=entry.text("summary", language).strip(),
        do=tuple(lines(entry.text("do", language))),
        dont=tuple(lines(entry.text("dont", language))),
        how_fast=tuple(lines(entry.text("how_fast", language))),
        tell_vet=tuple(lines(entry.text("tell_vet", language))),
        sources=tuple(source(url) for url in lines(entry.sources)),
        reading=reading(entry),
        is_draft=not entry.is_published,
    )


def to_public_guide(entry: GuideEntry, language: str) -> PublicGuideEntry:
    return PublicGuideEntry(
        slug=entry.slug,
        animal=entry.animal,
        animal_label=str(entry.get_animal_display()),
        verdict=entry.verdict,
        verdict_label=str(VERDICT_CHIP[entry.verdict]),
        name=entry.text("name", language).strip(),
        summary=entry.text("summary", language).strip(),
        why=tuple(lines(entry.text("why", language))),
        instead=tuple(lines(entry.text("instead", language))),
        if_eaten=tuple(lines(entry.text("if_eaten", language))),
        see_also=tuple(lines(entry.see_also)),
        sources=tuple(source(url) for url in lines(entry.sources)),
        reading=reading(entry),
        is_draft=not entry.is_published,
    )


def to_document(entry: CuratedText, language: str) -> Document:
    """What the search reads of an entry: its words people type included."""
    return Document(
        section=GUIDE if isinstance(entry, GuideEntry) else AID,
        slug=entry.slug,
        name=entry.text("name", language),
        name_order=name_order(entry.text("name", language), language),
        words=entry.text("search_words", language),
        summary=entry.text("summary", language),
        animal=entry.animal,
        is_symptom=isinstance(entry, FirstAidEntry) and entry.kind == Kind.EMERGENCY,
        is_allowed_food=isinstance(entry, GuideEntry) and entry.verdict != Verdict.NEVER,
    )


def _first_aid_rows(*, staff: bool):
    rows = FirstAidEntry.objects.only(*PUBLIC_FIELDS)
    return rows if staff else rows.filter(is_published=True)


def _guide_rows(*, staff: bool):
    rows = GuideEntry.objects.only(*GUIDE_PUBLIC_FIELDS)
    return rows if staff else rows.filter(is_published=True)


def _shown(rows, language: str) -> bool:
    if not settings.FIRST_AID_VISIBLE:
        return False
    return any(row.has_language(language) for row in rows)


def section_shown(language: str) -> bool:
    """Whether visitors have a first-aid section in ``language``, and so
    whether anything links to it: FIRST_AID_VISIBLE is on and at least one
    published entry exists in that language. No page is an empty shell
    (docs/DECISIONS.md, "No empty shell"); the views, the sitemap and the
    context processor ask this, never a template on its own."""
    return _shown(_first_aid_rows(staff=False), language)


def guide_shown(language: str) -> bool:
    """The same for the food guide: FIRST_AID_VISIBLE, which switches both
    on and off, and a published guide entry in ``language``."""
    return _shown(_guide_rows(staff=False), language)


@dataclass(frozen=True)
class Section:
    entries: list
    documents: list[Document]

    @property
    def has_drafts(self) -> bool:
        return any(entry.is_draft for entry in self.entries)


def first_aid_section(language: str, *, staff: bool) -> Section:
    """The first-aid entries that exist in ``language``, by kind, then name;
    drafts only for ``staff``."""
    rows = [row for row in _first_aid_rows(staff=staff) if row.has_language(language)]
    rows.sort(
        key=lambda row: (
            KIND_ORDER.index(row.kind),
            name_order(row.text("name", language), language),
        )
    )
    return Section(
        entries=[to_public(row, language) for row in rows],
        documents=[to_document(row, language) for row in rows],
    )


def guide_section(language: str, *, staff: bool) -> Section:
    """The guide entries that exist in ``language``, by verdict, then name."""
    rows = [row for row in _guide_rows(staff=staff) if row.has_language(language)]
    rows.sort(
        key=lambda row: (
            VERDICT_ORDER.index(row.verdict),
            name_order(row.text("name", language), language),
        )
    )
    return Section(
        entries=[to_public_guide(row, language) for row in rows],
        documents=[to_document(row, language) for row in rows],
    )


def _entry(rows, slug: str, language: str, build):
    row = rows.filter(slug=slug).first()
    if row is None or not row.has_language(language):
        return None
    other = next(code for code in LANGUAGES if code != language)
    return build(row, language), row.has_language(other)


def first_aid_entry(slug: str, language: str, *, staff: bool) -> tuple[PublicEntry, bool] | None:
    """The entry in ``language`` and whether it also exists in the other one;
    None when it is not there (or, for visitors, not published) in this language."""
    return _entry(_first_aid_rows(staff=staff), slug, language, to_public)


def guide_entry(slug: str, language: str, *, staff: bool) -> tuple[PublicGuideEntry, bool] | None:
    """The same for a guide entry."""
    return _entry(_guide_rows(staff=staff), slug, language, to_public_guide)


@dataclass(frozen=True)
class Link:
    name: str
    url: str


def aid_links(slugs: tuple[str, ...], language: str, *, staff: bool) -> list[Link]:
    """The first-aid entries of ``slugs`` that the page may link to, in that order."""
    rows = {row.slug: row for row in _first_aid_rows(staff=staff).filter(slug__in=slugs)}
    return [
        Link(
            name=rows[slug].text("name", language).strip(), url=to_public(rows[slug], language).url
        )
        for slug in slugs
        if slug in rows and rows[slug].has_language(language)
    ]


def guide_links(aid_slug: str, language: str, *, staff: bool) -> list[Link]:
    """The guide entries that name this first-aid entry under "if it has already eaten it"."""
    found = [
        row
        for row in _guide_rows(staff=staff)
        if aid_slug in lines(row.see_also) and row.has_language(language)
    ]
    found.sort(key=lambda row: name_order(row.text("name", language), language))
    return [
        Link(name=row.text("name", language).strip(), url=to_public_guide(row, language).url)
        for row in found
    ]


def sitemap_items(model) -> list[tuple[str, tuple[str, ...], object]]:
    """(slug, the languages it exists in, when it last changed) per published entry."""
    rows = _first_aid_rows(staff=False) if model is FirstAidEntry else _guide_rows(staff=False)
    return [
        (row.slug, tuple(code for code in LANGUAGES if row.has_language(code)), row.updated_at)
        for row in rows.order_by("slug")
    ]
