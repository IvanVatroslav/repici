import io

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from reports.images import dhash, hamming, process_upload

from .conftest import heic_upload, make_image_bytes, upload


def test_jpeg_is_processed_and_metadata_stripped():
    up = upload(width=1200, height=900, gps=(45.8131, 15.9772), camera="SecretCam 3000")
    result = process_upload(up)
    assert result.gps == pytest.approx((45.8131, 15.9772), abs=1e-4)
    assert b"SecretCam" not in result.image_bytes
    stored = Image.open(io.BytesIO(result.image_bytes))
    assert stored.format == "JPEG"
    assert len(stored.getexif()) == 0
    assert (stored.width, stored.height) == (1200, 900)
    thumb = Image.open(io.BytesIO(result.thumb_bytes))
    assert max(thumb.size) <= 480
    assert len(result.sha256) == 64 and len(result.phash) == 16


def test_large_image_is_downscaled(settings):
    settings.PHOTO_STORED_MAX_SIDE = 1000
    result = process_upload(upload(width=3000, height=1500))
    assert (result.width, result.height) == (1000, 500)


def test_exif_orientation_is_applied():
    # Orientation 6 means "rotate 90 degrees clockwise to display".
    result = process_upload(upload(width=800, height=500, orientation=6))
    assert (result.width, result.height) == (500, 800)


def test_png_with_transparency_becomes_jpeg():
    up = upload(name="cat.png", content_type="image/png", fmt="PNG", mode="RGBA")
    result = process_upload(up)
    assert Image.open(io.BytesIO(result.image_bytes)).mode == "RGB"
    assert result.gps is None


def test_webp_is_accepted():
    up = upload(name="cat.webp", content_type="image/webp", fmt="WEBP")
    assert process_upload(up).width == 800


@pytest.mark.parametrize(
    "content",
    [b"definitely not an image", b"\xff\xd8\xff\xe0 truncated jpeg", b"%PDF-1.4 fake"],
)
def test_non_images_are_rejected(content):
    with pytest.raises(ValidationError):
        process_upload(SimpleUploadedFile("cat.jpg", content, content_type="image/jpeg"))


def test_gif_is_rejected():
    with pytest.raises(ValidationError):
        process_upload(upload(name="cat.gif", content_type="image/gif", fmt="GIF"))


def test_too_small_is_rejected(settings):
    settings.PHOTO_MIN_SIDE = 400
    with pytest.raises(ValidationError, match="400"):
        process_upload(upload(width=399, height=1000))


def test_too_many_bytes_is_rejected(settings):
    settings.PHOTO_MAX_BYTES = 1024
    with pytest.raises(ValidationError):
        process_upload(upload())


def test_too_many_pixels_is_rejected(settings):
    settings.PHOTO_MAX_PIXELS = 1000 * 1000
    with pytest.raises(ValidationError):
        process_upload(upload(width=1200, height=1000))


def test_empty_file_is_rejected():
    with pytest.raises(ValidationError):
        process_upload(SimpleUploadedFile("x.jpg", b"", content_type="image/jpeg"))


def test_dhash_finds_reencoded_duplicates():
    original = Image.open(io.BytesIO(make_image_bytes(seed=3)))
    reencoded = io.BytesIO()
    original.save(reencoded, "JPEG", quality=40)
    other = Image.open(io.BytesIO(make_image_bytes(seed=9)))
    h1 = dhash(original)
    h2 = dhash(Image.open(reencoded))
    assert hamming(h1, h2) <= 5
    assert hamming(h1, dhash(other)) > 5


def test_heic_is_converted_to_jpeg_with_gps_read_and_metadata_stripped():
    up = heic_upload(width=1200, height=900, gps=(45.8131, 15.9772), camera="SecretCam 3000")
    assert up.read(12)[4:12] == b"ftypheic"  # really HEIC, not a renamed JPEG
    result = process_upload(up)
    assert result.gps == pytest.approx((45.8131, 15.9772), abs=1e-4)
    assert b"SecretCam" not in result.image_bytes
    stored = Image.open(io.BytesIO(result.image_bytes))
    assert stored.format == "JPEG"
    assert len(stored.getexif()) == 0
    assert (stored.width, stored.height) == (1200, 900)
    assert Image.open(io.BytesIO(result.thumb_bytes)).format == "JPEG"


def test_heic_orientation_is_applied_once():
    # pillow-heif applies the rotation on decode and resets the tag; the
    # pipeline must not rotate a second time.
    result = process_upload(heic_upload(width=800, height=500, orientation=6))
    assert (result.width, result.height) == (500, 800)


def test_heic_too_small_is_rejected(settings):
    settings.PHOTO_MIN_SIDE = 400
    with pytest.raises(ValidationError, match="400"):
        process_upload(heic_upload(width=399, height=800))


def test_truncated_heic_is_rejected():
    data = heic_upload().read()
    with pytest.raises(ValidationError):
        process_upload(SimpleUploadedFile("x.heic", data[:200], content_type="image/heic"))
