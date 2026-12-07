"""The visitor's address and network, for the limits, flags and the admin lockout.

With ``NUM_PROXIES=N`` the Nth address from the right of X-Forwarded-For is
the visitor's (each trusted proxy appends the address it saw). With 0 the
header is ignored and the connection's own address counts. A request that
does not fit the setting is refused with 400 where its address is needed,
never quietly given some other address: a wrong ``NUM_PROXIES`` must be
noticed (docs/DECISIONS.md, "The visitor's address").
"""

import functools
import ipaddress
import logging

from django.conf import settings
from django.core.exceptions import SuspiciousOperation

IPV4 = 4
IPV6 = 6

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address

# One home line or phone gets a whole /64 of IPv6 addresses and can pick a
# new one for every request, so the /64 counts as one connection.
LIMIT_IPV6_PREFIX = 64
# A provider may give one customer a whole /48 (65,536 /64s). Flags
# (flags/network.py) and new conversations about one report
# (messaging/services.py) count the /48 as one visitor, because there a false
# "same visitor" only costs a flag or a conversation about one report, while
# for the other limits it would block honest neighbours (docs/DECISIONS.md).
WIDE_IPV6_PREFIX = 48

logger = logging.getLogger(__name__)


class ClientAddressError(SuspiciousOperation):
    """The request does not fit NUM_PROXIES.

    Django answers a SuspiciousOperation with 400 and logs it as an error
    (logger ``django.security.ClientAddressError``).
    """


def address_from(remote: str, forwarded: str, num_proxies: int) -> IPAddress:
    """The visitor's address from REMOTE_ADDR and X-Forwarded-For. Raises ClientAddressError."""
    if num_proxies <= 0:
        chosen = remote.strip()
        try:
            address = ipaddress.ip_address(chosen)
        except ValueError:
            raise ClientAddressError(
                f"NUM_PROXIES is 0 and REMOTE_ADDR is {chosen!r}, which is not an IP "
                "address (a unix socket?): set NUM_PROXIES to the number of proxies"
            ) from None
    else:
        entries = [entry.strip() for entry in forwarded.split(",") if entry.strip()]
        if len(entries) < num_proxies:
            raise ClientAddressError(
                f"NUM_PROXIES is {num_proxies} but X-Forwarded-For has {len(entries)} "
                f"entries ({forwarded!r}): the request did not come through every proxy, "
                "or NUM_PROXIES is higher than the number of proxies in front of the app"
            )
        chosen = entries[-num_proxies]
        try:
            address = ipaddress.ip_address(chosen)
        except ValueError:
            raise ClientAddressError(
                f"NUM_PROXIES is {num_proxies}, and entry {num_proxies} from the right of "
                f"X-Forwarded-For is {chosen!r}, which is not an IP address: NUM_PROXIES "
                "is probably higher than the number of proxies, so the visitor's own "
                "header was read"
            ) from None
    if address.version == IPV6 and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def network_of(ip: str, ipv6_prefix: int) -> str:
    """The network an address belongs to: an IPv4 address itself, else its IPv6 prefix.

    Raises ValueError for text that is no address.
    """
    address = ipaddress.ip_address(ip.strip())
    if address.version == IPV6 and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    if address.version == IPV4:
        return str(address)
    return str(ipaddress.ip_network((address, ipv6_prefix), strict=False).network_address)


def is_probably_proxy(address: IPAddress) -> bool:
    """A loopback or private address seen in production is a proxy, not a visitor."""
    return address.is_loopback or address.is_private


@functools.cache
def _log_proxy_suspicion() -> None:
    # Cached, so it logs once per process: one line is enough to be noticed,
    # and every request would repeat it.
    logger.error(
        "The visitor's address is loopback or private, so NUM_PROXIES (%s) is probably "
        "lower than the number of proxies in front of the app: every visitor then shares "
        "the proxy's limits and the admin lockout",
        settings.NUM_PROXIES,
    )


def client_ip(request) -> str:
    """The visitor's address. Raises ClientAddressError (400) when NUM_PROXIES does not fit."""
    address = address_from(
        request.META.get("REMOTE_ADDR") or "",
        request.META.get("HTTP_X_FORWARDED_FOR") or "",
        settings.NUM_PROXIES,
    )
    if not settings.DEBUG and is_probably_proxy(address):
        _log_proxy_suspicion()
    return str(address)


def client_network(request) -> str:
    """What the limits and the admin lockout count as one visitor (IPv4 address or IPv6 /64)."""
    return network_of(client_ip(request), LIMIT_IPV6_PREFIX)
