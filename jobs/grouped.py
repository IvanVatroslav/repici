"""Grouped emails: one email for everything that came within an interval.

Message notifications (``messaging.notify``), radius alerts
(``alerts.send_alert``) and finds near a lost report
(``alerts.send_nearby_finds``) share this scheme. Each row (``Participant``,
``AlertSubscription``, ``NearbyFindsSubscription``) has ``notify_due_at``:

* NULL: no email is pending. Something new claims the row (``schedule``):
  it sets the due time and queues the job. If the row is already claimed,
  the new thing goes out with the pending email.
* a time: the email is due then. A periodic sweep in each app queues the
  job for rows whose time has passed, in case a job was lost.
* while the email is being sent, ``take`` has moved the time
  ``SENDING_LEASE`` ahead, so neither a second job nor the sweep sends it
  too. No row lock is held during the send. ``send_and_finish`` sets the
  time to NULL after a send, or gives the due time back when the send
  failed, so the job's retry sends the email.

Something that arrives while the email is being sent finds the row claimed
and is not scheduled, so the job looks again once its "sent" mark is
committed and schedules what it finds (each task does this after
``send_and_finish``). Something that arrives after that commit claims the
row itself. Either way nothing is left without an email.
"""

import math
from collections.abc import Callable
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from .queue import STALE_LOCK, enqueue

# A delayed job may start a moment before its due time.
DUE_TOLERANCE = timedelta(seconds=5)
# Longer than any send (EMAIL_TIMEOUT); after it, the sweep sends the email
# again, for a worker that died while sending. The same wait as for its job.
SENDING_LEASE = STALE_LOCK


def due_after_interval(
    last_sent_at: datetime | None, now: datetime, interval: timedelta
) -> datetime:
    """Now, or ``interval`` after the last grouped email if that is later."""
    if last_sent_at and last_sent_at + interval > now:
        return last_sent_at + interval
    return now


def schedule(row, due: datetime, task_name: str, **payload) -> bool:
    """Mark the row's email as due and queue ``task_name``, unless one is pending.

    Returns whether this call claimed the row.
    """
    claimed = (
        type(row).objects.filter(pk=row.pk, notify_due_at__isnull=True).update(notify_due_at=due)
    )
    if claimed:
        delay = max(0, math.ceil((due - timezone.now()).total_seconds()))
        enqueue(task_name, delay_seconds=delay, **payload)
    return bool(claimed)


def take(queryset, now: datetime):
    """The row of ``queryset`` whose email is due, claimed for sending, or None.

    None when it is not due yet (the sweep queues it later), being sent by
    another job, or gone. The returned object keeps the due time it had.
    """
    with transaction.atomic():
        row = (
            queryset.select_for_update(skip_locked=True, of=("self",))
            .filter(notify_due_at__lte=now + DUE_TOLERANCE)
            .first()
        )
        if row is not None:
            type(row).objects.filter(pk=row.pk).update(notify_due_at=now + SENDING_LEASE)
    return row


def send_and_finish(row, send: Callable[[], list[str]]) -> None:
    """Run ``send``, then save the fields it names and clear ``notify_due_at``.

    If ``send`` raises, the row gets its due time back before the error goes
    on to the job, whose retry then sends the email.
    """
    due, finished = row.notify_due_at, False
    try:
        fields = send()
        row.notify_due_at = None
        row.save(update_fields=[*fields, "notify_due_at"])
        finished = True
    finally:
        if not finished:
            type(row).objects.filter(pk=row.pk).update(notify_due_at=due)
