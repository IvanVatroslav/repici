"""Write operations on reports, kept out of the views."""

import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from adapters import vision
from adapters.storage import delete_quietly, save_bytes
from alerts import nearby
from contacts.models import PosterContact
from flags import services as flag_services
from jobs.queue import enqueue
from operations.notice import tell_operator

from . import home_count, nudges
from .forms import ReportCreateForm
from .geo import make_point
from .images import ProcessedPhoto
from .models import (
    LANGUAGE_MAX_LENGTH,
    Outcome,
    Photo,
    Report,
    ReportType,
    Status,
    hidden_since_ended,
    photo_required,
    photo_upload_path,
)

logger = logging.getLogger(__name__)

# Photos are first moved to positions this far up, clear of any real position.
RENUMBER_OFFSET = 1000


def queue_matching(report: Report, photo_ids: list[int] | None = None) -> None:
    """Queue embedding for new photos, or a rematch of the whole report.

    Matching must never stop a report from being saved, so failures to queue
    are only logged; ``manage.py embed_photos`` catches up later.
    """
    if not vision.matching_enabled():
        return
    try:
        if photo_ids is None:
            enqueue("reports.match_report", report_id=report.pk)
        for photo_id in photo_ids or []:
            enqueue("reports.embed_photo", photo_id=photo_id)
    except Exception:
        logger.exception("Could not queue matching for report %s", report.public_id)


class PhotoRuleError(Exception):
    """A photo change that would break a rule (limit, last photo, wrong report)."""


def _store_photo(
    report: Report, processed: ProcessedPhoto, position: int, saved_files: list[str]
) -> Photo:
    image_name = save_bytes(photo_upload_path(report.public_id), processed.image_bytes)
    saved_files.append(image_name)
    thumb_name = save_bytes(photo_upload_path(report.public_id, "_t"), processed.thumb_bytes)
    saved_files.append(thumb_name)
    return Photo.objects.create(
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


def _renumber(report: Report, ordered_ids: list[int]) -> None:
    """Give photos positions 0..n-1 in the given order.

    Two passes, because (report, position) is unique and Postgres checks the
    constraint row by row.
    """
    for i, pk in enumerate(ordered_ids):
        Photo.objects.filter(pk=pk, report=report).update(position=RENUMBER_OFFSET + i)
    for i, pk in enumerate(ordered_ids):
        Photo.objects.filter(pk=pk, report=report).update(position=i)


def _locked_photo_ids(report: Report) -> list[int]:
    # Lock the report row so two concurrent edits cannot both pass the limits.
    Report.objects.select_for_update().filter(pk=report.pk).first()
    return list(report.photos.order_by("position", "id").values_list("pk", flat=True))


def add_photos(report: Report, processed: list[ProcessedPhoto]) -> tuple[int, int]:
    """Append photos after the existing ones. Returns (added, skipped duplicates)."""
    saved_files: list[str] = []
    try:
        with transaction.atomic():
            ids = _locked_photo_ids(report)
            known = set(report.photos.values_list("sha256", flat=True))
            fresh = []
            for photo in processed:
                if photo.sha256 not in known:
                    known.add(photo.sha256)
                    fresh.append(photo)
            if len(ids) + len(fresh) > settings.REPORT_MAX_PHOTOS:
                raise PhotoRuleError("too many photos")
            new_ids = [
                _store_photo(report, photo, len(ids) + offset, saved_files).pk
                for offset, photo in enumerate(fresh)
            ]
            flag_services.screen_photos(report, [(p.sha256, p.phash) for p in fresh])
    except Exception:
        for name in saved_files:
            delete_quietly(name)
        raise
    queue_matching(report, new_ids)
    return len(fresh), len(processed) - len(fresh)


def remove_photo(report: Report, photo_id: int) -> None:
    """Delete one photo and its files.

    The last photo of a lost or found report cannot be removed; a sighting
    may have none."""
    with transaction.atomic():
        ids = _locked_photo_ids(report)
        if photo_id not in ids:
            raise PhotoRuleError("not a photo of this report")
        if len(ids) <= 1 and photo_required(report.report_type, report.is_dead):
            raise PhotoRuleError("last photo")
        photo = Photo.objects.get(pk=photo_id)
        names = [photo.image.name, photo.thumbnail.name]
        photo.delete()
        _renumber(report, [pk for pk in ids if pk != photo_id])
        # Files go only once the database change is committed.
        transaction.on_commit(lambda: [delete_quietly(n) for n in names])
    queue_matching(report)


def make_cover(report: Report, photo_id: int) -> None:
    """Move a photo to the first position, keeping the others in order."""
    with transaction.atomic():
        ids = _locked_photo_ids(report)
        if photo_id not in ids:
            raise PhotoRuleError("not a photo of this report")
        _renumber(report, [photo_id] + [pk for pk in ids if pk != photo_id])


def create_report(form: ReportCreateForm) -> Report:
    """Create a report, its photos and its contact record from a valid form."""
    data = form.cleaned_data
    saved_files: list[str] = []
    try:
        with transaction.atomic():
            report = form.save(commit=False)
            report.report_type = form.report_type
            report.language = (get_language() or "hr")[:LANGUAGE_MAX_LENGTH]
            form.apply_to(report)
            report.save()

            photo_ids = [
                _store_photo(report, processed, position, saved_files).pk
                for position, processed in enumerate(form.processed_photos)
            ]
            # The site's own checks may hold it for a moderator (flags/screening.py).
            flag_services.screen_photos(
                report, [(p.sha256, p.phash) for p in form.processed_photos]
            )
            flag_services.screen_text(report)

            now = timezone.now()
            PosterContact.objects.create(
                report=report,
                email=data["email"].strip(),
                phone=data.get("phone", ""),
                phone_public=bool(data.get("show_phone") and data.get("phone")),
                phone_public_at=now if data.get("show_phone") and data.get("phone") else None,
                consent_publish=True,
                consent_publish_at=now,
                consent_contact=bool(data.get("consent_contact")),
                consent_contact_at=now if data.get("consent_contact") else None,
            )
            if data.get("nearby_finds"):
                nearby.turn_on(report)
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
    nudges.schedule(report)
    try:
        # Radius alerts (alerts/tasks.py) for people who asked to hear about
        # new reports near a place; matched on the public point only.
        enqueue("alerts.match_report", report_id=report.pk)
    except Exception:
        logger.exception("Could not queue alerts for report %s", report.public_id)
    queue_matching(report, photo_ids)
    return report


def save_phone(contact: PosterContact, phone: str, show: bool) -> None:
    """The owner's phone and whether it is shown (the edit page)."""
    show = bool(show and phone)
    if contact.phone_public != show:
        contact.phone_public_at = timezone.now() if show else None
    contact.phone = phone
    contact.phone_public = show
    contact.save(update_fields=["phone", "phone_public", "phone_public_at", "updated_at"])


def change_status(report: Report, change) -> bool:
    """The one way an owner, a visitor or a signed link changes a report's
    status: in a transaction, on the report's row read afresh and locked.
    ``change`` gets that row, decides from the status it finds there (a
    moderator may have hidden the report a moment ago) and writes only the
    fields it means to change. The moderator's hide and keep, and
    ``put_in_review``, lock the same row, so the two never interleave.

    Returns what ``change`` returned, False if the report is gone, and brings
    ``report`` up to date either way, so the caller shows the state it is in
    now. Covered by the reviewer's race script (docs/ARCHITECTURE.md,
    "Lifecycle"), not by a scenario.
    """
    with transaction.atomic():
        locked = Report.objects.select_for_update().filter(pk=report.pk).first()
        if locked is None:
            return False
        done = change(locked)
        home_count.settle([locked.pk])
    report.refresh_from_db()
    return done


def can_extend(report: Report) -> bool:
    """Only a report somebody can still be reached about can be extended."""
    return report.effective_status in (Status.ACTIVE, Status.EXPIRED) and (
        PosterContact.objects.filter(report=report).exists()
    )


def can_resolve(report: Report) -> bool:
    """An owner whose pet came home can say so while the report is being
    checked too, once; the report stays off public pages (Report.resolve)."""
    if report.status == Status.REVIEW:
        return report.resolved_at is None
    return report.effective_status in (Status.ACTIVE, Status.EXPIRED)


def extend_report(report: Report) -> bool:
    """Keep the report active for another REPORT_EXPIRY_DAYS. False if it cannot be."""

    def change(locked: Report) -> bool:
        if not can_extend(locked):
            return False
        locked.extend()
        return True

    done = change_status(report, change)
    if done:
        queue_matching(report)
    return done


def outcomes_for(report_type: str) -> tuple[str, ...]:
    """The ways a report of this type can end, the first the likeliest. Only
    a lost animal can be "home"; a found or spotted report just closes."""
    if report_type == ReportType.LOST:
        return (Outcome.HOME, Outcome.DIED, Outcome.CLOSED)
    return (Outcome.CLOSED,)


def resolve_report(report: Report, outcome: str) -> bool:
    """Mark the report as resolved with ``outcome``. False if it is not
    active, expired or being checked, or cannot end that way."""

    def change(locked: Report) -> bool:
        if not can_resolve(locked) or outcome not in outcomes_for(locked.report_type):
            return False
        locked.resolve(outcome)
        return True

    return change_status(report, change)


def resolved_message(report: Report) -> str:
    """What the owner reads after marking the report resolved."""
    if report.said_resolved_in_review:
        return _(
            "Thank you for letting us know. We are still checking the report, "
            "so it will not be shown until the check is done."
        )
    if report.outcome == Outcome.HOME:
        return _("We are glad it is home! Thank you for letting us know.")
    if report.outcome == Outcome.DIED:
        return _("We are very sorry. Thank you for letting us know.")
    return _("The report is closed. Thank you for letting us know.")


def can_reactivate_as_moderator(report: Report) -> bool:
    """A resolved report can be active again while its data is kept: its
    contact record goes with the conversations (contacts/retention.py)."""
    return report.status == Status.RESOLVED and PosterContact.objects.filter(report=report).exists()


def can_reactivate(report: Report) -> bool:
    """Whether its owner may make it active again (the manage page's button):
    not after moderation hid it since it ended, whatever a moderator did
    then; a moderator must make such a report active."""
    return can_reactivate_as_moderator(report) and not hidden_since_ended(
        report.hidden_at, report.resolved_at
    )


def _reactivate(report: Report, may, then=None) -> bool:
    """Making a report active again, one code path (``Report.reactivate``) for
    the owner's button and a moderator's "Aktivan" in the admin; ``may``
    decides on the locked row, ``then`` gets it afterwards, in the same
    transaction."""

    def change(locked: Report) -> bool:
        if not may(locked):
            return False
        locked.reactivate()
        if then is not None:
            then(locked)
        return True

    done = change_status(report, change)
    if done:
        queue_matching(report)
    return done


def reactivate_for_moderator(report: Report) -> bool:
    """A moderator's "Aktivan" saved on a resolved report's admin page, so
    ``resolved_at`` is cleared and retention no longer counts from it. False
    if it is not resolved or its contact record is gone (nobody could be
    reached about it)."""
    return _reactivate(report, can_reactivate_as_moderator)


def reactivate_report(report: Report) -> bool:
    """The owner's "Ponovno aktiviraj oglas". False if it cannot be. A
    report that ever met a flag goes to "being checked" instead of active
    (flags/services.py, ``hold_reactivated``); ``report.status`` says which."""
    return _reactivate(report, can_reactivate, then=flag_services.hold_reactivated)


def reactivated_message(report: Report) -> str:
    """What the owner reads after making the report active again."""
    if report.status == Status.REVIEW:
        return _(
            "This report was checked before, so we check it again before others "
            "can see it. Its conversations, links and printed code work as before."
        )
    return _(
        "The report is active again. Its conversations, links and printed code work as before."
    )


def expire_due_reports() -> int:
    return Report.objects.due_to_expire().update(status="expired", updated_at=timezone.now())


# What a moderation notice to the owner says (reports.send_moderation_notice).
IN_REVIEW = "review"
HIDDEN = "hidden"
KEPT = "kept"
MODERATION_NOTICES = (IN_REVIEW, HIDDEN, KEPT)


def tell_owner(report_id: int, notice: str) -> None:
    """Queue the email that tells a report's owner what moderation did to it.

    Sent only to a confirmed address (the job checks), never naming who
    flagged the report or how many did.
    """
    if notice not in MODERATION_NOTICES:
        raise ValueError(f"Unknown moderation notice {notice!r} for report {report_id}")
    enqueue("reports.send_moderation_notice", report_id=report_id, notice=notice)


def put_in_review(report: Report) -> None:
    """Take a public report off public pages until a moderator decides, and
    tell its owner and the person who runs the site (operations/notice.py).
    The one place a report becomes "being checked", whatever the cause, so
    every cause sends the same emails.

    ``report`` must be the row the caller read with ``select_for_update`` in
    the transaction it is still in, like every status change
    (``change_status``)."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError(
            f"put_in_review on report {report.public_id} outside the caller's locked transaction"
        )
    report.status = Status.REVIEW
    report.save(update_fields=["status", "updated_at"])
    home_count.settle([report.pk])
    tell_owner(report.pk, IN_REVIEW)
    tell_operator()
