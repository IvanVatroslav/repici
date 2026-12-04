"""flags/network.py: the network a flag came from, and its keyed hash."""

from django.test import SimpleTestCase, override_settings

from flags.network import network_key, network_of


class NetworkOfTests(SimpleTestCase):
    def test_an_ipv4_address_is_its_own_network(self):
        """Two neighbours' addresses must count as two people."""
        self.assertEqual(network_of("203.0.113.7"), "203.0.113.7")
        self.assertNotEqual(network_of("203.0.113.7"), network_of("203.0.113.8"))

    def test_ipv6_addresses_of_one_home_are_one_network(self):
        """One phone can pick any address in its /64; that must not make it three people."""
        first = network_of("2001:db8:1:2:aaaa:bbbb:cccc:dddd")
        self.assertEqual(first, "2001:db8:1:2::")
        self.assertEqual(first, network_of("2001:db8:1:2::1"))

    def test_ipv6_addresses_of_different_homes_differ(self):
        """The next /64 is somebody else."""
        self.assertNotEqual(network_of("2001:db8:1:2::1"), network_of("2001:db8:1:3::1"))

    def test_an_ipv4_address_written_as_ipv6_is_the_same_network(self):
        """A proxy may report the same phone either way."""
        self.assertEqual(network_of("::ffff:203.0.113.7"), "203.0.113.7")

    def test_text_that_is_no_address_is_kept(self):
        """ "unknown" (core/net.py) must still be one network, not an error page."""
        self.assertEqual(network_of(" unknown "), "unknown")


class NetworkKeyTests(SimpleTestCase):
    def test_the_key_is_the_same_for_the_same_network(self):
        """Counting networks only works if one network always gets one key."""
        self.assertEqual(network_key("2001:db8:1:2::1"), network_key("2001:db8:1:2::2"))

    def test_different_networks_get_different_keys(self):
        """Three people must be three keys."""
        self.assertNotEqual(network_key("203.0.113.7"), network_key("203.0.113.8"))

    def test_the_key_does_not_contain_the_address(self):
        """What is stored must not be the address itself."""
        key = network_key("203.0.113.7")
        self.assertEqual(len(key), 64)
        self.assertNotIn("203.0.113.7", key)

    def test_the_key_depends_on_the_sites_secret(self):
        """Without the secret nobody can try every address and find the one behind a key."""
        here = network_key("203.0.113.7")
        with override_settings(SECRET_KEY="another-secret"):  # noqa: S106
            self.assertNotEqual(network_key("203.0.113.7"), here)
