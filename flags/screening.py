"""What the site itself holds back for a moderator: a report whose photo is
already on another active report, and a found or spotted report whose
public text asks for money or a code.

Neither is refused at the form: honest people repost their own photo, and a
keyword list guesses. So the report goes to "being checked" (``review``)
with a flag the site writes itself (flags/services.py, ``hold_for_review``),
in the moderators' list next to visitors' flags. Why: docs/DECISIONS.md,
"The site holds a report for a moderator".
"""

from django.db.models import Q

from messaging.safety import request_categories
from reports.models import Photo, Report, ReportType

# A uniform picture (all one colour) has this difference hash, so two
# unrelated blank photos would look like one.
BLANK_PHASH = "0000000000000000"

# A lost report may offer a reward, so only these are held for money words.
TEXT_HELD_TYPES = (ReportType.FOUND, ReportType.SPOTTED)


def public_texts(report: Report) -> tuple[str, ...]:
    """The report's free-text fields that are published as typed."""
    return (report.name, report.description, report.area_name, report.donation_holder)


def text_asks_for_money(report_type: str, texts: tuple[str, ...]) -> bool:
    """Whether a report of this type is held for its public text: a found
    or spotted report whose text, in Croatian or English, asks somebody to
    pay or send money, buy a gift card or pass on a code
    (messaging/safety.py, ``REQUEST_RULES``). A money word that only occurs
    ("found near the bank", "I paid the vet") holds nothing."""
    if report_type not in TEXT_HELD_TYPES:
        return False
    return any(request_categories(text) for text in texts)


def photo_twin(report: Report, hashes: list[tuple[str, str]]) -> Report | None:
    """Another report, active now, with a photo of the same bytes (sha256) or
    the same perceptual hash as one of ``hashes`` ((sha256, phash) pairs);
    None if there is none. The report's own photos never count, nor ended
    reports: an owner who reposts after resolving is honest. No exemption
    for the same email address, which is typed and unproven."""
    if not hashes:
        return None
    same_bytes = {sha for sha, _ in hashes}
    same_look = {phash for _, phash in hashes if phash != BLANK_PHASH}
    twin = (
        Photo.objects.filter(Q(sha256__in=same_bytes) | Q(phash__in=same_look))
        .exclude(report=report)
        .filter(report__in=Report.objects.currently_active())
        .select_related("report")
        .order_by("id")
        .first()
    )
    return twin.report if twin else None
