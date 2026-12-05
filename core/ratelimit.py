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

The identifiers (a visitor's network, an email address) are never stored:
a counter's key is an HMAC with the site's secret, because a plain hash of
an IPv4 address is undone by trying all four billion of them.
"""

import math
import time

from django.conf import settings
from django.core.cache import cache, caches
from django.core.cache.backends.db import DatabaseCache
from django.db import connections, router
from django.utils import timezone
from django.utils.crypto import salted_hmac

KEY_SALT = "core.ratelimit.v1"


def _base(scope: str, ident: str) -> str:
    digest = salted_hmac(KEY_SALT, f"{scope}:{ident}", algorithm="sha256").hexdigest()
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


def purge_expired() -> int:
    """Delete expired rows of the database cache. Returns how many.

    Django's database cache deletes an expired row only when that same key
    is read again, or when the table holds more than MAX_ENTRIES rows. A
    counter's key names its window, so an old window is never read again,
    and every cache write counts the whole table (SELECT COUNT(*)). Without
    this the table would grow towards MAX_ENTRIES and every write would get
    slower. Other cache backends expire entries themselves.
    """
    if not isinstance(caches["default"], DatabaseCache):
        return 0
    db = router.db_for_write(caches["default"].cache_model_class)
    connection = connections[db]
    quote = connection.ops.quote_name
    table = quote(settings.CACHES["default"]["LOCATION"])
    # The same comparison as Django's own cull of expired rows.
    now = connection.ops.adapt_datetimefield_value(timezone.now().replace(microsecond=0))
    with connection.cursor() as cursor:
        cursor.execute(f"DELETE FROM {table} WHERE {quote('expires')} < %s", [now])  # noqa: S608 (quoted table name from settings)
        return cursor.rowcount
