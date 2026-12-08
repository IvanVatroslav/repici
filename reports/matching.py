"""Look-alike matching: embed photos, find and score candidate report pairs.

A lost report is compared with found and spotted reports (and the other way
round) of the same species whose PUBLIC points are within MATCH_RADIUS_KM
and whose dates fit the window around the loss. Among their photos, pgvector
ranks by cosine distance; a report pair's visual score is the best over its
photo pairs, leaving out pairs that are the same picture (same SHA-256 of
the upload, or dHashes at most DUPLICATE_HAMMING bits apart): a photo posted
twice says nothing about whether two animals look alike.

The scores are written to ``MatchCandidate``. Everything here is private:
candidates are shown only to the owner of the lost report on their manage
page (when MATCHES_VISIBLE_TO_OWNERS is on) and to staff in the admin.
"""

import io
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.measure import D
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from pgvector.django import CosineDistance
from PIL import Image

from adapters import vision
from core.dates import SECONDS_PER_DAY

from .images import hamming
from .models import MatchCandidate, MatchStatus, Photo, Report, ReportType, Size, Status
from .public import PublicReport, public_queryset, to_public

SCORER_VERSION = "fusion-1"
DUPLICATE_HAMMING = 4  # of 64 dHash bits: saving a repost as JPEG again flips a few
SIZE_ORDER = [Size.SMALL, Size.MEDIUM, Size.LARGE]
# The photo is the evidence; the rest only orders pairs that already look alike.
# Weights and half-lives are guesses from 19 photos (docs/NEEDS_OWNER.md).
WEIGHTS = {"visual": 0.70, "attributes": 0.10, "geo": 0.10, "time": 0.10}
GEO_HALF_KM = 2.0
TIME_HALF_DAYS = 14.0
# Photos of other reports compared with each of the report's own, nearest first.
NEAREST_PHOTOS = 500
# The attribute score with nothing to compare, and the part for a collar seen
# on one side only: a collar can come off, so a difference only halves it.
NEUTRAL_SCORE = 0.5
COLLAR_DIFFERENCE_SCORE = 0.5
# The size part by how many sizes apart the two are; further apart scores 0.
SIZE_GAP_SCORES = {0: 1.0, 1: 0.5}
# A score halves with every GEO_HALF_KM and every TIME_HALF_DAYS.
HALF = 0.5


# --- Embedding ----------------------------------------------------------------


def _is_current(photo: Photo) -> bool:
    return (
        photo.embedding is not None
        and (
            photo.embedding_model,
            photo.embedding_model_version,
        )
        == vision.current_model()
    )


def embed_photo(photo_id: int) -> None:
    """Embed one photo (unless done with the current model) and rematch its report.

    Safe to run twice; does nothing when the photo has been deleted. The
    embedding and the new candidates are committed together, so a photo
    counts as compared (``embedded_at`` set) only once its matches exist.
    """
    photo = Photo.objects.select_related("report").filter(pk=photo_id).first()
    if photo is None:
        return
    vector = None
    if not _is_current(photo):
        with default_storage.open(photo.image.name, "rb") as fh:
            image = Image.open(io.BytesIO(fh.read()))
            image.load()
        vector = vision.get_embedder().embed(image, photo.report.species)
    name, version = vision.current_model()
    with transaction.atomic():
        locked = Photo.objects.select_for_update().filter(pk=photo_id).first()
        if locked is None:
            return
        if vector is not None:
            locked.embedding = vector
            locked.embedding_model = name
            locked.embedding_model_version = version
        locked.embedded_at = timezone.now()
        locked.save(
            update_fields=["embedding", "embedding_model", "embedding_model_version", "embedded_at"]
        )
        update_candidates(locked.report)


def comparison_pending(report: Report) -> bool:
    """True while any photo of the report has not been embedded and compared yet."""
    name, version = vision.current_model()
    current = Q(embedding_model=name, embedding_model_version=version, embedded_at__isnull=False)
    return report.photos.exclude(current).exists()


# --- Candidate search ---------------------------------------------------------


def counterpart_types(report_type: str) -> list[str]:
    """A lost report is compared with found and spotted ones and the reverse.
    Two sightings, or two lost reports, are never a match for anybody."""
    if report_type == ReportType.LOST:
        return [ReportType.FOUND, ReportType.SPOTTED]
    return [ReportType.LOST]


def counterparts(report: Report):
    """Prefiltered reports to compare ``report`` with (species, type, place, time)."""
    qs = Report.objects.currently_active().filter(
        species=report.species,
        report_type__in=counterpart_types(report.report_type),
        public_location__dwithin=(report.public_location, D(km=settings.MATCH_RADIUS_KM)),
    )
    before = timedelta(days=settings.MATCH_DAYS_BEFORE)
    after = timedelta(days=settings.MATCH_DAYS_AFTER)
    at = report.event_at
    if report.report_type == ReportType.LOST:
        return qs.filter(event_at__gte=at - before, event_at__lte=at + after)
    # Seen from the sighting, the loss lies within the mirrored window.
    return qs.filter(event_at__gte=at - after, event_at__lte=at + before)


def _is_same_picture(a: Photo, b: Photo) -> bool:
    return a.sha256 == b.sha256 or hamming(a.phash, b.phash) <= DUPLICATE_HAMMING


@dataclass
class _Best:
    similarity: float
    own: Photo
    other: Photo


def best_photo_pairs(report: Report, candidate_ids: list[int]) -> dict[int, _Best]:
    """For each candidate report id: its most similar photo pair with ``report``."""
    name, version = vision.current_model()
    best: dict[int, _Best] = {}
    for own in filter(_is_current, report.photos.all()):
        nearest = (
            Photo.objects.filter(
                report_id__in=candidate_ids,
                embedding__isnull=False,
                embedding_model=name,
                embedding_model_version=version,
            )
            .annotate(distance=CosineDistance("embedding", own.embedding))
            .order_by("distance")[:NEAREST_PHOTOS]
        )
        for other in nearest:
            if _is_same_picture(own, other):
                continue
            similarity = 1.0 - float(other.distance)
            current = best.get(other.report_id)
            if current is None or similarity > current.similarity:
                best[other.report_id] = _Best(similarity, own, other)
    return best


# --- Fusion score ---------------------------------------------------------------


def attribute_score(x: Report, y: Report) -> float:
    """Average agreement over what BOTH posters said; 0.5 when nothing compares.

    "Unknown" on either side leaves a part out instead of counting against
    the pair: a finder often cannot tell the sex or the age, and silence is
    not disagreement.
    """
    parts = []
    if x.colours and y.colours:
        a, b = set(x.colours), set(y.colours)
        parts.append(len(a & b) / len(a | b))
    if "unknown" not in (x.sex, y.sex):
        parts.append(1.0 if x.sex == y.sex else 0.0)
    if x.size in SIZE_ORDER and y.size in SIZE_ORDER:
        gap = abs(SIZE_ORDER.index(x.size) - SIZE_ORDER.index(y.size))
        parts.append(SIZE_GAP_SCORES.get(gap, 0.0))
    if "unknown" not in (x.coat_pattern, y.coat_pattern):
        parts.append(1.0 if x.coat_pattern == y.coat_pattern else 0.0)
    if x.has_collar is not None and y.has_collar is not None:
        parts.append(1.0 if x.has_collar == y.has_collar else COLLAR_DIFFERENCE_SCORE)
    return sum(parts) / len(parts) if parts else NEUTRAL_SCORE


def geo_score(distance_km: float) -> float:
    return HALF ** (distance_km / GEO_HALF_KM)


def time_score(x: Report, y: Report) -> float:
    days = abs((x.event_at - y.event_at).total_seconds()) / SECONDS_PER_DAY
    return HALF ** (days / TIME_HALF_DAYS)


def fuse(visual: float, attributes: float, geo: float, time: float) -> float:
    """The whole formula, in one place. Every part is between 0 and 1.

    * visual: best cosine similarity over photo pairs (clipped to 0..1);
    * attributes: ``attribute_score`` (colours, sex, size, pattern, collar);
    * geo: halves every GEO_HALF_KM between the two public points;
    * time: halves every TIME_HALF_DAYS between the two dates.

    final = 0.70 visual + 0.10 attributes + 0.10 geo + 0.10 time

    A pair is kept only when visual >= MATCH_MIN_VISUAL (``update_candidates``):
    the other parts order look-alikes, they never turn a different-looking
    animal into one.
    """
    visual = min(1.0, max(0.0, visual))
    return (
        WEIGHTS["visual"] * visual
        + WEIGHTS["attributes"] * attributes
        + WEIGHTS["geo"] * geo
        + WEIGHTS["time"] * time
    )


# --- Writing candidates ---------------------------------------------------------


def _involving(report: Report) -> Q:
    return Q(report_a=report) | Q(report_b=report)


def _other_id(candidate: MatchCandidate, report: Report) -> int:
    return candidate.report_b_id if candidate.report_a_id == report.pk else candidate.report_a_id


def update_candidates(report: Report) -> int:
    """Recompute every candidate pair of ``report``. Returns how many are kept.

    Dismissed pairs are never reopened (``MatchCandidate.record`` and the
    database trigger see to that). Undecided pairs that no longer qualify
    (photo removed, report moved or edited, report no longer active) are
    deleted.
    """
    report = Report.objects.get(pk=report.pk)
    kept: set[int] = set()
    if report.effective_status == Status.ACTIVE:
        by_id = {
            c.pk: c
            for c in counterparts(report).annotate(
                dist=Distance("public_location", report.public_location)
            )
        }
        for other_id, best in best_photo_pairs(report, list(by_id)).items():
            if best.similarity < settings.MATCH_MIN_VISUAL:
                continue
            other = by_id[other_id]
            scores = {
                "visual_score": best.similarity,
                "attribute_score": attribute_score(report, other),
                "geo_score": geo_score(other.dist.km if other.dist is not None else 0.0),
                "time_score": time_score(report, other),
            }
            own_is_a = report.pk < other.pk
            MatchCandidate.record(
                report,
                other,
                photo_a=best.own if own_is_a else best.other,
                photo_b=best.other if own_is_a else best.own,
                final_score=fuse(*scores.values()),
                scorer_version=SCORER_VERSION,
                **scores,
            )
            kept.add(other_id)
    for candidate in MatchCandidate.objects.filter(_involving(report), status=MatchStatus.PENDING):
        if _other_id(candidate, report) not in kept:
            candidate.delete()
    return len(kept)


# --- What an owner sees ---------------------------------------------------------


def lookalikes_for(report: Report) -> list[PublicReport]:
    """What the owner of a lost ``report`` is shown as look-alikes, best first.

    Only the PUBLIC representation of the other reports, and only undismissed
    candidates whose other report is active and publicly visible right now:
    resolved, expired, hidden and deleted reports drop out at once, before
    any job has run. No scores leave this function.
    """
    if report.report_type != ReportType.LOST:
        return []
    rows = (
        MatchCandidate.objects.filter(_involving(report))
        .exclude(status=MatchStatus.DISMISSED)
        .order_by("-final_score", "id")
    )
    other_ids = [_other_id(row, report) for row in rows]
    others = public_queryset(
        Report.objects.currently_active().filter(
            pk__in=other_ids,
            species=report.species,
            report_type__in=counterpart_types(report.report_type),
        )
    )
    by_id = {r.pk: r for r in others}
    return [to_public(by_id[i]) for i in other_ids if i in by_id][: settings.MATCH_SHOWN]


def dismiss(report: Report, other: Report) -> None:
    """The owner of ``report`` says ``other`` is not their animal. Permanent.

    A dismissal is recorded even when no candidate row exists (yet), so the
    pair can never be offered later.
    """
    a, b = MatchCandidate.ordered(report, other)
    candidate, _created = MatchCandidate.objects.get_or_create(
        report_a=a, report_b=b, defaults={"scorer_version": SCORER_VERSION}
    )
    if candidate.status != MatchStatus.DISMISSED:
        candidate.dismiss()
