import math
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from reports.forms import ReportFilterForm
from reports.geo import make_point
from reports.models import Report
from reports.public import public_queryset

from .conftest import ZAGREB

pytestmark = pytest.mark.django_db


def offset(lat, lng, north_m=0.0, east_m=0.0):
    dlat = north_m / 111_320
    dlng = east_m / (111_320 * math.cos(math.radians(lat)))
    return lat + dlat, lng + dlng


def make_report(lat, lng, **kwargs):
    defaults = {
        "report_type": "lost",
        "species": "cat",
        "event_at": timezone.now() - timedelta(hours=2),
        "location": make_point(lat, lng),
    }
    defaults.update(kwargs)
    return Report.objects.create(**defaults)


@pytest.fixture
def spread():
    center = ZAGREB
    return {
        "near": make_report(*offset(*center, north_m=500), name="near"),
        "mid": make_report(*offset(*center, east_m=3000), name="mid", species="dog"),
        "far": make_report(*offset(*center, north_m=-12000), name="far", report_type="found"),
    }


def names(qs):
    return sorted(r.name for r in qs)


def test_radius_filter_uses_postgis(spread):
    point = make_point(*ZAGREB)
    assert names(Report.objects.near(point, 1)) == ["near"]
    assert names(Report.objects.near(point, 5)) == ["mid", "near"]
    assert names(Report.objects.near(point, 25)) == ["far", "mid", "near"]


def test_filter_form_combines_radius_type_and_species(spread):
    form = ReportFilterForm({"lat": ZAGREB[0], "lng": ZAGREB[1], "km": "5", "species": "dog"})
    assert names(form.filter(public_queryset())) == ["mid"]
    form = ReportFilterForm({"type": "found"})
    assert names(form.filter(public_queryset())) == ["far"]


def test_radius_filter_over_http(client, spread):
    response = client.get("/oglasi/", {"lat": ZAGREB[0], "lng": ZAGREB[1], "km": "1"})
    assert response.status_code == 200
    assert [r.name for r in response.context["reports"]] == ["near"]
    geo = client.get(
        "/oglasi/karta.geojson", {"lat": ZAGREB[0], "lng": ZAGREB[1], "km": "5"}
    ).json()
    assert sorted(f["properties"]["name"] for f in geo["features"]) == ["mid", "near"]


def test_empty_state(client):
    response = client.get("/oglasi/", {"type": "found"})
    assert response.status_code == 200
    assert "Nema oglasa za odabrane filtre." in response.content.decode()


def test_invalid_filter_values_do_not_crash(client, spread):
    response = client.get("/oglasi/", {"lat": "abc", "km": "999", "type": "x"})
    assert response.status_code == 200


def test_expiry_default_is_sixty_days():
    report = make_report(*ZAGREB)
    assert (
        timedelta(days=59, hours=23)
        < report.expires_at - report.created_at
        <= timedelta(days=60, minutes=1)
    )


def test_expired_reports_stay_viewable_and_marked(client):
    report = make_report(*ZAGREB, name="old")
    Report.objects.filter(pk=report.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    report.refresh_from_db()
    assert report.effective_status == "expired"
    # Even before the periodic job runs, pages treat it as expired.
    detail = client.get(f"/oglas/{report.public_id}/")
    assert detail.status_code == 200
    assert "Ovaj oglas je istekao." in detail.content.decode()
    assert [r.name for r in client.get("/oglasi/").context["reports"]] == []
    assert [r.name for r in client.get("/oglasi/", {"scope": "all"}).context["reports"]] == ["old"]


def test_expire_command_flips_status():
    fresh = make_report(*ZAGREB, name="fresh")
    stale = make_report(*ZAGREB, name="stale")
    Report.objects.filter(pk=stale.pk).update(expires_at=timezone.now() - timedelta(days=1))
    call_command("expire_reports")
    fresh.refresh_from_db()
    stale.refresh_from_db()
    assert fresh.status == "active"
    assert stale.status == "expired"


def test_hidden_reports_are_not_public(client):
    report = make_report(*ZAGREB, status="hidden", name="hidden")
    assert client.get(f"/oglas/{report.public_id}/").status_code == 404
    assert client.get("/oglasi/", {"scope": "all"}).context["reports"] == []
    assert Client().get("/oglasi/karta.geojson").json()["features"] == []
