import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from reports.models import Report

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client(created_report):
    get_user_model().objects.create_superuser("mod", "mod@example.org", "pw-for-tests-only")
    c = Client()
    c.login(username="mod", password="pw-for-tests-only")
    return c


def test_report_changelist_shows_thumbnails(admin_client, created_report):
    report, _client, _link = created_report
    response = admin_client.get("/admin/reports/report/")
    assert response.status_code == 200
    html = response.content.decode()
    assert report.public_id in html
    assert "<img" in html and "_t" in html


def test_report_change_page_and_filters(admin_client, created_report):
    report, _client, _link = created_report
    assert admin_client.get(f"/admin/reports/report/{report.pk}/change/").status_code == 200
    assert (
        admin_client.get("/admin/reports/report/?status__exact=active&q=Mrvica").status_code == 200
    )
    assert admin_client.get("/admin/contacts/postercontact/?q=owner").status_code == 200
    assert admin_client.get("/admin/jobs/job/").status_code == 200


def test_hide_action(admin_client, created_report):
    report, _client, _link = created_report
    response = admin_client.post(
        "/admin/reports/report/",
        {"action": "hide_reports", "_selected_action": [report.pk]},
    )
    assert response.status_code == 302
    report.refresh_from_db()
    assert report.status == "hidden"
    assert Client().get(f"/oglas/{report.public_id}/").status_code == 404
    admin_client.post(
        "/admin/reports/report/",
        {"action": "unhide_reports", "_selected_action": [report.pk]},
    )
    assert Report.objects.get(pk=report.pk).status == "active"


def test_admin_delete_removes_files(admin_client, created_report):
    report, _client, _link = created_report
    photo = report.photos.get()
    storage, name = photo.image.storage, photo.image.name
    response = admin_client.post(
        "/admin/reports/report/",
        {"action": "delete_selected", "_selected_action": [report.pk], "post": "yes"},
    )
    assert response.status_code == 302
    assert not Report.objects.exists()
    assert not storage.exists(name)
