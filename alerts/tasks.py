"""Background tasks for radius alerts (registered with the Postgres job queue)."""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone, translation

from adapters.email import send_templated
from core.links import absolute
from jobs.queue import enqueue, periodic, task
from reports.models import Report
from reports.public import public_queryset, to_public

from . import links, nearby, services
from .models import AlertSubscription, NearbyFindsSubscription

# A delayed job may start a moment before its due time.
DUE_TOLERANCE = timedelta(seconds=5)


@task("alerts.send_confirmation")
def send_confirmation(subscription_id: int) -> None:
    """The one email an unconfirmed subscription ever gets.

    The token is stored in the same transaction as the email is sent, so if
    sending fails the "sent" mark is rolled back and the job's retry sends it.
    """
    with transaction.atomic():
        subscription = (
            AlertSubscription.objects.select_for_update()
            .filter(pk=subscription_id, confirmed_at__isnull=True, confirm_sent_at__isnull=True)
            .first()
        )
        if subscription is None:
            return  # deleted, already confirmed, or already sent (the job ran twice)
        token = subscription.rotate_confirm_token()
        with translation.override(subscription.language or settings.LANGUAGE_CODE):
            send_templated(
                subscription.email,
                "emails/alert_confirm_subject.txt",
                "emails/alert_confirm.txt",
                {
                    "confirm_url": links.confirm_url(subscription.public_id, token),
                    "radius": subscription.radius_label,
                    "species": subscription.get_species_display(),
                    "unconfirmed_days": settings.ALERT_UNCONFIRMED_DAYS,
                },
            )


@task("alerts.match_report")
def match_report(report_id: int) -> None:
    """Radius alerts for a new report, and emails to owners of lost reports nearby."""
    report = Report.objects.filter(pk=report_id).first()
    if report is not None:
        services.queue_report(report)
        nearby.queue_find(report)


@task("alerts.send_alert")
def send_alert(subscription_id: int) -> None:
    """Send one email with every pending report that is still public and active."""
    now = timezone.now()
    with transaction.atomic():
        subscription = (
            AlertSubscription.objects.select_for_update(skip_locked=True)
            .filter(
                pk=subscription_id,
                confirmed_at__isnull=False,
                notify_due_at__lte=now + DUE_TOLERANCE,
            )
            .first()
        )
        if subscription is None:
            return  # not due yet (the periodic sweep sends it later), taken or gone
        subscription.notify_due_at = None
        fields = ["notify_due_at"]
        pending = list(subscription.pending.values_list("pk", "report_id"))
        reports = [
            to_public(r)
            for r in public_queryset(
                Report.objects.filter(pk__in=[report_id for _pk, report_id in pending])
            )
            .currently_active()
            .order_by("created_at", "id")
        ]
        if reports:
            unsubscribe_url = links.unsubscribe_url(subscription.public_id)
            with translation.override(subscription.language or settings.LANGUAGE_CODE):
                send_templated(
                    subscription.email,
                    "emails/alert_subject.txt",
                    "emails/alert.txt",
                    {
                        "reports": [{"report": r, "url": absolute(r.url)} for r in reports],
                        "radius": subscription.radius_label,
                        "unsubscribe_url": unsubscribe_url,
                    },
                    # Mail apps show their own "unsubscribe" for this; it opens
                    # the same confirmation page as the link in the text. No
                    # List-Unsubscribe-Post: the stop page needs the button
                    # press (a CSRF-protected form), not RFC 8058's one-click POST.
                    headers={"List-Unsubscribe": f"<{unsubscribe_url}>"},
                )
            subscription.last_notified_at = now
            fields.append("last_notified_at")
        subscription.pending.filter(pk__in=[pk for pk, _report_id in pending]).delete()
        subscription.save(update_fields=fields)


@periodic("alerts.send_due_alerts", every_seconds=60)
def send_due_alerts() -> None:
    """Pick up grouped alerts whose interval has passed."""
    due = AlertSubscription.objects.filter(notify_due_at__lte=timezone.now()).values_list(
        "pk", flat=True
    )
    for pk in due[:500]:
        enqueue("alerts.send_alert", subscription_id=pk)


@task("alerts.send_nearby_finds")
def send_nearby_finds(subscription_id: int) -> None:
    """One email to a lost report's owner with every pending find still public and active.

    Nothing is sent, and the pending finds are dropped, once the lost report
    is no longer active or its owner's address is not confirmed.
    """
    now = timezone.now()
    with transaction.atomic():
        subscription = (
            NearbyFindsSubscription.objects.select_for_update(skip_locked=True, of=("self",))
            .select_related("report")
            .filter(pk=subscription_id, notify_due_at__lte=now + DUE_TOLERANCE)
            .first()
        )
        if subscription is None:
            return  # not due yet (the periodic sweep sends it later), taken or gone
        subscription.notify_due_at = None
        fields = ["notify_due_at"]
        pending = list(subscription.pending.values_list("pk", "report_id"))
        contact = nearby.owner_still_listening(subscription)
        finds = []
        if contact is not None:
            finds = [
                to_public(r)
                for r in public_queryset(
                    Report.objects.filter(pk__in=[report_id for _pk, report_id in pending])
                )
                .currently_active()
                .order_by("created_at", "id")
            ]
        if finds:
            lost = to_public(subscription.report)
            stop_url = links.nearby_stop_url(subscription.public_id)
            with translation.override(subscription.report.language or settings.LANGUAGE_CODE):
                send_templated(
                    contact.email,
                    "emails/nearby_finds_subject.txt",
                    "emails/nearby_finds.txt",
                    {
                        "finds": [{"report": r, "url": absolute(r.url)} for r in finds],
                        "species": lost.species,
                        "lost_title": lost.title,
                        "stop_url": stop_url,
                    },
                    # The same stop page as the link in the text (see send_alert).
                    headers={"List-Unsubscribe": f"<{stop_url}>"},
                )
            fields += nearby.count_sent(subscription, now)
        subscription.pending.filter(pk__in=[pk for pk, _report_id in pending]).delete()
        subscription.save(update_fields=fields)


@periodic("alerts.send_due_nearby_finds", every_seconds=60)
def send_due_nearby_finds() -> None:
    """Pick up grouped emails about nearby finds whose time has come."""
    due = NearbyFindsSubscription.objects.filter(notify_due_at__lte=timezone.now()).values_list(
        "pk", flat=True
    )
    for pk in due[:500]:
        enqueue("alerts.send_nearby_finds", subscription_id=pk)


@periodic("alerts.purge_unconfirmed", every_seconds=24 * 3600)
def purge_unconfirmed() -> None:
    services.purge_unconfirmed()
