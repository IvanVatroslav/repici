"""Rate limiting on top of Django's cache.

Each (scope, identifier) pair has its own window: it opens at the first
recorded hit and lasts ``window`` seconds, then the count starts again. The
windows are not tied to the clock, so a limit "per hour" or "per day" means
the same at 23:59 as at noon.

Every counter's lifetime is set explicitly. Django's database cache (the
default here) implements ``incr()`` as a get and a set with the cache's
default timeout (five minutes), so without ``touch()`` a counter would
vanish five minutes after its second hit and anyone pacing their requests
would never reach a limit.

Approximate by design (cache increments are not strictly atomic on every
backend); it is a brake on abuse, not an accounting system.
"""

import hashlib
import math
import time

from django.core.cache import cache


def _base(scope: str, ident: str) -> str:
    digest = hashlib.sha256(ident.encode()).hexdigest()[:32]
    return f"rl:{scope}:{digest}"


def _open_window(base: str, window: int) -> float | None:
    """The start time of the window in progress, or None if there is none."""
    start = cache.get(f"{base}:start")
    if start is None or start + window <= time.time():
        return None
    return start


def is_limited(scope: str, ident: str, limit: int, window: int) -> bool:
    base = _base(scope, ident)
    start = _open_window(base, window)
    if start is None:
        return False
    return (cache.get(f"{base}:{start!r}") or 0) >= limit


def record(scope: str, ident: str, window: int) -> int:
    base = _base(scope, ident)
    now = time.time()
    start = _open_window(base, window)
    if start is None:
        # The first hit opens a new window. A racing request may have opened
        # it a moment earlier; then its start is used.
        start_key = f"{base}:start"
        if cache.add(start_key, now, timeout=window):
            start = now
        else:
            start = cache.get(start_key)
            if start is None or start + window <= now:
                cache.set(start_key, now, timeout=window)
                start = now
    count_key = f"{base}:{start!r}"
    left = max(1, math.ceil(start + window - now))
    if cache.add(count_key, 1, timeout=left):
        return 1
    try:
        count = cache.incr(count_key)
    except ValueError:  # expired between add() and incr()
        cache.set(count_key, 1, timeout=left)
        return 1
    # incr() may have reset the lifetime to the cache's default; put it back.
    cache.touch(count_key, left)
    return count
