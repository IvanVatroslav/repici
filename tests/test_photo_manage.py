"""Owner photo management on the edit page: add, remove, choose the first photo."""

import pytest
from django.test import Client

from reports.models import Photo, Report

from .conftest import heic_upload, post_report, upload

pytestmark = pytest.mark.django_db


@pytest.fixture
def owned(client):
    response = post_report(client, "lost", photos=[upload(seed=1), upload(seed=2)])
    assert response.status_code == 302
    report = Report.objects.get()
    return report, client


def photos_url(report):
    return f"/oglas/{report.public_id}/vlasnik/uredi/fotografije/"


def ordered(report):
    return list(report.photos.order_by("position").values_list("pk", flat=True))


def test_edit_page_lists_photos_with_controls(owned):
    report, client = owned
    html = client.get(f"/oglas/{report.public_id}/vlasnik/uredi/").content.decode()
    assert html.count('name="action" value="remove"') == 2
    assert html.count('name="action" value="cover"') == 1  # the first one is already first
    assert 'name="action" value="add"' in html
    assert ".heic" in html


def test_add_photos_appends_in_order(owned):
    report, client = owned
    before = ordered(report)
    response = client.post(
        photos_url(report),
        {"action": "add", "photos": [upload(seed=3), heic_upload(seed=4)]},
    )
    assert response.status_code == 302
    after = ordered(report)
    assert after[:2] == before and len(after) == 4
    assert list(report.photos.values_list("position", flat=True)) == [0, 1, 2, 3]
    for photo in report.photos.all():
        assert photo.image.storage.exists(photo.image.name)


def test_cannot_go_over_the_photo_limit(owned, settings):
    report, client = owned
    settings.REPORT_MAX_PHOTOS = 3
    response = client.post(
        photos_url(report), {"action": "add", "photos": [upload(seed=5), upload(seed=6)]}
    )
    assert response.status_code == 400
    assert "najviše 1" in response.content.decode()
    assert report.photos.count() == 2
    # Exactly up to the limit is fine.
    client.post(photos_url(report), {"action": "add", "photos": [upload(seed=5)]})
    assert report.photos.count() == 3
    # A full report accepts nothing more.
    response = client.post(photos_url(report), {"action": "add", "photos": [upload(seed=7)]})
    assert response.status_code == 400
    assert report.photos.count() == 3


def test_service_refuses_over_limit_even_if_the_form_was_stale(owned, settings):
    from reports import services
    from reports.images import process_upload

    report, _client = owned
    settings.REPORT_MAX_PHOTOS = 2
    with pytest.raises(services.PhotoRuleError):
        services.add_photos(report, [process_upload(upload(seed=8))])
    assert report.photos.count() == 2


def test_duplicate_photo_is_skipped(owned):
    report, client = owned
    client.post(photos_url(report), {"action": "add", "photos": [upload(seed=1)]})
    assert report.photos.count() == 2


def test_bad_file_is_rejected(owned):
    from django.core.files.uploadedfile import SimpleUploadedFile

    report, client = owned
    bad = SimpleUploadedFile("x.jpg", b"not an image", content_type="image/jpeg")
    response = client.post(photos_url(report), {"action": "add", "photos": [bad]})
    assert response.status_code == 400
    assert report.photos.count() == 2


def test_remove_deletes_row_and_files_and_renumbers(owned, django_capture_on_commit_callbacks):
    report, client = owned
    first, second = report.photos.order_by("position")
    storage = first.image.storage
    names = [first.image.name, first.thumbnail.name]
    # Files are deleted only after the transaction commits.
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        response = client.post(photos_url(report), {"action": "remove", "photo": first.pk})
        assert all(storage.exists(n) for n in names)
    assert len(callbacks) == 1
    assert response.status_code == 302
    assert not Photo.objects.filter(pk=first.pk).exists()
    assert not any(storage.exists(n) for n in names)
    second.refresh_from_db()
    assert second.position == 0
    assert storage.exists(second.image.name)


def test_last_photo_cannot_be_removed(owned):
    report, client = owned
    first, second = report.photos.order_by("position")
    client.post(photos_url(report), {"action": "remove", "photo": first.pk})
    response = client.post(photos_url(report), {"action": "remove", "photo": second.pk})
    assert response.status_code == 302
    assert Photo.objects.filter(pk=second.pk).exists()
    assert second.image.storage.exists(second.image.name)
    page = client.get(response["Location"]).content.decode()
    assert "barem jednu fotografiju" in page


def test_make_cover_moves_photo_first(owned):
    report, client = owned
    client.post(photos_url(report), {"action": "add", "photos": [upload(seed=3)]})
    a, b, c = ordered(report)
    response = client.post(photos_url(report), {"action": "cover", "photo": c})
    assert response.status_code == 302
    assert ordered(report) == [c, a, b]
    # The public page and lists use the new cover.
    cover = Photo.objects.get(pk=c)
    detail = Client().get(f"/oglas/{report.public_id}/")
    assert detail.context["report"].cover.thumb_url == cover.thumbnail.url


def test_photos_of_another_report_cannot_be_touched(owned):
    report, client = owned
    other_browser = Client()
    post_report(other_browser, "found", photos=[upload(seed=9), upload(seed=10)])
    other = Report.objects.exclude(pk=report.pk).get()
    victim = other.photos.order_by("position").last()
    client.post(photos_url(report), {"action": "remove", "photo": victim.pk})
    client.post(photos_url(report), {"action": "cover", "photo": victim.pk})
    assert Photo.objects.filter(pk=victim.pk).exists()
    assert other.photos.get(pk=victim.pk).position == 1
    # And the other report's owner URL is closed to this browser.
    response = client.post(photos_url(other), {"action": "remove", "photo": victim.pk})
    assert response.status_code == 403


def test_stranger_cannot_manage_photos(owned):
    report, _client = owned
    photo = report.photos.first()
    response = Client().post(photos_url(report), {"action": "remove", "photo": photo.pk})
    assert response.status_code == 403
    assert report.photos.count() == 2
    assert Client().get(photos_url(report)).status_code in (403, 405)
