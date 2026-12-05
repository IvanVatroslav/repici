"""The page's language is its address (docs/DECISIONS.md, "Croatian and English").

Croatian pages keep their addresses, English ones are the same under
``/en/``. Nothing remembers a choice: no cookie, no redirect. Each page
links to its twin in the other language (``language_links``), names both as
``hreflang`` alternates and itself as canonical, and may suggest the twin in
one line when the browser's Accept-Language prefers the other language
(``suggested_language``). That line depends on the header, so every answer
varies on it (``VaryOnAcceptLanguageMiddleware``).
"""

import math

from django.conf import settings
from django.urls import reverse, translate_url
from django.utils import translation
from django.utils.cache import patch_vary_headers
from django.utils.translation.trans_real import parse_accept_lang_header

from .links import absolute

# Open Graph names a language with its region.
OG_LOCALES = {"hr": "hr_HR", "en": "en_GB"}


def other_language(code: str) -> str:
    """The site's other language: "en" for "hr" and "hr" for "en"."""
    (other,) = [lang for lang, _name in settings.LANGUAGES if lang != code]
    return other


def language_name(code: str) -> str:
    """The language's name in itself, as the switch shows it: "English", "Hrvatski"."""
    return dict(settings.LANGUAGES)[code]


def _ranks(accept_language: str) -> list[str]:
    """The primary language tags the header accepts, most wanted first."""
    ranked = []
    for tag, quality in parse_accept_lang_header(accept_language):
        primary = tag.split("-", 1)[0]
        if quality > 0 and primary != "*" and primary not in ranked:
            ranked.append(primary)
    return ranked


def suggested_language(accept_language: str, page_language: str) -> str | None:
    """The other language to offer on a page in ``page_language``, or None.

    The default language's page offers the other one when the browser ranks
    it higher or does not ask for the default at all (a German browser reads
    English sooner than Croatian). The other language's page offers the
    default only when the browser ranks the default higher. A missing or
    malformed header offers nothing.
    """
    ranked = _ranks(accept_language)
    if not ranked:
        return None
    other = other_language(page_language)

    def rank(code: str) -> float:
        return ranked.index(code) if code in ranked else math.inf

    if page_language == settings.LANGUAGE_CODE:
        offer = rank(page_language) == math.inf or rank(other) < rank(page_language)
    else:
        offer = rank(other) < rank(page_language)
    return other if offer else None


def leave_out_twin(request) -> None:
    """For a page that must not repeat its own address (a report being
    checked): no alternates or canonical, and the switch leads home."""
    request.language_twin = False


def _twin_paths(request) -> dict[str, str] | None:
    """The page's own address in each language, without the query; None for
    a page that has no language (the admin), did not resolve (a 404) or
    must not repeat its address (``leave_out_twin``)."""
    if request.resolver_match is None or not getattr(request, "language_twin", True):
        return None
    paths = {code: translate_url(request.path, code) for code, _name in settings.LANGUAGES}
    if len(set(paths.values())) < len(paths):
        return None
    return paths


def language_links(request) -> dict:
    """What base.html needs for the switch, the alternates, the canonical
    link, ``og:locale`` and the suggestion line."""
    page_language = translation.get_language()
    other = other_language(page_language)
    paths = _twin_paths(request)
    if paths is None:
        # No twin: the switch leads to the other language's home page.
        with translation.override(other):
            switch_url = reverse("reports:home")
    else:
        switch_url = translate_url(request.get_full_path(), other)
    links = {
        "switch_code": other,
        "switch_name": language_name(other),
        "switch_url": switch_url,
        "og_locale": OG_LOCALES[page_language],
        "og_locale_alternate": OG_LOCALES[other],
        "alternates": [],
        "canonical": None,
        "suggestion": None,
    }
    if paths is None:
        return links
    links["canonical"] = absolute(paths[page_language])
    links["alternates"] = [(code, absolute(path)) for code, path in paths.items()]
    links["alternates"].append(("x-default", absolute(paths[settings.LANGUAGE_CODE])))
    suggested = suggested_language(request.headers.get("Accept-Language", ""), page_language)
    if suggested:
        links["suggestion"] = {"code": suggested, "url": paths[suggested]}
    return links


class VaryOnAcceptLanguageMiddleware:
    """Every answer may carry the suggestion line, which depends on
    Accept-Language. LocaleMiddleware says so only for unprefixed addresses."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        patch_vary_headers(response, ("Accept-Language",))
        return response
