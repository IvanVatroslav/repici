"""New storage names for the photos of a report a moderator hid.

Report photos are public files: whoever has a photo's address can fetch it,
from MEDIA_ROOT or the public bucket, whatever the report's status. So when
a report is hidden, each photo and thumbnail is copied to a new random name,
the row is pointed at the copy, and only then is the old file deleted: every
address handed out before stops working, and a later return to public pages
(or a moderator's look at the hidden report) uses the new names. A report
being checked keeps its names, so a report a moderator keeps is back at once.

The steps run after the hide is committed, with no row lock held, one photo
at a time. What a crash leaves behind: between the copy and the save, a copy
nobody points at (never shown, its name never handed out, not deleted with
the report); between the save and the delete, the old file at its old
address. A file that cannot be copied or deleted is logged with the report's
id and the reason; the hide itself is already done.
"""

import logging

from django.db import transaction

from adapters.storage import copy_to_new_name, delete_quietly

from .models import Photo, photo_upload_path

logger = logging.getLogger(__name__)


def renew_after_commit(report_ids: list[int]) -> None:
    """Give the photos of these reports new names once the current
    transaction commits (at once outside one)."""
    ids = list(report_ids)
    if ids:
        transaction.on_commit(lambda: renew(ids))


def renew(report_ids: list[int]) -> None:
    for photo in Photo.objects.filter(report_id__in=report_ids).select_related("report"):
        _renew_one(photo)


def _renew_one(photo: Photo) -> None:
    public_id = photo.report.public_id
    old_image, old_thumbnail = photo.image.name, photo.thumbnail.name
    copies: list[str] = []
    try:
        copies.append(copy_to_new_name(old_image, photo_upload_path(public_id)))
        copies.append(copy_to_new_name(old_thumbnail, photo_upload_path(public_id, "_t")))
    except Exception:
        logger.exception(
            "Could not copy photo %s of hidden report %s to a new name: its old "
            "address still serves it",
            photo.pk,
            public_id,
        )
        _delete_logged(copies, public_id)
        return
    # Only if the row still names the old files: a photo removed or renamed
    # meanwhile keeps what it has, and the copies go.
    moved = Photo.objects.filter(pk=photo.pk, image=old_image, thumbnail=old_thumbnail).update(
        image=copies[0], thumbnail=copies[1]
    )
    _delete_logged([old_image, old_thumbnail] if moved else copies, public_id)


def _delete_logged(names: list[str], public_id: str) -> None:
    for name in names:
        try:
            delete_quietly(name)
        except Exception:
            logger.exception(
                "Could not delete the photo file %s of hidden report %s", name, public_id
            )
