"""core/net.py: which address and network count as the visitor's."""

import ipaddress

from django.test import SimpleTestCase

from core.net import (
    LIMIT_IPV6_PREFIX,
    WIDE_IPV6_PREFIX,
    ClientAddressError,
    address_from,
    is_probably_proxy,
    network_of,
)

TWO_PROXIES = 2


def ip(text: str):
    return ipaddress.ip_address(text)


class AddressFromTests(SimpleTestCase):
    def test_without_a_proxy_the_forwarded_header_is_ignored(self):
        """Anyone can send X-Forwarded-For; trusting it would give every request a fresh limit."""
        self.assertEqual(address_from("203.0.113.9", "198.51.100.1", 0), ip("203.0.113.9"))

    def test_behind_one_proxy_the_last_forwarded_address_counts(self):
        """Our proxy appends the address it saw; whatever stands before it the client wrote."""
        self.assertEqual(
            address_from("10.0.0.2", "198.51.100.1, 203.0.113.9", 1), ip("203.0.113.9")
        )

    def test_behind_two_proxies_the_second_from_the_right_counts(self):
        """Each trusted proxy adds one entry on the right."""
        self.assertEqual(
            address_from("10.0.0.2", "198.51.100.1, 203.0.113.9 , 10.0.0.1", TWO_PROXIES),
            ip("203.0.113.9"),
        )

    def test_a_header_shorter_than_the_proxy_chain_is_refused(self):
        """NUM_PROXIES above the real number of proxies must be noticed, not fall back."""
        with self.assertRaisesMessage(ClientAddressError, f"NUM_PROXIES is {TWO_PROXIES}"):
            address_from("10.0.0.2", "203.0.113.9", TWO_PROXIES)

    def test_no_header_behind_a_proxy_is_refused(self):
        """A request that bypassed the proxy has no visitor address to count."""
        with self.assertRaisesMessage(ClientAddressError, "has 0 entries"):
            address_from("10.0.0.2", "", 1)

    def test_a_chosen_entry_that_is_no_address_is_refused(self):
        """Made-up header values gave every request a fresh limit and a fresh flagging network."""
        with self.assertRaisesMessage(ClientAddressError, "not an IP address"):
            address_from("10.0.0.2", "any text at all, 10.0.0.1", TWO_PROXIES)

    def test_a_missing_connection_address_is_refused(self):
        """A unix socket gives no REMOTE_ADDR; that was one bucket "unknown" for everybody."""
        with self.assertRaisesMessage(ClientAddressError, "REMOTE_ADDR"):
            address_from("", "", 0)

    def test_an_ipv4_address_written_as_ipv6_is_the_ipv4_address(self):
        """A proxy may report the same phone either way."""
        self.assertEqual(address_from("::ffff:203.0.113.7", "", 0), ip("203.0.113.7"))


class NetworkOfTests(SimpleTestCase):
    def test_an_ipv4_address_is_its_own_network(self):
        """Two neighbours' addresses must count as two people."""
        self.assertEqual(network_of("203.0.113.7", LIMIT_IPV6_PREFIX), "203.0.113.7")

    def test_ipv6_addresses_of_one_slash_64_are_one_network(self):
        """One phone can pick any address in its /64 for every request."""
        self.assertEqual(
            network_of("2001:db8:1:2:aaaa:bbbb:cccc:dddd", LIMIT_IPV6_PREFIX), "2001:db8:1:2::"
        )

    def test_the_next_slash_64_is_another_network(self):
        """Limits per connection must not lump different homes together."""
        self.assertNotEqual(
            network_of("2001:db8:1:2::1", LIMIT_IPV6_PREFIX),
            network_of("2001:db8:1:3::1", LIMIT_IPV6_PREFIX),
        )

    def test_the_wide_prefix_joins_the_slash_64s_of_one_slash_48(self):
        """Eight /64s of one /48 passed the limit of three conversations per report."""
        self.assertEqual(network_of("2001:db8:5:ff07::1", WIDE_IPV6_PREFIX), "2001:db8:5::")
        # The per-report limit narrows a /64 the other limits already computed.
        slash_64 = network_of("2001:db8:5:ff07::1", LIMIT_IPV6_PREFIX)
        self.assertEqual(network_of(slash_64, WIDE_IPV6_PREFIX), "2001:db8:5::")

    def test_the_wide_prefix_keeps_two_slash_48s_apart(self):
        """Two customers of one provider must not share a limit per report."""
        self.assertNotEqual(
            network_of("2001:db8:5:ffff::1", WIDE_IPV6_PREFIX),
            network_of("2001:db8:6::1", WIDE_IPV6_PREFIX),
        )

    def test_text_that_is_no_address_is_an_error(self):
        """No made-up value may become a network of its own."""
        with self.assertRaises(ValueError):
            network_of("unknown", LIMIT_IPV6_PREFIX)


class IsProbablyProxyTests(SimpleTestCase):
    def test_loopback_and_private_addresses_are_proxies(self):
        """Seeing these as visitors in production means NUM_PROXIES is too low."""
        self.assertTrue(is_probably_proxy(ip("127.0.0.1")))
        self.assertTrue(is_probably_proxy(ip("10.0.0.2")))
        self.assertTrue(is_probably_proxy(ip("::1")))

    def test_a_public_address_is_a_visitor(self):
        """Real visitors must not set off the warning."""
        self.assertFalse(is_probably_proxy(ip("2a00:1450:4001::1")))
        self.assertFalse(is_probably_proxy(ip("93.184.216.34")))
