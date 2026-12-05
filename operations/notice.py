"""Queue the grouped "something waits for you" email to OPERATOR_EMAIL.

Called where a report goes to "being checked" (reports.services.put_in_review,
whatever the cause), where a conversation is reported
(messaging.models.Conversation.flag) and where a message is held for a
moderator (messaging.services). Grouped through jobs/grouped.py: at most one
email per OPERATOR_EMAIL_INTERVAL_SECONDS; the job counts what waits when it
sends (operations/tasks.py).
"""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from jobs import grouped

from .models import ONLY_ROW, OperatorNotice

SEND_TASK = "operations.send_waiting_notice"


def interval() -> timedelta:
    return timedelta(seconds=settings.OPERATOR_EMAIL_INTERVAL_SECONDS)


def tell_operator() -> None:
    """Something now waits for a moderator. Runs in the caller's
    transaction, so nothing is queued if that rolls back."""
    if not settings.OPERATOR_EMAIL:
        return
    now = timezone.now()
    OperatorNotice.objects.filter(pk=ONLY_ROW).update(last_event_at=now)
    notice = OperatorNotice.objects.get(pk=ONLY_ROW)
    due = grouped.due_after_interval(notice.last_sent_at, now, interval())
    grouped.schedule(notice, due, SEND_TASK)
