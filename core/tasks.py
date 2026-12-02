from jobs.queue import periodic

from . import ratelimit


@periodic("core.purge_expired_cache", every_seconds=3600)
def purge_expired_cache() -> None:
    """Expired rate-limit counters (core/ratelimit.py: purge_expired)."""
    ratelimit.purge_expired()
