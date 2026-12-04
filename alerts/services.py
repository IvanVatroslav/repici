"""Sign-up, confirmation, matching and retention for radius alerts."""

import logging
import math
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from contacts.models import PosterContact
from jobs.queue import enqueue
from messaging.models import email_hash
from reports.models import Report, Status

from .models import AlertSubscription, PendingAlert, SpeciesFilter

logger = logging.getLogger(__name__)


def sign_up(*, email: str, point, radius_m: int, species: str, language: str) -> None:
    """Store an unconfirmed subscription and queue its one confirmation email.

    Does nothing when the address already has an unconfirmed subscription:
    the caller shows the same page either way, so the form reveals nothing
    about an address. An address whose subscriptions are all confirmed can
    add another place; that one needs its own confirmation.
    """
    key = email_hash(email)
    if AlertSubscription.objects.filter(email_hash=key, confirmed_at__isnull=True).exists():
        return
    try:
        with transaction.atomic():
            subscription = AlertSubscription.objects.create(
                email=email.strip(),
                email_hash=key,
                point=point,
                radius_m=radius_m,
                species=species,
                language=language[:8],
                consent_at=timezone.now(),
            )
    except IntegrityError:
        return  # a second sign-up with the same address won the race
    enqueue("alerts.send_confirmation", subscription_id=subscription.pk)


def confirm(subscription: AlertSubscription) -> None:
    if subscription.confirmed_at is None:
        subscription.confirmed_at = timezone.now()
        subscription.save(update_fields=["confirmed_at"])


def matching_subscriptions(report: Report):
    """Confirmed subscriptions that want this report, one per address.

    The circle is tested against the report's PUBLIC point, never the exact
    pin. The poster's own subscriptions are left out.
    """
    filters = SpeciesFilter.matching(report.species)
    if not filters:
        return []
    subscriptions = (
        AlertSubscription.objects.filter(
            confirmed_at__isnull=False,
            species__in=filters,
            point__dwithin=(report.public_location, F("radius_m")),
        )
        .only("pk", "email_hash", "notify_due_at", "last_notified_at")
        .order_by("pk")
    )
    contact = PosterContact.objects.filter(report=report).only("email").first()
    poster = email_hash(contact.email) if contact else None
    seen, chosen = {poster}, []
    for subscription in subscriptions:
        if subscription.email_hash in seen:
            continue
        seen.add(subscription.email_hash)
        chosen.append(subscription)
    return chosen


def queue_report(report: Report) -> int:
    """Add a new report to every matching subscription's next alert email."""
    if report.effective_status != Status.ACTIVE:
        return 0
    chosen = matching_subscriptions(report)
    for subscription in chosen:
        PendingAlert.objects.get_or_create(subscription=subscription, report=report)
        schedule(subscription)
    return len(chosen)


def schedule(subscription: AlertSubscription) -> None:
    """Queue a grouped alert email, like messaging.services.schedule_notification.

    If one is already pending, the new report simply goes out with it.
    Otherwise it is due now, or when ALERT_MIN_INTERVAL_SECONDS since the
    last alert email have passed.
    """
    due = due_after_interval(subscription.last_notified_at, timezone.now())
    claim_and_queue(subscription, due, "alerts.send_alert")


def due_after_interval(last_notified_at, now):
    """Now, or ALERT_MIN_INTERVAL_SECONDS after the last grouped email if that is later."""
    interval = timedelta(seconds=settings.ALERT_MIN_INTERVAL_SECONDS)
    if last_notified_at and last_notified_at + interval > now:
        return last_notified_at + interval
    return now


def claim_and_queue(subscription, due, task_name: str) -> None:
    """Mark the grouped email as due and queue its job, unless one is already pending.

    ``subscription`` is an ``AlertSubscription`` or a ``NearbyFindsSubscription``;
    both have ``notify_due_at`` and a task that takes ``subscription_id``.
    """
    claimed = (
        type(subscription)
        .objects.filter(pk=subscription.pk, notify_due_at__isnull=True)
        .update(notify_due_at=due)
    )
    if claimed:
        delay = max(0, math.ceil((due - timezone.now()).total_seconds()))
        enqueue(task_name, subscription_id=subscription.pk, delay_seconds=delay)


def purge_unconfirmed() -> int:
    """Delete subscriptions nobody confirmed within ALERT_UNCONFIRMED_DAYS."""
    cutoff = timezone.now() - timedelta(days=settings.ALERT_UNCONFIRMED_DAYS)
    deleted, _ = AlertSubscription.objects.filter(
        confirmed_at__isnull=True, created_at__lt=cutoff
    ).delete()
    return deleted
