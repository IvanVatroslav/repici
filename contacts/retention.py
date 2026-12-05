"""Retention for poster contact records and the report's private data.

CONTACT_RETENTION_DAYS after a report ended (reports/retention.py: resolved,
past its date or taken off public pages, whatever its status), its contact
record (email, phone, consents, link token) is deleted and its other private
fields (microchip number, secret mark) are cleared, because nothing needs
them any more. A public report stays as an anonymous archive entry. A report
that is not public (hidden, or being checked) has no archive entry to keep,
so its photos are deleted too.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from adapters.storage import delete_quietly
from reports.models import NOT_PUBLIC_STATUSES, Photo, Report
from reports.retention import ended_before

from .models import PosterContact


def purge_old_contacts(now=None) -> int:
    now = now or timezone.now()
    cutoff = now - timedelta(days=settings.CONTACT_RETENTION_DAYS)
    finished = Report.objects.filter(ended_before(cutoff))
    with transaction.atomic():
        deleted, _ = PosterContact.objects.filter(report__in=finished.values("pk")).delete()
        finished.exclude(microchip_number="", secret_mark="").update(
            microchip_number="", secret_mark="", updated_at=now
        )
        _delete_photos(finished.filter(status__in=NOT_PUBLIC_STATUSES))
    return deleted


def _delete_photos(reports) -> None:
    """Delete the photos of these reports, rows now and files once committed."""
    photos = Photo.objects.filter(report__in=reports.values("pk"))
    names = [name for pair in photos.values_list("image", "thumbnail") for name in pair]
    photos.delete()
    transaction.on_commit(lambda: [delete_quietly(name) for name in names])
