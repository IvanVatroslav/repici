"""Which connection a person's browser is on.

The test instance trusts one proxy (NUM_PROXIES=1 in bdd/run.py), as the
real site behind its reverse proxy does, so the visitor's address is the one
in X-Forwarded-For, and a request without it is refused where an address is
needed. Every browser and every plain request therefore sends one: everybody
shares SHARED_ADDRESS unless a scenario moves them. Addresses come from the
ranges reserved for documentation (198.51.100.0/24, 203.0.113.0/24,
2001:db8::/32).
"""

SHARED_ADDRESS = "198.51.100.1"


def header(address: str) -> dict[str, str]:
    return {"X-Forwarded-For": address}


def move(person, address: str) -> None:
    """Put this person's browser on the connection with this address."""
    person.browser_context.set_extra_http_headers(header(address))


def new_address(context) -> str:
    """An IPv4 address nobody else in the scenario has."""
    context.connections = getattr(context, "connections", 0) + 1
    return f"203.0.113.{context.connections}"


def move_to_own(context, person) -> None:
    """Put this person behind an address nobody else in the scenario has."""
    move(person, new_address(context))
