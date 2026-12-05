"""The page's language is its address (docs/DECISIONS.md, "Croatian and English").

Croatian pages keep their addresses, English ones are the same under
``/en/``. Nothing remembers a choice: no cookie, no redirect, and the
browser's Accept-Language changes nothing on a page. Each page links to its
twin in the other language from one switch in the header
(``language_links``) and names both as ``hreflang`` alternates and itself as
canonical.
"""

from django.conf import settings
from django.urls import reverse, translate_url
from django.utils import translation

from .links import absolute

# Open Graph names a language with its region.
OG_LOCALES = {"hr": "hr_HR", "en": "en_GB"}


def other_language(code: str) -> str:
    """The site's other language: "en" for "hr" and "hr" for "en"."""
    (other,) = [lang for lang, _name in settings.LANGUAGES if lang != code]
    return other


def language_name(code: str) -> str:
    """The language's name in itself, the switch's accessible name: "English", "Hrvatski"."""
    return dict(settings.LANGUAGES)[code]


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


def unresolved_twin(path: str, page_language: str) -> str:
    """The same address in the other language for a page that did not
    resolve (a 404): the other language's prefix added or taken away, so the
    switch on a not-found page leads to the other language's not-found page."""
    default = settings.LANGUAGE_CODE
    if page_language == default:
        return f"/{other_language(default)}{path}"
    # Never "//host": a path of several slashes would make a link to another site.
    return "/" + path.removeprefix(f"/{page_language}/").lstrip("/")


def language_links(request) -> dict:
    """What base.html needs for the switch, the alternates, the canonical
    link and ``og:locale``."""
    page_language = translation.get_language()
    other = other_language(page_language)
    paths = _twin_paths(request)
    if request.resolver_match is None and getattr(request, "language_twin", True):
        # A not-found page: the same address in the other language, which is
        # that language's not-found page. Nothing of the query is repeated.
        switch_url = unresolved_twin(request.path, page_language)
    elif paths is None:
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
    }
    if paths is None:
        return links
    links["canonical"] = absolute(paths[page_language])
    links["alternates"] = [(code, absolute(path)) for code, path in paths.items()]
    links["alternates"].append(("x-default", absolute(paths[settings.LANGUAGE_CODE])))
    return links
