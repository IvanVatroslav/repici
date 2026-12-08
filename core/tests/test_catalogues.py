"""locale/: the sparse English catalogue stays in step with the Croatian one.

Reads the compiled catalogues (``make test`` compiles them first) with the
standard library's gettext, which already parses contexts and plurals.
"""

import gettext
import re

from django.conf import settings
from django.test import SimpleTestCase

from core.dates import FORMAT_MSGIDS

PLACEHOLDER = re.compile(r"%\(\w+\)[sdfi]|%[sdfi]")
CONTEXT_SEPARATOR = "\x04"


def _catalogue(language: str) -> dict:
    path = settings.BASE_DIR / "locale" / language / "LC_MESSAGES" / "django.mo"
    with open(path, "rb") as compiled:
        # The parsed entries: "context\x04msgid" or (msgid, plural index) to the translation.
        return gettext.GNUTranslations(compiled)._catalog


def _msgid(key) -> str:
    text = key[0] if isinstance(key, tuple) else key
    return text.split(CONTEXT_SEPARATOR, 1)[-1]


def _placeholders(text: str) -> list[str]:
    return sorted(PLACEHOLDER.findall(text))


def _plural_placeholders(key: tuple, croatian: dict) -> set[str]:
    """Every placeholder a plural entry may use: its msgid's and its Croatian forms'.

    The compiled catalogue keeps only the singular msgid, and a form may
    leave out the count ("a new report", "%(n)s new reports")."""
    forms = [text for k, text in croatian.items() if isinstance(k, tuple) and k[0] == key[0]]
    return set(_placeholders(key[0])).union(*(_placeholders(text) for text in forms))


def english_entries_out_of_step(english: dict, croatian: dict) -> list[str]:
    """English entries that name no Croatian msgid, or change its placeholders."""
    problems = []
    for key, text in english.items():
        if key == "":  # the header
            continue
        if key not in croatian:
            problems.append(f"{key!r} is not in the Croatian catalogue")
        elif isinstance(key, tuple):
            if not set(_placeholders(text)) <= _plural_placeholders(key, croatian):
                problems.append(f"{key!r} has the placeholders {_placeholders(text)}")
        elif _placeholders(text) != _placeholders(_msgid(key)):
            problems.append(f"{key!r} has the placeholders {_placeholders(text)}")
    return problems


class CatalogueTests(SimpleTestCase):
    def test_every_english_entry_overrides_a_croatian_msgid_with_its_placeholders(self):
        """An override of a gone msgid does nothing; one that drops %(name)s crashes a page."""
        problems = english_entries_out_of_step(_catalogue("en"), _catalogue("hr"))
        self.assertEqual(problems, [])

    def test_both_catalogues_have_every_date_format(self):
        """A language without its own format prints another language's date."""
        for language in ("hr", "en"):
            catalogue = _catalogue(language)
            for context, msgid in FORMAT_MSGIDS:
                self.assertIn(f"{context}{CONTEXT_SEPARATOR}{msgid}", catalogue, language)

    def test_a_stale_or_broken_override_is_reported(self):
        """The check itself must catch both kinds of drift."""
        croatian = {"Call %(number)s": "Nazovi %(number)s"}
        english = {"Call %(number)s": "Ring", "Gone": "Gone"}
        self.assertEqual(len(english_entries_out_of_step(english, croatian)), len(english))

    def test_a_plural_form_may_use_the_count_its_croatian_forms_use(self):
        """A plural override with the count must pass; one with a name nobody passes must not."""
        croatian = {("a cat", 0): "%(n)s mačka", ("a cat", 1): "%(n)s mačke"}
        good = {("a cat", 0): "A cat", ("a cat", 1): "%(n)s cats"}
        bad = {("a cat", 1): "%(n)s cats near %(place)s"}
        self.assertEqual(english_entries_out_of_step(good, croatian), [])
        self.assertEqual(len(english_entries_out_of_step(bad, croatian)), 1)
