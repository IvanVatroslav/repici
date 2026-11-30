"""Retention for poster contact records.

CONTACT_RETENTION_DAYS after a report is resolved or expired, its contact
record (email, phone, consents, link token) is deleted. The report stays as an
anonymous archive entry; its other private fields (microchip number, secret
mark) are cleared at the same time because nothing needs them any more.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from reports.models import Report, Status

from .models import PosterContact


def finished_before(cutoff) -> Q:
    return Q(status=Status.RESOLVED, resolved_at__lte=cutoff) | Q(
        status__in=[Status.ACTIVE, Status.EXPIRED], expires_at__lte=cutoff
    )


def purge_old_contacts(now=None) -> int:
    now = now or timezone.now()
    cutoff = now - timedelta(days=settings.CONTACT_RETENTION_DAYS)
    finished = Report.objects.filter(finished_before(cutoff))
    with transaction.atomic():
        deleted, _ = PosterContact.objects.filter(report__in=finished.values("pk")).delete()
        finished.exclude(microchip_number="", secret_mark="").update(
            microchip_number="", secret_mark="", updated_at=now
        )
    return deleted
