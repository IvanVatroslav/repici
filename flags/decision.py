"""When flags take a report off public pages, and what a restored report becomes.

Pure functions: flags/services.py reads the rows and applies the answer.
Why these rules: docs/DECISIONS.md, "Flagging a report".
"""

from collections.abc import Iterable
from datetime import datetime

from reports.models import Status


def should_hide(open_network_keys: Iterable[str], cleared: bool, threshold: int) -> bool:
    """Whether a public report goes to "being checked".

    ``open_network_keys`` are the networks of the flags no moderator has
    decided yet; the same network counts once. ``cleared`` is true once a
    moderator has looked at the report and kept it: from then on flags only
    reach the moderator. A threshold below 1 turns hiding off.
    """
    if cleared or threshold < 1:
        return False
    return len(set(open_network_keys)) >= threshold


def restored_status(resolved_at: datetime | None) -> str:
    """The status a kept report goes back to.

    A report its owner marked resolved stays resolved. Anything else is
    active again; if its date has passed meanwhile it reads as expired
    (Report.effective_status).
    """
    return Status.RESOLVED if resolved_at is not None else Status.ACTIVE
