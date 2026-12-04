"""core/net.py: which address counts as the client's for rate limits."""

from django.http import HttpRequest
from django.test import SimpleTestCase, override_settings

from core.net import client_ip


def request_from(remote: str | None, forwarded: str | None = None) -> HttpRequest:
    request = HttpRequest()
    if remote is not None:
        request.META["REMOTE_ADDR"] = remote
    if forwarded is not None:
        request.META["HTTP_X_FORWARDED_FOR"] = forwarded
    return request


class ClientIpTests(SimpleTestCase):
    @override_settings(NUM_PROXIES=0)
    def test_without_a_proxy_the_forwarded_header_is_ignored(self):
        """Anyone can send X-Forwarded-For; trusting it would give every request a fresh limit."""
        request = request_from("203.0.113.9", "198.51.100.1")
        self.assertEqual(client_ip(request), "203.0.113.9")

    @override_settings(NUM_PROXIES=1)
    def test_behind_one_proxy_the_last_forwarded_address_counts(self):
        """Our proxy appends the address it saw; whatever stands before it the client wrote."""
        request = request_from("10.0.0.2", "198.51.100.1, 203.0.113.9")
        self.assertEqual(client_ip(request), "203.0.113.9")

    @override_settings(NUM_PROXIES=2)
    def test_behind_two_proxies_the_second_from_the_right_counts(self):
        """Each trusted proxy adds one entry on the right."""
        request = request_from("10.0.0.2", "198.51.100.1, 203.0.113.9 , 10.0.0.1")
        self.assertEqual(client_ip(request), "203.0.113.9")

    @override_settings(NUM_PROXIES=2)
    def test_a_header_shorter_than_the_proxy_chain_falls_back_to_the_connection(self):
        """A request that did not come through every proxy cannot be believed about its origin."""
        request = request_from("10.0.0.2", "203.0.113.9")
        self.assertEqual(client_ip(request), "10.0.0.2")

    @override_settings(NUM_PROXIES=0)
    def test_no_address_at_all_is_one_shared_bucket(self):
        """Requests without an address share the key "unknown" and so share one limit."""
        self.assertEqual(client_ip(request_from(None)), "unknown")
