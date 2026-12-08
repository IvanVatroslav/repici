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
raw token. A signed link carries the report's public id, the action and the
report's ``reminder_links_run`` when it was sent, and can do nothing but that
one action. It stops working after ``NUDGE_LINK_MAX_AGE_DAYS``, and when the
run moves on: the report is made active again (``Report.reactivate``) or
fresh links are asked for its address (reports.tasks). Opening it (GET) only
shows a confirmation page; the change happens on the POST from that page,
because mail scanners open links in emails.
"""

import logging

from django.conf import settings

from core.dates import SECONDS_PER_DAY
from core.links import sign, unsign
from jobs.queue import enqueue

logger = logging.getLogger(__name__)

ACTION_SALT = "reports.nudge-action.v1"
EXTEND = "extend"
RESOLVE = "resolve"
ACTIONS = (EXTEND, RESOLVE)


# What a reminder link is worth (check_action_token).
VALID = "valid"
DEAD = "dead"  # ours, for this report and action, but expired or from an earlier run
FORGED = "forged"  # not signed by us, or for another report or action


def action_token(public_id: str, action: str, run: int) -> str:
    return sign({"r": public_id, "a": action, "n": run}, ACTION_SALT)


def check_action_token(token: str, public_id: str, action: str, run: int) -> str:
    """VALID, DEAD or FORGED for a link opened on ``public_id`` and ``action``
    while the report's ``reminder_links_run`` is ``run``."""
    # Read without an age limit first, to tell our own old link from a forged one.
    data = unsign(token, ACTION_SALT)
    if data is None or data.get("r") != public_id or data.get("a") != action:
        return FORGED
    max_age = settings.NUDGE_LINK_MAX_AGE_DAYS * SECONDS_PER_DAY
    if data.get("n") != run or unsign(token, ACTION_SALT, max_age=max_age) is None:
        return DEAD
    return VALID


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
