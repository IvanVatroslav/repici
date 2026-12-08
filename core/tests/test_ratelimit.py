"""core/ratelimit.py: the cache key of a counter."""

import hashlib

from django.test import SimpleTestCase, override_settings

from core.ratelimit import _base

# The old key kept the first half of the SHA-256 hex digest.
OLD_KEY_HEX_LENGTH = 32


class CounterKeyTests(SimpleTestCase):
    def test_the_key_depends_on_the_sites_secret(self):
        """Without the secret nobody can try every IPv4 address against the cache table."""
        here = _base("post", "203.0.113.7")
        with override_settings(SECRET_KEY="another-secret"):  # noqa: S106
            self.assertNotEqual(_base("post", "203.0.113.7"), here)

    def test_the_key_is_no_plain_hash_of_the_identifier(self):
        """The old key, a bare SHA-256 of the address, gave the address to anyone with the table."""
        plain = hashlib.sha256(b"203.0.113.7").hexdigest()[:OLD_KEY_HEX_LENGTH]
        self.assertNotIn(plain, _base("post", "203.0.113.7"))
        self.assertNotIn("203.0.113.7", _base("post", "203.0.113.7"))

    def test_different_identifiers_get_different_keys(self):
        """Two visitors must never share one counter."""
        self.assertNotEqual(_base("post", "203.0.113.7"), _base("post", "203.0.113.8"))
