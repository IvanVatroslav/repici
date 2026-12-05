"""When a report ended, for every retention clean-up.

One rule for all of them (conversations, contact records, the photos of a
report that is not public, flags): a report ended on the earliest of the
day it was resolved, the day its date passed (``expires_at``) and the day
it went off public pages (``taken_down_at``: hidden, or being checked after
flags). The status does not stop the clock, so a hidden report, or one
waiting for a moderator, is cleaned up on the same schedule as any other.
Each clean-up counts its own number of days from that moment.
"""

from django.db.models import Q


def ended_before(cutoff, field_prefix: str = "") -> Q:
    """Reports (or, with ``field_prefix="report__"``, rows of a report) that
    ended at or before ``cutoff``."""
    return (
        Q(**{f"{field_prefix}resolved_at__lte": cutoff})
        | Q(**{f"{field_prefix}expires_at__lte": cutoff})
        | Q(**{f"{field_prefix}taken_down_at__lte": cutoff})
    )
