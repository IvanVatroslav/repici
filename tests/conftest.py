import io
import re
from datetime import timedelta

import pytest
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image, ImageDraw

ZAGREB = (45.8131, 15.9772)  # Trg bana Jelačića, roughly


@pytest.fixture(autouse=True)
def _isolated(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.JOBS_RUN_INLINE = True
    cache.clear()
    yield
    cache.clear()


def _dms(value):
    value = abs(value)
    d = int(value)
    m = int(round((value - d) * 60, 9))
    s = round((value - d - m / 60) * 3600, 4)
    return (float(d), float(m), float(s))


def _gps_ifd(lat, lng):
    return {1: "N" if lat >= 0 else "S", 2: _dms(lat), 3: "E" if lng >= 0 else "W", 4: _dms(lng)}


def make_image_bytes(
    width=800, height=600, fmt="JPEG", seed=0, gps=None, camera=None, orientation=None, mode="RGB"
) -> bytes:
    colour = ((seed * 53) % 256, (seed * 97 + 80) % 256, (seed * 31 + 160) % 256)
    img = Image.new(mode, (width, height), colour if mode == "RGB" else colour + (128,))
    draw = ImageDraw.Draw(img)
    for i in range(6):
        x = (seed * 37 + i * 101) % max(width - 50, 1)
        y = (seed * 17 + i * 67) % max(height - 50, 1)
        fill = ((i * 40) % 256, (seed * 11 + i * 70) % 256, 200)
        draw.rectangle([x, y, x + 60, y + 40], fill=fill if mode == "RGB" else fill + (255,))
    out = io.BytesIO()
    kwargs = {}
    if fmt == "JPEG" and (gps or camera or orientation):
        exif = Image.Exif()
        if camera:
            exif[0x010F] = camera  # Make
        if orientation:
            exif[0x0112] = orientation
        if gps:
            lat, lng = gps

            exif[0x8825] = _gps_ifd(lat, lng)
        kwargs["exif"] = exif
    img.save(out, format=fmt, **kwargs)
    return out.getvalue()


def make_heic_bytes(width=800, height=600, seed=0, gps=None, camera=None, orientation=None):
    """A real HEIC file, encoded with the x265 encoder bundled in pillow-heif."""
    import pillow_heif

    img = Image.open(io.BytesIO(make_image_bytes(width=width, height=height, seed=seed)))
    exif = Image.Exif()
    if camera:
        exif[0x010F] = camera
    if orientation:
        exif[0x0112] = orientation
    if gps:
        exif[0x8825] = _gps_ifd(*gps)
    heif = pillow_heif.from_pillow(img)
    out = io.BytesIO()
    heif.save(out, quality=80, exif=exif.tobytes() if len(exif) else None)
    return out.getvalue()


def heic_upload(name="IMG_0001.HEIC", **kwargs) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, make_heic_bytes(**kwargs), content_type="image/heic")


def upload(name="cat.jpg", content_type="image/jpeg", **kwargs) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, make_image_bytes(**kwargs), content_type=content_type)


def form_data(report_type: str, photos=None, **overrides) -> dict:
    yesterday = timezone.localtime(timezone.now() - timedelta(days=1))
    data = {
        "species": "cat",
        "event_date": yesterday.date().isoformat(),
        "event_time": "18:30",
        "lat": f"{ZAGREB[0]}",
        "lng": f"{ZAGREB[1]}",
        "email": "owner@example.org",
        "consent_publish": "on",
        "website": "",
        "photos": photos if photos is not None else [upload(seed=1)],
    }
    if report_type == "lost":
        data.update(
            {
                "name": "Mrvica",
                "description": "Siva mačka, plašljiva, nestala s balkona.",
                "colours": ["grey", "white"],
                "coat_pattern": "tabby",
                "sex": "female",
                "size": "small",
                "age_band": "adult",
                "has_collar": "no",
            }
        )
    elif report_type == "found":
        data.update({"colours": ["black"], "description": "Crni mačak, umiljat."})
    data.update(overrides)
    return {k: v for k, v in data.items() if v is not None}


SLUGS = {"lost": "nestao", "found": "pronaden", "spotted": "viden"}


def post_report(client, report_type="lost", **overrides):
    return client.post(f"/prijava/{SLUGS[report_type]}/", form_data(report_type, **overrides))


def manage_link_from_mail(index=-1) -> str:
    body = mail.outbox[index].body
    match = re.search(r"http://testserver(/oglas/[^/\s]+/vlasnik/[^/\s]+/)", body)
    assert match, body
    return match.group(1)


@pytest.fixture
def created_report(client, db):
    """Post a lost report through the real form; return (report, client, magic path)."""
    from reports.models import Report

    response = post_report(client, "lost")
    assert response.status_code == 302, response.content.decode()[:2000]
    report = Report.objects.latest("id")
    return report, client, manage_link_from_mail()


THREAD_LINK = re.compile(r"http://testserver(/razgovor/[^/\s]+/[^/\s]+/)")


def thread_link_from_mail(index=-1) -> str:
    body = mail.outbox[index].body
    match = THREAD_LINK.search(body)
    assert match, body
    return match.group(1)


def contact_data(**overrides) -> dict:
    data = {
        "message": "Mislim da sam vidio tvoju mačku kod Konzuma u Ilici.",
        "email": "finder@example.net",
        "first_name": "Ana",
        "consent": "on",
        "website": "",
    }
    data.update(overrides)
    return {k: v for k, v in data.items() if v is not None}


def contact_poster(client, report, **overrides):
    return client.post(f"/oglas/{report.public_id}/kontakt/", contact_data(**overrides))


@pytest.fixture
def contactable(db):
    """A lost report whose poster accepts messages and has confirmed the address.

    Returns (report, owner_client, owner_magic_path).
    """
    from django.test import Client

    from reports.models import Report

    owner = Client()
    response = post_report(
        owner, "lost", consent_contact="on", secret_mark="bijela zvjezdica na prsima"
    )
    assert response.status_code == 302, response.content.decode()[:2000]
    report = Report.objects.latest("id")
    link = manage_link_from_mail()
    assert owner.get(link).status_code == 200  # confirms the poster's address
    mail.outbox.clear()
    return report, owner, link
