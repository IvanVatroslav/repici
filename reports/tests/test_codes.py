"""reports/codes.py: short report codes that are typed by hand and never shadow a page."""

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import translation

from reports import codes

# The smallest QR code after version 1: 25 by 25 modules.
QR_VERSION = 2


def _first_segments(patterns, prefix=""):
    """The first fixed path segment of every route of the site, as typed."""
    for entry in patterns:
        route = prefix + str(entry.pattern).lstrip("^")
        if isinstance(entry, URLResolver) and route in ("", "/"):
            yield from _first_segments(entry.url_patterns, route)
        elif isinstance(entry, URLResolver | URLPattern):
            first = route.split("/", 1)[0].split("<", 1)[0].split("(", 1)[0]
            if first:
                yield first.rstrip("$")


class CodeTests(SimpleTestCase):
    def test_no_fixed_page_address_reads_as_a_code(self):
        """A page such as /hitno must never be swallowed by the short-address route."""
        segments = set(_first_segments(get_resolver().url_patterns))
        segments |= {settings.STATIC_URL.strip("/"), settings.MEDIA_URL.strip("/")}
        segments |= {"favicon.ico", "robots.txt", "manifest.json"}
        self.assertIn("oglasi", segments)
        self.assertIn("hitno", segments)
        clashes = sorted(s for s in segments if codes.is_code(s))
        self.assertEqual(clashes, [])

    def test_codes_are_read_in_either_case_and_at_any_length_from_four_to_ten(self):
        """A code copied in capitals from an image must open the same report."""
        for text in ("qd7j", "QD7JM8", "qd7jm85nwv", "Qd7Jm8"):
            self.assertTrue(codes.is_code(text), text)
        for text in ("qd7", "qd7jm85nwvx", "qd7jm0", "oglas", "qd7-m8", ""):
            self.assertFalse(codes.is_code(text), text)

    def test_only_the_printed_code_or_the_whole_id_may_say_being_checked(self):
        """Any other length let a checked report's id be walked letter by letter."""
        for code in ("QD7JM8", "qd7jm8", "QD7JM85NWV", "qd7jm85nwv"):
            self.assertTrue(codes.may_say_being_checked(code), code)
        for code in ("qd7j", "qd7jm", "qd7jm85", "qd7jm85nw"):
            self.assertFalse(codes.may_say_being_checked(code), code)

    @override_settings(SITE_URL="https://repici.example")
    def test_printed_code_is_the_first_six_characters_in_capitals(self):
        """People type what they read on a poster; the link and the typed form must agree."""
        self.assertEqual(codes.printed("qd7jm85nwv"), "QD7JM8")
        self.assertEqual(codes.short_url("qd7jm85nwv"), "https://repici.example/QD7JM8")
        self.assertEqual(codes.typed_address("qd7jm85nwv"), "repici.example/QD7JM8")

    @override_settings(SITE_URL="https://repici.example")
    def test_only_the_link_carries_the_english_prefix(self):
        """A QR code or typed address with /EN/ would be a second address to print (D4)."""
        with translation.override("en"):
            self.assertEqual(codes.short_url("qd7jm85nwv"), "https://repici.example/en/QD7JM8")
            self.assertEqual(codes.typed_address("qd7jm85nwv"), "repici.example/QD7JM8")
            self.assertEqual(codes.qr_address("qd7jm85nwv"), "HTTPS://REPICI.EXAMPLE/QD7JM85NWV")

    @override_settings(SITE_URL="https://repici.hr")
    def test_the_qr_code_holds_the_full_id_in_capitals_for_bigger_modules(self):
        """A lower-case address needs byte mode: smaller modules that a phone misreads from afar."""
        qr = codes.qr_code("qd7jm85nwv")
        self.assertEqual(codes.qr_address("qd7jm85nwv"), "HTTPS://REPICI.HR/QD7JM85NWV")
        self.assertEqual((qr.mode, qr.error, qr.version), ("alphanumeric", "Q", QR_VERSION))

    def test_only_an_address_that_looks_like_a_code_gets_the_code_hint(self):
        """The 404's "no O, I or L" line helps a mistyped code and confuses anyone else."""
        for path in ("/QD7JMO", "/qd7jm8/", "/en/QD7J01/", "/qd7jm85nwv"):
            self.assertTrue(codes.looks_like_code(path), path)
        for path in ("/nepostoji-xyz/", "/o-nama/x/", "/en/", "/", "/abc/", "/en/oglas/qd7jm8/"):
            self.assertFalse(codes.looks_like_code(path), path)
