"""The privacy boundary: no public response may contain contact data, the exact
pin, the microchip number, the secret mark or the owner token."""

import ast
import json
from pathlib import Path

import pytest
from django.db.models import Model
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver

from contacts.models import PosterContact
from reports.models import Report

from .conftest import ZAGREB, manage_link_from_mail, post_report, upload

pytestmark = pytest.mark.django_db

ROOT = Path(__file__).resolve().parent.parent

SECRETS = {
    "email": "very-private-owner@example.org",
    "phone": "+385 91 555 1234",
    "microchip_number": "191100000123456",
    "secret_mark": "XYZZY heart-shaped spot under the tail",
    "lat": "45.812345",
    "lng": "15.977777",
}

# Every URL name in the reports app must be classified here, so a new view
# cannot be added without deciding whether it is public.
PUBLIC_URL_NAMES = {
    "home",
    "create",
    "list",
    "map",
    "geojson",
    "detail",
    "privacy",
    "link_request",
    "link_request_done",
}
OWNER_URL_NAMES = {"manage", "edit", "photos", "contact_setting", "resolve", "extend", "delete"}
# The messaging app: the contact form is public, conversation pages need a
# participant's link, a participant cookie or (for the poster) ownership.
MESSAGING_PUBLIC_URL_NAMES = {"contact", "contact_sent"}
MESSAGING_PARTICIPANT_URL_NAMES = {"thread", "thread_token"}


def _url_names(resolver, prefix=""):
    names = set()
    for pattern in resolver.url_patterns:
        if isinstance(pattern, URLResolver):
            names |= _url_names(pattern, prefix)
        elif isinstance(pattern, URLPattern) and pattern.name:
            names.add(pattern.name)
    return names


def test_every_url_is_classified():
    reports_resolver = next(
        p
        for p in get_resolver().url_patterns
        if isinstance(p, URLResolver) and p.app_name == "reports"
    )
    assert _url_names(reports_resolver) == PUBLIC_URL_NAMES | OWNER_URL_NAMES
    messaging_resolver = next(
        p
        for p in get_resolver().url_patterns
        if isinstance(p, URLResolver) and p.app_name == "messaging"
    )
    assert (
        _url_names(messaging_resolver)
        == MESSAGING_PUBLIC_URL_NAMES | MESSAGING_PARTICIPANT_URL_NAMES
    )
    app_names = {p.app_name for p in get_resolver().url_patterns if isinstance(p, URLResolver)}
    assert app_names == {"admin", "reports", "messaging"}


@pytest.fixture
def private_report(client):
    response = post_report(
        client,
        "lost",
        email=SECRETS["email"],
        phone=SECRETS["phone"],
        microchip_number=SECRETS["microchip_number"],
        secret_mark=SECRETS["secret_mark"],
        lat=SECRETS["lat"],
        lng=SECRETS["lng"],
        photos=[upload(seed=1, gps=(45.81, 15.97), camera="SecretCam")],
    )
    assert response.status_code == 302
    report = Report.objects.get()
    token = manage_link_from_mail().rstrip("/").split("/")[-1]
    return report, token


def _public_urls(report):
    pid = report.public_id
    return [
        "/",
        "/prijava/nestao/",
        "/prijava/pronaden/",
        "/prijava/viden/",
        "/oglasi/",
        "/oglasi/?scope=all",
        "/oglasi/?type=lost&species=cat",
        # Search near (not at) the pin; a visitor's own query is echoed in links.
        f"/oglasi/?lat={ZAGREB[0]}&lng={ZAGREB[1]}&km=1",
        "/oglasi/karta/",
        "/oglasi/karta.geojson",
        "/oglasi/karta.geojson?scope=all",
        f"/oglas/{pid}/",
        f"/oglas/{pid}/kontakt/",
        "/poruka-poslana/",
        "/privatnost/",
        "/izgubljena-poveznica/",
        "/izgubljena-poveznica/poslano/",
    ]


def _assert_clean(body: str, url: str, token: str, contact_hash: str):
    for label, secret in SECRETS.items():
        assert secret not in body, f"{label} leaked on {url}"
    assert token not in body, f"owner token leaked on {url}"
    assert contact_hash not in body, f"token hash leaked on {url}"
    assert "SecretCam" not in body


def test_no_private_data_in_any_public_response(client, private_report):
    report, token = private_report
    contact_hash = PosterContact.objects.get(report=report).owner_token_hash
    stranger = Client()
    # Check as a stranger and as the owner's own browser (public pages only).
    for browser in (stranger, client):
        for url in _public_urls(report):
            response = browser.get(url)
            assert response.status_code == 200, url
            _assert_clean(response.content.decode(), url, token, contact_hash)
    # The radius search finds the report without revealing the pin.
    near = stranger.get(f"/oglasi/?lat={ZAGREB[0]}&lng={ZAGREB[1]}&km=1")
    assert [r.public_id for r in near.context["reports"]] == [report.public_id]


def test_public_templates_never_receive_model_instances(client, private_report):
    report, _token = private_report
    for url in _public_urls(report):
        response = Client().get(url)
        if response.context is None:
            continue  # JSON endpoint
        for ctx in response.context:
            for key, value in ctx.flatten().items():
                if key in {"form", "view", "user", "perms", "request"}:
                    continue
                values = value if isinstance(value, (list, tuple)) else [value]
                for item in values:
                    assert not isinstance(item, (Report, PosterContact)), (url, key)
                    if isinstance(item, Model):
                        pytest.fail(f"model instance {key!r} passed to template on {url}")


def test_geojson_exposes_only_snapped_points(client, private_report):
    report, _token = private_report
    data = json.loads(Client().get("/oglasi/karta.geojson").content)
    (feature,) = data["features"]
    lng, lat = feature["geometry"]["coordinates"]
    assert (lat, lng) == (
        pytest.approx(report.public_location.y),
        pytest.approx(report.public_location.x),
    )
    assert (lat, lng) != (pytest.approx(report.location.y), pytest.approx(report.location.x))
    allowed = {
        "id",
        "type",
        "typeLabel",
        "species",
        "speciesLabel",
        "status",
        "name",
        "area",
        "eventAt",
        "url",
        "thumb",
    }
    assert set(feature["properties"]) == allowed


def test_stored_photo_has_no_exif(private_report):
    from PIL import Image

    report, _token = private_report
    photo = report.photos.get()
    with photo.image.open("rb") as fh:
        data = fh.read()
    assert b"SecretCam" not in data
    with photo.image.open("rb") as fh:
        assert len(Image.open(fh).getexif()) == 0


@pytest.mark.parametrize("module", ["reports/views_public.py", "reports/public.py"])
def test_public_modules_do_not_import_contacts(module):
    tree = ast.parse((ROOT / module).read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("contacts"), module
        elif isinstance(node, ast.Import):
            assert not any(a.name.startswith("contacts") for a in node.names), module


def test_public_field_allow_list_excludes_private_columns():
    from reports.public import PUBLIC_FIELDS, PublicReport

    private = {"location", "microchip_number", "secret_mark", "moderation_note"}
    assert not private & set(PUBLIC_FIELDS)
    assert not private & set(PublicReport.__dataclass_fields__)
