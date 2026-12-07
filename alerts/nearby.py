"""Emails to the owner of a lost report about found and spotted reports nearby.

The owner ticks a box on the lost form or the edit page
(``NearbyFindsSubscription``). When a found or spotted report is posted,
the lost reports whose owner should hear about it are chosen in two steps:

1. the database keeps active lost reports with the opt-in whose PUBLIC point
   is within NEARBY_FINDS_RADIUS_M of the new report's PUBLIC point
   (``ReportQuerySet.near``, the same filter the list uses), so the email
   reveals nothing about either exact pin;
2. ``should_hear`` decides the rest over plain values: a found or spotted
   report, the same species ("other animal" hears about "other animal", as
   look-alike matching does), dated no more than MATCH_DAYS_BEFORE before
   the loss (the look-alike window's margin), both reports active, the
   owner's address confirmed, and not posted from the owner's own address.

The emails are grouped like radius alerts (``alerts.services.schedule``)
and capped per lost report and day (``capped_due``). They say only that
something was reported nearby; they never claim it is the same animal.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings

from contacts.models import PosterContact
from jobs import grouped
from messaging.models import email_hash
from reports.geo import METRES_PER_KM
from reports.models import Report, ReportType, Status

from . import services
from .models import NearbyFindsSubscription, PendingNearbyFind

FIND_TYPES = (ReportType.FOUND, ReportType.SPOTTED)
DAILY_WINDOW = timedelta(hours=24)


@dataclass(frozen=True)
class FindFacts:
    report_type: str
    species: str
    status: str  # the effective status
    event_at: datetime
    poster: str | None  # email_hash of the poster's address


@dataclass(frozen=True)
class LostFacts:
    species: str
    status: str
    event_at: datetime
    owner: str | None
    opted_in: bool
    confirmed: bool


def should_hear(find: FindFacts, lost: LostFacts, days_before: float) -> bool:
    """Whether the owner of ``lost`` gets an email about ``find`` (distance aside)."""
    return (
        find.report_type in FIND_TYPES
        and find.status == Status.ACTIVE
        and lost.status == Status.ACTIVE
        and lost.opted_in
        and lost.confirmed
        and find.species == lost.species
        and find.event_at >= lost.event_at - timedelta(days=days_before)
        and (find.poster is None or find.poster != lost.owner)
    )


def capped_due(
    due: datetime, window_started_at: datetime | None, sent_in_window: int, limit: int
) -> datetime:
    """``due``, or the end of the 24-hour window if its limit is already used up."""
    if window_started_at is None or sent_in_window < limit:
        return due
    return max(due, window_started_at + DAILY_WINDOW)


def turn_on(report: Report) -> None:
    if report.report_type == ReportType.LOST:
        NearbyFindsSubscription.objects.get_or_create(report=report)


def turn_off(report: Report) -> None:
    NearbyFindsSubscription.objects.filter(report=report).delete()


def is_on(report: Report) -> bool:
    return NearbyFindsSubscription.objects.filter(report=report).exists()


def _contacts(report_ids) -> dict[int, PosterContact]:
    return {
        c.report_id: c
        for c in PosterContact.objects.filter(report_id__in=report_ids).only(
            "report_id", "email", "email_confirmed_at"
        )
    }


def _hash(contact: PosterContact | None) -> str | None:
    return email_hash(contact.email) if contact else None


def owners_to_tell(find: Report) -> list[NearbyFindsSubscription]:
    """The subscriptions of lost reports whose owner should hear about ``find``."""
    if find.report_type not in FIND_TYPES:
        return []
    subscriptions = {
        s.report_id: s
        for s in NearbyFindsSubscription.objects.filter(
            report__in=Report.objects.currently_active()
            .near(find.public_location, settings.NEARBY_FINDS_RADIUS_M / METRES_PER_KM)
            .filter(report_type=ReportType.LOST, species=find.species)
        ).select_related("report")
    }
    contacts = _contacts([find.pk, *subscriptions])
    facts = FindFacts(
        report_type=find.report_type,
        species=find.species,
        status=find.effective_status,
        event_at=find.event_at,
        poster=_hash(contacts.get(find.pk)),
    )
    chosen = []
    for report_id, subscription in sorted(subscriptions.items()):
        lost, contact = subscription.report, contacts.get(report_id)
        owner = LostFacts(
            species=lost.species,
            status=lost.effective_status,
            event_at=lost.event_at,
            owner=_hash(contact),
            opted_in=True,
            confirmed=bool(contact and contact.email_confirmed_at),
        )
        if should_hear(facts, owner, settings.MATCH_DAYS_BEFORE):
            chosen.append(subscription)
    return chosen


def queue_find(find: Report) -> int:
    """Add a new found or spotted report to every interested owner's next email."""
    chosen = owners_to_tell(find)
    for subscription in chosen:
        PendingNearbyFind.objects.get_or_create(subscription=subscription, report=find)
        schedule(subscription)
    return len(chosen)


def queue_finds_from_before_confirmation(lost: Report) -> int:
    """At the moment the owner confirms their address: queue the finds
    posted since they asked to hear about them, which ``queue_find`` skipped
    because the address was not confirmed yet. Finds already queued are
    not queued twice."""
    subscription = NearbyFindsSubscription.objects.filter(report=lost).first()
    if subscription is None:
        return 0
    finds = (
        Report.objects.currently_active()
        .near(lost.public_location, settings.NEARBY_FINDS_RADIUS_M / METRES_PER_KM)
        .filter(
            report_type__in=FIND_TYPES,
            species=lost.species,
            created_at__gte=subscription.created_at,
        )
        .order_by("pk")
    )
    queued = 0
    for find in finds:
        if any(s.pk == subscription.pk for s in owners_to_tell(find)):
            PendingNearbyFind.objects.get_or_create(subscription=subscription, report=find)
            queued += 1
    if queued:
        schedule(subscription)
    return queued


def schedule(subscription: NearbyFindsSubscription) -> None:
    due = capped_due(
        services.due_after_interval(subscription.last_notified_at),
        subscription.window_started_at,
        subscription.sent_in_window,
        settings.NEARBY_FINDS_DAILY_LIMIT,
    )
    grouped.schedule(subscription, due, "alerts.send_nearby_finds", subscription_id=subscription.pk)


def count_sent(subscription: NearbyFindsSubscription, now: datetime) -> list[str]:
    """Record one more email in the daily window; returns the fields changed."""
    if subscription.window_started_at is None or (
        subscription.window_started_at + DAILY_WINDOW <= now
    ):
        subscription.window_started_at = now
        subscription.sent_in_window = 0
    subscription.sent_in_window += 1
    subscription.last_notified_at = now
    return ["window_started_at", "sent_in_window", "last_notified_at"]


def owner_still_listening(subscription: NearbyFindsSubscription) -> PosterContact | None:
    """The owner's contact while the lost report is active and their address confirmed."""
    lost = subscription.report
    if lost.effective_status != Status.ACTIVE:
        return None
    return PosterContact.objects.filter(report=lost, email_confirmed_at__isnull=False).first()
