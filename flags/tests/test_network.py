"""flags/network.py: the keyed hash of the network a flag came from."""

from django.test import SimpleTestCase, override_settings

from flags.network import network_key
from reports.models import SHA256_HEX_LENGTH


class NetworkKeyTests(SimpleTestCase):
    def test_the_key_is_the_same_for_the_same_network(self):
        """Counting networks only works if one network always gets one key."""
        self.assertEqual(network_key("2001:db8:1:2::1"), network_key("2001:db8:1:2::2"))

    def test_one_customers_slash_48_is_one_network(self):
        """One /48 took five reports down alone through 15 of its /56s (5 December 2026)."""
        self.assertEqual(network_key("2001:db8:1:100::1"), network_key("2001:db8:1:ff00::1"))
        self.assertEqual(network_key("2001:db8:1::1"), network_key("2001:db8:1:ffff:ffff::1"))

    def test_the_next_slash_48_is_another_network(self):
        """Two customers must still be two networks."""
        self.assertNotEqual(network_key("2001:db8:1:ffff::1"), network_key("2001:db8:2::1"))

    def test_different_ipv4_addresses_get_different_keys(self):
        """Three people must be three keys."""
        self.assertNotEqual(network_key("203.0.113.7"), network_key("203.0.113.8"))

    def test_an_ipv4_address_written_as_ipv6_is_the_same_network(self):
        """A proxy may report the same phone either way."""
        self.assertEqual(network_key("::ffff:203.0.113.7"), network_key("203.0.113.7"))

    def test_the_key_does_not_contain_the_address(self):
        """What is stored must not be the address itself."""
        key = network_key("203.0.113.7")
        self.assertEqual(len(key), SHA256_HEX_LENGTH)
        self.assertNotIn("203.0.113.7", key)

    def test_the_key_depends_on_the_sites_secret(self):
        """Without the secret nobody can try every address and find the one behind a key."""
        here = network_key("203.0.113.7")
        with override_settings(SECRET_KEY="another-secret"):  # noqa: S106
            self.assertNotEqual(network_key("203.0.113.7"), here)
