"""Write operations on reports, kept out of the views."""

import logging

from django.db import transaction
from django.utils import timezone
from django.utils.translation import get_language

from adapters.storage import delete_quietly, save_bytes
from contacts.models import PosterContact
from jobs.queue import enqueue

from .forms import ReportCreateForm
from .geo import make_point
from .models import Photo, Report, photo_upload_path

logger = logging.getLogger(__name__)


def create_report(form: ReportCreateForm) -> Report:
    """Create a report, its photos and its contact record from a valid form."""
    data = form.cleaned_data
    saved_files: list[str] = []
    try:
        with transaction.atomic():
            report = form.save(commit=False)
            report.report_type = form.report_type
            report.language = (get_language() or "hr")[:8]
            form.apply_to(report)
            report.save()

            for position, processed in enumerate(form.processed_photos):
                image_name = save_bytes(photo_upload_path(report.public_id), processed.image_bytes)
                saved_files.append(image_name)
                thumb_name = save_bytes(
                    photo_upload_path(report.public_id, "_t"), processed.thumb_bytes
                )
                saved_files.append(thumb_name)
                Photo.objects.create(
                    report=report,
                    image=image_name,
                    thumbnail=thumb_name,
                    width=processed.width,
                    height=processed.height,
                    position=position,
                    sha256=processed.sha256,
                    phash=processed.phash,
                    exif_location=make_point(*processed.gps) if processed.gps else None,
                )

            now = timezone.now()
            PosterContact.objects.create(
                report=report,
                email=data["email"].strip(),
                phone=data.get("phone", "").strip(),
                consent_publish=True,
                consent_publish_at=now,
                consent_contact=bool(data.get("consent_contact")),
                consent_contact_at=now if data.get("consent_contact") else None,
            )
    except Exception:
        for name in saved_files:
            delete_quietly(name)
        raise

    try:
        enqueue("reports.send_owner_link", report_id=report.pk, reason="created")
    except Exception:
        # The browser cookie still gives access, and the owner can request a
        # new link, so a failed email must not lose the report.
        logger.exception("Could not queue owner email for report %s", report.public_id)
    return report


def expire_due_reports() -> int:
    return Report.objects.due_to_expire().update(status="expired", updated_at=timezone.now())
