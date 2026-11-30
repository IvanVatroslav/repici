"""Fixed-window rate limiting on top of Django's cache.

Approximate by design (cache increments are not strictly atomic on every
backend); it is a brake on abuse, not an accounting system.
"""

import hashlib
import time

from django.core.cache import cache


def _key(scope: str, ident: str, window: int) -> str:
    bucket = int(time.time()) // window
    digest = hashlib.sha256(ident.encode()).hexdigest()[:32]
    return f"rl:{scope}:{digest}:{bucket}"


def is_limited(scope: str, ident: str, limit: int, window: int) -> bool:
    return (cache.get(_key(scope, ident, window)) or 0) >= limit


def record(scope: str, ident: str, window: int) -> int:
    key = _key(scope, ident, window)
    if cache.add(key, 1, timeout=window + 5):
        return 1
    try:
        return cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=window + 5)
        return 1
