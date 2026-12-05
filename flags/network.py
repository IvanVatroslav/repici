"""Which network a flag came from, as a keyed hash.

A flag keeps only this key, never the address, so that flags from different
networks can be counted. The key is an HMAC with the site's secret: a plain
hash of an IPv4 address could be undone by trying all four billion of them.
(Raw addresses are stored elsewhere: django-axes keeps the address of every
admin sign-in attempt; docs/ARCHITECTURE.md, "Security headers and lockout".)
"""

from django.utils.crypto import salted_hmac

from core.net import network_of

KEY_SALT = "flags.network.v1"
# One home line often gets a /56 of IPv6 (256 /64 networks), so the /56 is
# what counts as one network here: otherwise one home could take a report
# down alone. Wider than the /64 the limits use (core/net.py), because a
# false "same network" here only costs a flag, while there it would block
# honest neighbours.
IPV6_PREFIX = 56


def network_key(ip: str) -> str:
    """64 hex characters that name the network without giving the address away."""
    return salted_hmac(KEY_SALT, network_of(ip, IPV6_PREFIX), algorithm="sha256").hexdigest()
