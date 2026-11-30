import math
import random

import pytest
from django.contrib.gis.geos import Point
from django.db import DatabaseError, IntegrityError, transaction
from pgvector.django import CosineDistance

from contacts.models import PosterContact
from reports.geo import make_point, snap_to_grid
from reports.models import (
    PUBLIC_ID_ALPHABET,
    MatchCandidate,
    MatchCandidateError,
    MatchStatus,
    Photo,
    Report,
)

from .conftest import ZAGREB

pytestmark = pytest.mark.django_db


def haversine_m(lat1, lng1, lat2, lng2):
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def make_report(**kwargs) -> Report:
    from django.utils import timezone

    defaults = {
        "report_type": "lost",
        "species": "cat",
        "event_at": timezone.now(),
        "location": make_point(*ZAGREB),
    }
    defaults.update(kwargs)
    return Report.objects.create(**defaults)


def make_photo(report, position=0, **kwargs) -> Photo:
    defaults = {
        "image": "reports/x/a.jpg",
        "thumbnail": "reports/x/a_t.jpg",
        "width": 800,
        "height": 600,
        "position": position,
        "sha256": "0" * 64,
        "phash": "0" * 16,
    }
    defaults.update(kwargs)
    return Photo.objects.create(report=report, **defaults)


def test_public_id_is_random_and_url_safe():
    a, b = make_report(), make_report()
    assert a.public_id != b.public_id
    assert len(a.public_id) == 10
    assert set(a.public_id) <= set(PUBLIC_ID_ALPHABET)


def test_public_location_is_snapped_and_close():
    rng = random.Random(42)
    for _ in range(200):
        lat = 45.75 + rng.random() * 0.12
        lng = 15.85 + rng.random() * 0.25
        slat, slng = snap_to_grid(lat, lng, 150)
        # Within half the cell diagonal (about 106 m for 150 m cells).
        assert haversine_m(lat, lng, slat, slng) <= 110


def test_points_in_the_same_cell_share_the_public_point():
    base = snap_to_grid(*ZAGREB, 150)
    # Snapping the snapped point is stable, and a pin a few metres away
    # inside the same cell gives the same public point.
    assert snap_to_grid(*base, 150) == base
    assert snap_to_grid(base[0] + 0.0001, base[1] + 0.0001, 150) == base


def test_report_save_sets_public_location_and_expiry(settings):
    report = make_report()
    assert report.public_location is not None
    assert report.public_location != report.location
    days = (report.expires_at - report.created_at).total_seconds() / 86400
    assert abs(days - settings.REPORT_EXPIRY_DAYS) < 0.01


def test_moving_the_pin_moves_the_public_point():
    report = make_report()
    before = report.public_location
    report.location = make_point(ZAGREB[0] + 0.02, ZAGREB[1])
    report.save(update_fields=["location"])
    report.refresh_from_db()
    assert report.public_location.y > before.y + 0.015


def test_secret_mark_only_kept_on_lost_reports():
    found = make_report(report_type="found", secret_mark="something")
    assert found.secret_mark == ""
    lost = make_report(secret_mark="white spot under the tail")
    assert lost.secret_mark == "white spot under the tail"
    with pytest.raises(IntegrityError), transaction.atomic():
        Report.objects.filter(pk=found.pk).update(secret_mark="sneaky")


def test_embedding_column_is_a_real_pgvector():
    report = make_report()
    empty = make_photo(report, 0)
    assert empty.embedding is None
    v1 = [1.0] + [0.0] * 511
    v2 = [0.0, 1.0] + [0.0] * 510
    make_photo(report, 1, embedding=v1, embedding_model="test", embedding_model_version="1")
    make_photo(report, 2, embedding=v2, embedding_model="test", embedding_model_version="1")
    nearest = (
        Photo.objects.exclude(embedding=None)
        .annotate(d=CosineDistance("embedding", v1))
        .order_by("d")
        .first()
    )
    assert nearest.position == 1
    assert len(nearest.embedding) == 512
    with pytest.raises(DatabaseError), transaction.atomic():
        make_photo(report, 3, embedding=[0.5] * 10)


def test_match_candidate_pair_is_canonical():
    a, b = make_report(), make_report(report_type="found")
    candidate = MatchCandidate.record(b, a, final_score=0.7)
    assert candidate.report_a_id == min(a.pk, b.pk)
    assert MatchCandidate.record(a, b, final_score=0.8).pk == candidate.pk
    with pytest.raises(MatchCandidateError):
        MatchCandidate.record(a, a)
    with pytest.raises(IntegrityError), transaction.atomic():
        MatchCandidate.objects.create(
            report_a=b if b.pk > a.pk else a, report_b=a if b.pk > a.pk else b
        )


def test_dismissed_match_stays_dismissed():
    a, b = make_report(), make_report(report_type="found")
    candidate = MatchCandidate.record(a, b, final_score=0.9)
    candidate.dismiss()
    # A re-scan must not reopen or rescore it.
    again = MatchCandidate.record(a, b, final_score=0.99)
    assert again.status == MatchStatus.DISMISSED
    assert again.final_score == 0.9
    candidate.status = MatchStatus.PENDING
    with pytest.raises(MatchCandidateError):
        candidate.save()
    # The database trigger blocks raw updates too.
    with pytest.raises(DatabaseError), transaction.atomic():
        MatchCandidate.objects.filter(pk=candidate.pk).update(status=MatchStatus.PENDING)
    candidate.refresh_from_db()
    assert candidate.status == MatchStatus.DISMISSED


def test_deleting_a_report_cascades_to_contact_photos_and_matches():
    a, b = make_report(), make_report(report_type="found")
    PosterContact.objects.create(report=a, email="x@example.org")
    make_photo(a)
    MatchCandidate.record(a, b)
    a.delete()
    assert not PosterContact.objects.exists()
    assert not Photo.objects.exists()
    assert not MatchCandidate.objects.exists()


def test_report_has_no_path_to_contact_data():
    report = make_report()
    PosterContact.objects.create(report=report, email="x@example.org")
    related = {f.name for f in Report._meta.get_fields()}
    assert not any("contact" in name for name in related)
    assert not hasattr(report, "postercontact")


def test_owner_token_is_stored_hashed():
    report = make_report()
    contact = PosterContact.objects.create(report=report, email="x@example.org")
    raw = contact.rotate_token()
    contact.refresh_from_db()
    assert raw not in contact.owner_token_hash
    assert contact.token_matches(raw)
    assert not contact.token_matches(raw + "x")
    assert not contact.token_matches("")


def test_geography_distance_query_works():
    make_report(location=make_point(*ZAGREB))
    point = Point(ZAGREB[1], ZAGREB[0], srid=4326)
    assert Report.objects.near(point, 1).count() == 1
