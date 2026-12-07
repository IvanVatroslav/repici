"""Background tasks for the person who runs the site (registered with the job queue)."""

from django.conf import settings
from django.urls import reverse
from django.utils import timezone, translation

from adapters.email import send_templated
from core.dates import SECONDS_PER_MINUTE
from core.links import absolute
from jobs import grouped
from jobs.queue import enqueue, periodic, task

from .models import ONLY_ROW, OperatorNotice, WorkerHeartbeat
from .notice import SEND_TASK, interval
from .waiting import waiting_counts


def _email_waiting(notice: OperatorNotice) -> list[str]:
    """Email the counts if anything waits now; returns the fields changed.

    Only numbers and links into the admin: a mailbox is outside the site's
    retention, so no report text, name, address, message or photo."""
    counts = waiting_counts()
    if not any(counts.values()):
        return []
    with translation.override(settings.LANGUAGE_CODE):
        send_templated(
            settings.OPERATOR_EMAIL,
            "emails/operator_waiting_subject.txt",
            "emails/operator_waiting.txt",
            {
                **counts,
                "flags_url": absolute(reverse("admin:flags_reportflag_changelist")),
                "conversations_url": absolute(
                    reverse("admin:messaging_conversation_changelist") + "?is_flagged__exact=1"
                ),
                "admin_url": absolute(reverse("admin:index")),
            },
        )
    notice.last_sent_at = timezone.now()
    return ["last_sent_at"]


@task(SEND_TASK)
def send_waiting_notice() -> None:
    """The grouped "something waits for you" email (operations/notice.py)."""
    if not settings.OPERATOR_EMAIL:
        return
    taken_at = timezone.now()
    notice = grouped.take(OperatorNotice.objects.filter(pk=ONLY_ROW), taken_at)
    if notice is None:
        return  # not due yet (the sweep sends it later) or being sent
    grouped.send_and_finish(notice, lambda: _email_waiting(notice))
    # Something that started to wait while this was sending found the row
    # claimed and was not scheduled: schedule it now.
    notice.refresh_from_db()
    if notice.last_event_at and notice.last_event_at > taken_at:
        now = timezone.now()
        grouped.schedule(
            notice, grouped.due_after_interval(notice.last_sent_at, now, interval()), SEND_TASK
        )


@periodic("operations.send_due_waiting_notice", every_seconds=SECONDS_PER_MINUTE)
def send_due_waiting_notice() -> None:
    """Pick up the grouped email when its time has passed, in case its job was lost."""
    if OperatorNotice.objects.filter(pk=ONLY_ROW, notify_due_at__lte=timezone.now()).exists():
        enqueue(SEND_TASK)


@periodic("operations.record_heartbeat", every_seconds=SECONDS_PER_MINUTE)
def record_heartbeat() -> None:
    """The health address (operations/views.py) reads this to tell that a
    worker still runs its periodic tasks."""
    WorkerHeartbeat.objects.filter(pk=ONLY_ROW).update(beat_at=timezone.now())
