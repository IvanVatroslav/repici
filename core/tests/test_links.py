"""core/links.py: full addresses for emails and posters, and signed tokens."""

import time
from unittest import mock

from django.core import signing
from django.test import SimpleTestCase, override_settings

from core import links

MAX_AGE_SECONDS = 60
INSIDE_MAX_AGE_SECONDS = 50
PAST_MAX_AGE_SECONDS = 70


@override_settings(SITE_URL="https://repici.example")
class AddressTests(SimpleTestCase):
    def test_a_site_path_gets_the_site_address(self):
        """A link in an email or a QR code is opened outside the site, so it must be whole."""
        self.assertEqual(links.absolute("/oglas/abc123/"), "https://repici.example/oglas/abc123/")

    def test_a_full_address_is_left_alone(self):
        """A photo on S3 already has its own host; prefixing ours would break the image."""
        photo = "https://photos.example/reports/abc123/1.jpg"
        self.assertEqual(links.absolute(photo), photo)

    def test_the_printed_address_has_no_scheme(self):
        """People type what the poster says; "https://" is noise on paper."""
        self.assertEqual(links.display_address("/oglas/abc123/"), "repici.example/oglas/abc123/")


class SignedTokenTests(SimpleTestCase):
    def test_a_token_gives_back_its_data(self):
        """Nothing is stored for these links: the token itself is the record."""
        token = links.sign({"r": "abc123", "a": "extend"}, "salt.one")
        self.assertEqual(links.unsign(token, "salt.one"), {"r": "abc123", "a": "extend"})

    def test_a_token_for_one_purpose_is_refused_for_another(self):
        """The salt keeps an unsubscribe link from working as a "mark as home" link."""
        token = links.sign({"r": "abc123"}, "salt.one")
        self.assertIsNone(links.unsign(token, "salt.two"))

    def test_a_tampered_token_is_refused(self):
        """Anyone can edit an address; only the signature says the site wrote it."""
        token = links.sign({"r": "abc123"}, "salt.one")
        payload, rest = token.split(":", 1)
        forged = signing.b64_encode(b'{"r":"xyz789"}').decode() + ":" + rest
        self.assertIsNone(links.unsign(forged, "salt.one"))
        self.assertIsNone(links.unsign("not-a-token", "salt.one"))

    def test_a_signed_value_that_is_not_a_dict_is_refused(self):
        """Callers read keys from the result; a signed list must not crash them."""
        token = signing.dumps(["abc123"], salt="salt.one")
        self.assertIsNone(links.unsign(token, "salt.one"))

    def test_max_age_is_counted_from_signing(self):
        """An expiry is the only way to end a link that is stored nowhere."""
        token = links.sign({"r": "abc123"}, "salt.one")
        now = time.time()
        with mock.patch("django.core.signing.time.time", return_value=now + INSIDE_MAX_AGE_SECONDS):
            self.assertEqual(
                links.unsign(token, "salt.one", max_age=MAX_AGE_SECONDS), {"r": "abc123"}
            )
        with mock.patch("django.core.signing.time.time", return_value=now + PAST_MAX_AGE_SECONDS):
            self.assertIsNone(links.unsign(token, "salt.one", max_age=MAX_AGE_SECONDS))
