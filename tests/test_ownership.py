import pytest
from django.conf import settings
from django.core import mail
from django.test import Client

from contacts.models import PosterContact
from reports.models import Photo, Report

from .conftest import ZAGREB, manage_link_from_mail, post_report, upload

pytestmark = pytest.mark.django_db


def owner_path(report, action=""):
    return f"/oglas/{report.public_id}/vlasnik/{action}"


def test_magic_link_works_without_cookie(created_report):
    report, _client, link = created_report
    fresh = Client()
    response = fresh.get(link)
    assert response.status_code == 200
    assert "Upravljanje oglasom" in response.content.decode()
    contact = PosterContact.objects.get(report=report)
    assert contact.email_confirmed_at is not None
    # Opening the link also remembers this browser.
    assert settings.OWNER_COOKIE_NAME in response.cookies


def test_cookie_works_without_magic_link(created_report):
    report, client, _link = created_report
    response = client.get(owner_path(report))
    assert response.status_code == 200
    # The public page shows the owner a way in.
    assert owner_path(report) in client.get(f"/oglas/{report.public_id}/").content.decode()


def test_no_token_and_no_cookie_is_refused(created_report):
    report, _client, _link = created_report
    stranger = Client()
    assert stranger.get(owner_path(report)).status_code == 403
    assert stranger.post(owner_path(report, "rijeseno/")).status_code == 403
    assert stranger.post(owner_path(report, "obrisi/")).status_code == 403
    assert Report.objects.filter(pk=report.pk, status="active").exists()


def test_wrong_token_is_refused(created_report):
    report, _client, _link = created_report
    response = Client().get(owner_path(report, "not-the-right-token/"))
    assert response.status_code == 403


def test_token_of_one_report_does_not_open_another(client):
    post_report(client, "lost")
    link_a = manage_link_from_mail()
    other_browser = Client()
    post_report(other_browser, "found")
    report_b = Report.objects.latest("id")
    token_a = link_a.rstrip("/").split("/")[-1]
    response = Client().get(f"/oglas/{report_b.public_id}/vlasnik/{token_a}/")
    assert response.status_code == 403
    # And the first browser's cookie does not cover the second report.
    assert client.get(owner_path(report_b)).status_code == 403


def test_forged_cookie_is_refused(created_report):
    report, _client, _link = created_report
    forger = Client()
    forger.cookies[settings.OWNER_COOKIE_NAME] = report.public_id
    assert forger.get(owner_path(report)).status_code == 403


def test_edit_via_magic_link(created_report):
    report, _client, link = created_report
    owner = Client()
    form = owner.get(link + "uredi/")
    assert form.status_code == 200
    data = {
        "species": "cat",
        "name": "Mrvica Nova",
        "description": "Novi opis.",
        "colours": ["grey"],
        "coat_pattern": "tabby",
        "sex": "female",
        "size": "small",
        "age_band": "adult",
        "has_collar": "yes",
        "secret_mark": "mrlja",
        "area_name": "Maksimir",
        "event_date": form.context["form"].initial["event_date"].isoformat(),
        "event_time": "10:00",
        "lat": str(ZAGREB[0] + 0.01),
        "lng": str(ZAGREB[1]),
    }
    old_public = report.public_location
    response = owner.post(link + "uredi/", data)
    assert response.status_code == 302, response.content.decode()[:2000]
    report.refresh_from_db()
    assert report.name == "Mrvica Nova"
    assert report.area_name == "Maksimir"
    assert report.has_collar is True
    assert report.public_location.y > old_public.y


def test_resolve_via_cookie(created_report):
    report, client, _link = created_report
    response = client.post(owner_path(report, "rijeseno/"))
    assert response.status_code == 302
    report.refresh_from_db()
    assert report.status == "resolved" and report.resolved_at
    page = Client().get(f"/oglas/{report.public_id}/").content.decode()
    assert "Ovaj oglas je riješen." in page


def test_owner_actions_require_post(created_report):
    report, client, _link = created_report
    assert client.get(owner_path(report, "rijeseno/")).status_code == 405
    assert client.get(owner_path(report, "produlji/")).status_code == 405


def test_delete_removes_report_photos_files_and_contact(created_report):
    report, _client, link = created_report
    photo = Photo.objects.get(report=report)
    storage = photo.image.storage
    names = [photo.image.name, photo.thumbnail.name]
    assert all(storage.exists(n) for n in names)

    owner = Client()
    assert owner.get(link + "obrisi/").status_code == 200  # confirmation page
    response = owner.post(link + "obrisi/")
    assert response.status_code == 302
    assert not Report.objects.filter(pk=report.pk).exists()
    assert not Photo.objects.exists()
    assert not PosterContact.objects.exists()
    assert not any(storage.exists(n) for n in names)
    assert Client().get(f"/oglas/{report.public_id}/").status_code == 404


def test_delete_via_cookie_forgets_the_report(created_report):
    report, client, _link = created_report
    response = client.post(owner_path(report, "obrisi/"))
    assert response.status_code == 302
    assert not Report.objects.exists()
    cookie = response.cookies[settings.OWNER_COOKIE_NAME]
    assert cookie.value == "" or report.public_id not in cookie.value


def test_link_request_sends_fresh_links_and_rotates_tokens(client):
    post_report(client, "lost", email="Person@Example.org")
    post_report(client, "spotted", email="person@example.org", photos=[upload(seed=5)])
    old_link = manage_link_from_mail(0)
    mail.outbox.clear()

    response = Client().post("/izgubljena-poveznica/", {"email": "PERSON@example.org"})
    assert response.status_code == 302
    assert len(mail.outbox) == 1
    body = mail.outbox[0].body
    assert body.count("/vlasnik/") == 2
    # Old links stop working once new ones are sent.
    assert Client().get(old_link).status_code == 403
    new_link = manage_link_from_mail()
    assert Client().get(new_link).status_code == 200


def test_link_request_for_unknown_email_looks_the_same(client):
    response = client.post("/izgubljena-poveznica/", {"email": "nobody@example.org"})
    assert response.status_code == 302
    assert response["Location"] == "/izgubljena-poveznica/poslano/"
    assert not mail.outbox


def test_link_request_is_rate_limited(client, settings):
    post_report(client, "spotted", email="a@example.org")
    mail.outbox.clear()
    for _ in range(5):
        client.post("/izgubljena-poveznica/", {"email": "a@example.org"})
    assert len(mail.outbox) == 3  # per-address limit


def test_extend_via_magic_link(created_report):
    from datetime import timedelta

    from django.utils import timezone

    report, _client, link = created_report
    Report.objects.filter(pk=report.pk).update(
        expires_at=timezone.now() - timedelta(days=1), status="expired"
    )
    response = Client().post(link + "produlji/")
    assert response.status_code == 302
    report.refresh_from_db()
    assert report.status == "active"
    assert report.extension_count == 1
    assert report.expires_at > timezone.now() + timedelta(days=59)
