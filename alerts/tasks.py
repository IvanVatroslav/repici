"""Background tasks for radius alerts (registered with the Postgres job queue)."""

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from adapters.email import Email, send_in_language
from core.dates import SECONDS_PER_DAY, SECONDS_PER_MINUTE
from core.links import absolute
from jobs import grouped
from jobs.queue import enqueue, periodic, task
from messaging import advice
from reports.models import Report
from reports.public import public_queryset, to_public

from . import links, nearby, services
from .models import AlertSubscription, NearbyFindsSubscription

# Alert jobs queued per run; the rest wait for the next run.
ALERT_BATCH = 500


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
        send_in_language(
            subscription.language,
            lambda: Email(
                subscription.email,
                "emails/alert_confirm_subject.txt",
                "emails/alert_confirm.txt",
                {
                    "confirm_url": links.confirm_url(subscription.public_id, token),
                    "radius": subscription.radius_label,
                    "species": subscription.get_species_display(),
                    "unconfirmed_days": settings.ALERT_UNCONFIRMED_DAYS,
                },
            ),
        )


@task("alerts.match_report")
def match_report(report_id: int) -> None:
    """Radius alerts for a new report, and emails to owners of lost reports nearby."""
    report = Report.objects.filter(pk=report_id).first()
    if report is not None:
        services.queue_report(report)
        nearby.queue_find(report)


def _active(report_ids) -> list[Report]:
    """The reports still public and active, oldest first. Made public
    (``to_public``) only inside the email's language."""
    return list(
        public_queryset(Report.objects.filter(pk__in=report_ids))
        .currently_active()
        .order_by("created_at", "id")
    )


def _listed(reports: list[Report]) -> list[dict]:
    """The reports of an email as their public parts, with their addresses."""
    listed = []
    for report in reports:
        public = to_public(report)
        listed.append({"report": public, "url": absolute(public.url)})
    return listed


def _alert_email(subscription: AlertSubscription, reports: list[Report]) -> Email:
    unsubscribe_url = links.unsubscribe_url(subscription.public_id)
    return Email(
        subscription.email,
        "emails/alert_subject.txt",
        "emails/alert.txt",
        {
            "reports": _listed(reports),
            "radius": subscription.radius_label,
            "unsubscribe_url": unsubscribe_url,
            # Subscribers are never told "never pay": they may find an animal.
            "safety": advice.LINES[advice.HELPER],
        },
        # Mail apps show their own "unsubscribe" for this; it opens the same
        # confirmation page as the link in the text. No List-Unsubscribe-Post:
        # the stop page needs the button press (a CSRF-protected form), not
        # RFC 8058's one-click POST.
        headers={"List-Unsubscribe": f"<{unsubscribe_url}>"},
    )


def _email_alert(subscription: AlertSubscription, pending: list, now) -> list[str]:
    """Email the pending reports still worth telling; returns the fields changed."""
    fields = []
    reports = _active([report_id for _pk, report_id in pending])
    if reports:
        send_in_language(subscription.language, lambda: _alert_email(subscription, reports))
        subscription.last_notified_at = now
        fields.append("last_notified_at")
    subscription.pending.filter(pk__in=[pk for pk, _report_id in pending]).delete()
    return fields


@task("alerts.send_alert")
def send_alert(subscription_id: int) -> None:
    """Send one email with every pending report that is still public and active.

    Grouped (jobs/grouped.py): no row lock is held while sending, and a
    report that arrived meanwhile is scheduled afterwards.
    """
    now = timezone.now()
    subscription = grouped.take(
        AlertSubscription.objects.filter(pk=subscription_id, confirmed_at__isnull=False), now
    )
    if subscription is None:
        return  # not due yet (the periodic sweep sends it later), being sent, or gone
    pending = list(subscription.pending.values_list("pk", "report_id"))
    grouped.send_and_finish(subscription, lambda: _email_alert(subscription, pending, now))
    if subscription.pending.exists():
        services.schedule(subscription)


@periodic("alerts.send_due_alerts", every_seconds=SECONDS_PER_MINUTE)
def send_due_alerts() -> None:
    """Pick up grouped alerts whose interval has passed."""
    due = AlertSubscription.objects.filter(notify_due_at__lte=timezone.now()).values_list(
        "pk", flat=True
    )
    for pk in due[:ALERT_BATCH]:
        enqueue("alerts.send_alert", subscription_id=pk)


@task("alerts.send_nearby_finds")
def send_nearby_finds(subscription_id: int) -> None:
    """One email to a lost report's owner with every pending find still public and active.

    Nothing is sent, and the pending finds are dropped, once the lost report
    is no longer active or its owner's address is not confirmed. Grouped
    like send_alert.
    """
    now = timezone.now()
    subscription = grouped.take(
        NearbyFindsSubscription.objects.select_related("report").filter(pk=subscription_id), now
    )
    if subscription is None:
        return  # not due yet (the periodic sweep sends it later), being sent, or gone
    pending = list(subscription.pending.values_list("pk", "report_id"))
    grouped.send_and_finish(subscription, lambda: _email_nearby_finds(subscription, pending, now))
    if subscription.pending.exists():
        nearby.schedule(subscription)


def _email_nearby_finds(subscription: NearbyFindsSubscription, pending: list, now) -> list[str]:
    """Email the pending finds still worth telling; returns the fields changed."""
    fields = []
    contact = nearby.owner_still_listening(subscription)
    finds = [] if contact is None else _active([report_id for _pk, report_id in pending])
    if finds:
        send_in_language(
            subscription.report.language,
            lambda: _nearby_finds_email(subscription, contact.email, finds),
        )
        fields += nearby.count_sent(subscription, now)
    subscription.pending.filter(pk__in=[pk for pk, _report_id in pending]).delete()
    return fields


def _nearby_finds_email(
    subscription: NearbyFindsSubscription, address: str, finds: list[Report]
) -> Email:
    lost = to_public(subscription.report)
    stop_url = links.nearby_stop_url(subscription.public_id)
    return Email(
        address,
        "emails/nearby_finds_subject.txt",
        "emails/nearby_finds.txt",
        {
            "finds": _listed(finds),
            "species": lost.species,
            "lost_title": lost.title,
            "stop_url": stop_url,
            # With one find no longer alive among them, no "ask for a fresh photo".
            "safety": advice.LINES[
                advice.GRIEVING_OWNER if any(find.is_dead for find in finds) else advice.OWNER
            ],
        },
        # The same stop page as the link in the text (see _alert_email).
        headers={"List-Unsubscribe": f"<{stop_url}>"},
    )


@periodic("alerts.send_due_nearby_finds", every_seconds=SECONDS_PER_MINUTE)
def send_due_nearby_finds() -> None:
    """Pick up grouped emails about nearby finds whose time has come."""
    due = NearbyFindsSubscription.objects.filter(notify_due_at__lte=timezone.now()).values_list(
        "pk", flat=True
    )
    for pk in due[:ALERT_BATCH]:
        enqueue("alerts.send_nearby_finds", subscription_id=pk)


@periodic("alerts.purge_unconfirmed", every_seconds=SECONDS_PER_DAY)
def purge_unconfirmed() -> None:
    services.purge_unconfirmed()
