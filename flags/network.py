"""Which network a flag came from, as a keyed hash.

A flag keeps only this key, never the address, so that flags from different
networks can be counted. The key is an HMAC with the site's secret: a plain
hash of an IPv4 address could be undone by trying all four billion of them.
(Raw addresses are stored elsewhere: django-axes keeps the address of every
admin sign-in attempt; docs/ARCHITECTURE.md, "Security headers and lockout".)
"""

from django.utils.crypto import salted_hmac

from core.net import WIDE_IPV6_PREFIX, network_of

KEY_SALT = "flags.network.v1"


def network_key(ip: str) -> str:
    """64 hex characters that name the network (an IPv4 address or an IPv6
    /48) without giving the address away."""
    return salted_hmac(KEY_SALT, network_of(ip, WIDE_IPV6_PREFIX), algorithm="sha256").hexdigest()
