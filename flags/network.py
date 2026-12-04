"""Which network a flag came from, as a keyed hash.

No raw IP address is stored anywhere in this project. A flag keeps only this
key, so that flags from different networks can be counted. The key is an
HMAC with the site's secret: a plain hash of an IPv4 address could be undone
by trying all four billion of them.
"""

import ipaddress

from django.utils.crypto import salted_hmac

KEY_SALT = "flags.network.v1"
# One home or phone gets a whole /64 of IPv6 addresses and can pick a new one
# for every request, so the /64 is what counts as one network.
IPV6_PREFIX = 64


def network_of(ip: str) -> str:
    """The network an address belongs to; text that is no address stays as it is."""
    try:
        address = ipaddress.ip_address(ip.strip())
    except ValueError:
        return ip.strip()
    if address.version == 6 and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    if address.version == 4:
        return str(address)
    return str(ipaddress.ip_network((address, IPV6_PREFIX), strict=False).network_address)


def network_key(ip: str) -> str:
    """64 hex characters that name the network without giving the address away."""
    return salted_hmac(KEY_SALT, network_of(ip), algorithm="sha256").hexdigest()
