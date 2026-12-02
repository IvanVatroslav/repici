"""Reminder emails ("nudges") to the poster of a lost report.

Four reminders are queued when a lost report is posted, at the delays in
``NUDGE_DELAYS_SECONDS`` (days 1, 3, 7 and 30 by default). Each one is sent
only if, when it is due, the report is still active and the poster has
confirmed their address (see reports.tasks.send_nudge).

Each email has two action links, "still looking" (extend) and "home"
(resolve). They are signed with Django's signing framework, not the owner's
magic-link token: the owner token is stored only as a hash and every new
owner email rotates it, so putting it in reminders would either need a
rotation (breaking the link in the "report published" email) or storing the
raw token. A signed link carries only the report's public id and the action,
expires after ``NUDGE_LINK_MAX_AGE_DAYS`` and can do nothing but that one
action. Opening it (GET) only shows a confirmation page; the change happens
on the POST from that page, because mail scanners open links in emails.
"""

import logging

from django.conf import settings
from django.core import signing

from jobs.queue import enqueue

logger = logging.getLogger(__name__)

ACTION_SALT = "reports.nudge-action.v1"
EXTEND = "extend"
RESOLVE = "resolve"
ACTIONS = (EXTEND, RESOLVE)


def action_token(public_id: str, action: str) -> str:
    return signing.dumps({"r": public_id, "a": action}, salt=ACTION_SALT, compress=True)


def action_token_ok(token: str, public_id: str, action: str) -> bool:
    try:
        data = signing.loads(
            token, salt=ACTION_SALT, max_age=settings.NUDGE_LINK_MAX_AGE_DAYS * 24 * 3600
        )
    except signing.BadSignature:  # also covers SignatureExpired
        return False
    return isinstance(data, dict) and data.get("r") == public_id and data.get("a") == action


def schedule(report) -> None:
    """Queue the reminders for a newly posted lost report."""
    if report.report_type != "lost":
        return
    if settings.JOBS_RUN_INLINE:
        # Inline mode ignores delays, so every reminder would go out at once
        # (and be skipped, as nobody has confirmed their address yet).
        return
    for number, delay in enumerate(settings.NUDGE_DELAYS_SECONDS, start=1):
        try:
            enqueue("reports.send_nudge", delay_seconds=delay, report_id=report.pk, number=number)
        except Exception:
            logger.exception("Could not queue reminder %s for report %s", number, report.public_id)
