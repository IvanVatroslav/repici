from datetime import timedelta

import pytest
from django.conf import settings
from django.core import mail
from django.utils import timezone

from contacts.models import PosterContact
from reports.models import Photo, Report

from .conftest import ZAGREB, form_data, manage_link_from_mail, post_report, upload

pytestmark = pytest.mark.django_db


def test_entry_page_offers_three_choices(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.content.decode()
    for slug in ("nestao", "pronaden", "viden"):
        assert f"/prijava/{slug}/" in html
    assert 'lang="hr"' in html


@pytest.mark.parametrize("slug", ["nestao", "pronaden", "viden"])
def test_forms_render(client, slug):
    response = client.get(f"/prijava/{slug}/")
    assert response.status_code == 200
    html = response.content.decode()
    assert 'name="photos"' in html and "multiple" in html
    assert 'id="picker-map"' in html
    assert 'name="website"' in html  # honeypot
    assert "Objavi oglas" in html  # Croatian UI


def test_unknown_type_is_404(client):
    assert client.get("/prijava/nesto/").status_code == 404


@pytest.mark.parametrize("report_type", ["lost", "found", "spotted"])
def test_post_each_type_end_to_end(client, report_type):
    photos = [upload(seed=1), upload(seed=2)]
    response = post_report(client, report_type, photos=photos)
    assert response.status_code == 302, response.content.decode()[:3000]
    report = Report.objects.get()
    assert response["Location"] == f"/oglas/{report.public_id}/"
    assert report.report_type == report_type
    assert report.status == "active"
    assert report.language == "hr"
    assert report.photos.count() == 2
    assert list(report.photos.values_list("position", flat=True)) == [0, 1]
    contact = PosterContact.objects.get(report=report)
    assert contact.email == "owner@example.org"
    assert contact.consent_publish and contact.consent_publish_at
    assert contact.owner_token_hash
    # Email with a magic link was sent.
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["owner@example.org"]
    assert f"/oglas/{report.public_id}/vlasnik/" in manage_link_from_mail()
    # Ownership cookie was set.
    assert settings.OWNER_COOKIE_NAME in response.cookies
    assert response.cookies[settings.OWNER_COOKIE_NAME]["httponly"]
    # Files exist in storage.
    for photo in report.photos.all():
        assert photo.image.storage.exists(photo.image.name)
        assert photo.thumbnail.storage.exists(photo.thumbnail.name)
    # The public page renders.
    detail = client.get(response["Location"])
    assert detail.status_code == 200


def test_spotted_needs_only_photo_pin_time_and_species(client):
    data = form_data("spotted")
    assert set(data) == {
        "species",
        "event_date",
        "event_time",
        "lat",
        "lng",
        "email",
        "consent_publish",
        "website",
        "photos",
    }
    assert client.post("/prijava/viden/", data).status_code == 302


def test_lost_requires_description_and_colours(client):
    response = post_report(client, "lost", description="", colours=None)
    assert response.status_code == 400
    errors = response.context["form"].errors
    assert "description" in errors and "colours" in errors
    assert not Report.objects.exists()


def test_found_requires_colours(client):
    response = post_report(client, "found", colours=None)
    assert response.status_code == 400
    assert "colours" in response.context["form"].errors


@pytest.mark.parametrize(
    "missing", ["species", "event_date", "event_time", "email", "consent_publish"]
)
def test_required_fields_for_every_type(client, missing):
    data = form_data("spotted")
    data.pop(missing)
    response = client.post("/prijava/viden/", data)
    assert response.status_code == 400
    assert missing in response.context["form"].errors


def test_photo_is_required(client):
    response = post_report(client, "spotted", photos=[])
    assert response.status_code == 400
    assert "photos" in response.context["form"].errors


def test_at_most_six_photos(client):
    photos = [upload(seed=i) for i in range(7)]
    response = post_report(client, "lost", photos=photos)
    assert response.status_code == 400
    assert "photos" in response.context["form"].errors
    six = [upload(seed=i) for i in range(6)]
    assert post_report(client, "lost", photos=six).status_code == 302
    assert Photo.objects.count() == 6


def test_bad_photo_rejects_the_whole_post(client):
    from django.core.files.uploadedfile import SimpleUploadedFile

    bad = SimpleUploadedFile("evil.jpg", b"<?php echo 1; ?>", content_type="image/jpeg")
    response = post_report(client, "lost", photos=[upload(seed=1), bad])
    assert response.status_code == 400
    assert "evil.jpg" in str(response.context["form"].errors["photos"])
    assert not Report.objects.exists()


def test_small_photo_rejected(client):
    response = post_report(client, "spotted", photos=[upload(width=200, height=200)])
    assert response.status_code == 400


def test_honeypot_blocks_bots(client):
    response = post_report(client, "spotted", website="http://spam.example")
    assert response.status_code == 400
    assert not Report.objects.exists()
    assert not mail.outbox


def test_pin_from_photo_gps_when_no_pin_given(client):
    photo = upload(gps=(45.80, 15.95))
    response = post_report(client, "spotted", photos=[photo], lat="", lng="")
    assert response.status_code == 302
    report = Report.objects.get()
    assert report.location.y == pytest.approx(45.80, abs=1e-4)
    assert report.location.x == pytest.approx(15.95, abs=1e-4)
    stored = report.photos.get()
    assert stored.exif_location is not None


def test_no_pin_and_no_gps_is_an_error(client):
    response = post_report(client, "spotted", lat="", lng="")
    assert response.status_code == 400
    assert response.context["form"].non_field_errors()


def test_pin_outside_service_area_rejected(client):
    response = post_report(client, "spotted", lat="48.2082", lng="16.3738")  # Vienna
    assert response.status_code == 400


def test_future_date_rejected(client):
    tomorrow = (timezone.localdate() + timedelta(days=2)).isoformat()
    response = post_report(client, "spotted", event_date=tomorrow)
    assert response.status_code == 400
    assert "event_date" in response.context["form"].errors


def test_secret_mark_ignored_on_found_reports(client):
    response = post_report(client, "found", secret_mark="should not be stored")
    assert response.status_code == 302
    assert Report.objects.get().secret_mark == ""


def test_microchip_validated(client):
    response = post_report(client, "lost", microchip_number="12ab")
    assert response.status_code == 400
    ok = post_report(client, "lost", microchip_number="191 100 000 123 456")
    assert ok.status_code == 302
    assert Report.objects.get().microchip_number == "191100000123456"


def test_posting_rate_limit_per_ip(client, settings):
    settings.POST_RATE_LIMIT = 2
    for i in range(2):
        assert post_report(client, "spotted", photos=[upload(seed=i)]).status_code == 302
    blocked = post_report(client, "spotted", photos=[upload(seed=9)])
    assert blocked.status_code == 429
    assert Report.objects.count() == 2
    # Another IP is not affected.
    other = client.post("/prijava/viden/", form_data("spotted"), REMOTE_ADDR="198.51.100.7")
    assert other.status_code == 302


def test_failed_validation_does_not_count_towards_rate_limit(client, settings):
    settings.POST_RATE_LIMIT = 1
    assert post_report(client, "lost", description="").status_code == 400
    assert post_report(client, "lost").status_code == 302


def test_exact_location_is_kept_privately(client):
    post_report(client, "lost", lat="45.812345", lng="15.977777")
    report = Report.objects.get()
    assert report.location.y == pytest.approx(45.812345)
    assert report.public_location.y != pytest.approx(45.812345, abs=1e-6)


def test_report_email_failure_does_not_lose_the_report(client, monkeypatch):
    import adapters.email

    def boom(*args, **kwargs):
        raise OSError("smtp down")

    monkeypatch.setattr(adapters.email.EmailMessage, "send", boom)
    response = post_report(client, "spotted")
    assert response.status_code == 302
    assert Report.objects.count() == 1


def test_zagreb_constant_inside_service_area():
    south, west, north, east = settings.SERVICE_AREA_BBOX
    assert south < ZAGREB[0] < north and west < ZAGREB[1] < east


def test_heic_photo_posts_through_the_form(client):
    from .conftest import heic_upload

    photos = [heic_upload(gps=(45.80, 15.95), camera="SecretCam")]
    response = post_report(client, "spotted", photos=photos, lat=None, lng=None)
    assert response.status_code == 302, response.content.decode()[:2000]
    photo = Photo.objects.get()
    # Stored as JPEG, the pin came from the HEIC's GPS, and the GPS is kept privately.
    assert photo.image.name.endswith(".jpg")
    with photo.image.open("rb") as fh:
        assert fh.read(3) == b"\xff\xd8\xff"
    assert photo.exif_location.y == pytest.approx(45.80, abs=1e-4)
    assert Report.objects.get().location.x == pytest.approx(15.95, abs=1e-4)


def test_form_accepts_heic_and_says_so(client):
    html = client.get("/prijava/nestao/").content.decode()
    assert "image/heic" in html and ".heic" in html
    assert "HEIC" in html
