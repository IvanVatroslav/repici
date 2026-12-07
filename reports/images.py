"""Server-side photo validation and processing.

Every uploaded photo is decoded with Pillow, checked, re-oriented, resized and
re-encoded as a JPEG without any metadata. Re-encoding (rather than editing
EXIF in place) guarantees that GPS, camera serials and other metadata do not
survive. GPS is read from the original EXIF first so it can prefill the pin
server-side and is then kept only in a private column.

HEIC/HEIF (the default iPhone camera format) is decoded through pillow-heif,
which registers itself as a Pillow plugin below. It applies the HEIF rotation
on decode and resets the EXIF orientation tag, so the same pipeline (GPS read,
orientation, re-encode to JPEG) works for it unchanged.
"""

import hashlib
import io
import warnings
from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _
from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

from .geo import COORDINATE_DECIMALS, LATITUDE_LIMIT, LONGITUDE_LIMIT

register_heif_opener()

# Pillow format names. pillow-heif reports both .heic and .heif files as "HEIF".
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "HEIF"}
# For the file input's accept attribute. Some browsers do not know the HEIC
# MIME types, so the extensions are listed too.
ACCEPT_ATTR = "image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif"
GPS_IFD = 0x8825
# Tags inside the GPS IFD, as the EXIF standard numbers them.
GPS_LATITUDE_REF = 1
GPS_LATITUDE = 2
GPS_LONGITUDE_REF = 3
GPS_LONGITUDE = 4
MINUTES_PER_DEGREE = 60.0
SECONDS_PER_DEGREE = 3600.0
# The perceptual hash compares an 8x8 grid of brightness steps: 64 bits.
DHASH_SIZE = 8
HEX_BASE = 16
# A transparent upload is laid on white.
WHITE = (255, 255, 255)
BYTES_PER_MB = 1024 * 1024
# JPEG quality of the stored photo and of its thumbnail.
PHOTO_JPEG_QUALITY = 85
THUMB_JPEG_QUALITY = 80


@dataclass
class ProcessedPhoto:
    image_bytes: bytes
    thumb_bytes: bytes
    width: int
    height: int
    sha256: str
    phash: str
    gps: tuple[float, float] | None  # (lat, lng)


def _ratio(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        num, den = value
        return float(num) / float(den)


def _dms_to_degrees(dms) -> float:
    d, m, s = (_ratio(v) for v in dms)
    return d + m / MINUTES_PER_DEGREE + s / SECONDS_PER_DEGREE


def extract_gps(img: Image.Image) -> tuple[float, float] | None:
    """Return (lat, lng) from EXIF GPS tags, or None if absent or invalid."""
    try:
        gps = img.getexif().get_ifd(GPS_IFD)
    except Exception:
        return None
    if not gps or GPS_LATITUDE not in gps or GPS_LONGITUDE not in gps:
        return None
    try:
        lat = _dms_to_degrees(gps[GPS_LATITUDE])
        lng = _dms_to_degrees(gps[GPS_LONGITUDE])
    except Exception:
        return None
    lat_ref = str(gps.get(GPS_LATITUDE_REF, "N")).strip().upper()
    lng_ref = str(gps.get(GPS_LONGITUDE_REF, "E")).strip().upper()
    if lat_ref.startswith("S"):
        lat = -lat
    if lng_ref.startswith("W"):
        lng = -lng
    in_range = (
        -LATITUDE_LIMIT <= lat <= LATITUDE_LIMIT and -LONGITUDE_LIMIT <= lng <= LONGITUDE_LIMIT
    )
    if not in_range or (lat == 0 and lng == 0):
        return None
    return round(lat, COORDINATE_DECIMALS), round(lng, COORDINATE_DECIMALS)


def dhash(img: Image.Image, size: int = DHASH_SIZE) -> str:
    """64-bit difference hash as 16 hex characters (for near-duplicate checks)."""
    small = img.convert("L").resize((size + 1, size), Image.Resampling.LANCZOS)
    pixels = small.tobytes()  # one byte per pixel in mode "L"
    bits = 0
    for row in range(size):
        for col in range(size):
            left = pixels[row * (size + 1) + col]
            right = pixels[row * (size + 1) + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return f"{bits:016x}"


def hamming(hash_a: str, hash_b: str) -> int:
    return (int(hash_a, HEX_BASE) ^ int(hash_b, HEX_BASE)).bit_count()


def _to_rgb(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        background = Image.new("RGB", rgba.size, WHITE)
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return img.convert("RGB")


def _encode_jpeg(img: Image.Image, quality: int) -> bytes:
    out = io.BytesIO()
    # No exif=, no icc_profile=, and process_upload empties img.info: the
    # output carries no metadata of the upload.
    img.save(out, format="JPEG", quality=quality, optimize=True, progressive=True)
    return out.getvalue()


def process_upload(uploaded) -> ProcessedPhoto:
    """Validate one uploaded file and return processed bytes. Raises ValidationError."""
    name = getattr(uploaded, "name", "") or ""
    if uploaded.size > settings.PHOTO_MAX_BYTES:
        raise ValidationError(
            _("%(name)s is too large. The limit is %(mb)d MB per photo.")
            % {"name": name, "mb": settings.PHOTO_MAX_BYTES // BYTES_PER_MB}
        )
    uploaded.seek(0)
    raw = uploaded.read()
    if not raw:
        raise ValidationError(_("%(name)s is empty.") % {"name": name})

    not_image = ValidationError(
        _("%(name)s is not a photo we can read. Please use JPEG, PNG, WebP or HEIC.")
        % {"name": name}
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            with Image.open(io.BytesIO(raw)) as probe:
                fmt = probe.format
                width, height = probe.size
                probe.verify()
        except (
            UnidentifiedImageError,
            Image.DecompressionBombWarning,
            Image.DecompressionBombError,
        ):
            raise not_image from None
        except Exception:
            raise not_image from None

        if fmt not in ALLOWED_FORMATS:
            raise not_image
        if width * height > settings.PHOTO_MAX_PIXELS:
            raise ValidationError(_("%(name)s has too many pixels.") % {"name": name})
        if min(width, height) < settings.PHOTO_MIN_SIDE:
            raise ValidationError(
                _("%(name)s is too small. Each side must be at least %(px)d pixels.")
                % {"name": name, "px": settings.PHOTO_MIN_SIDE}
            )

        try:
            img = Image.open(io.BytesIO(raw))
            if fmt == "JPEG":
                # Decode at 1/2, 1/4 or 1/8 scale where the result is still
                # at least the stored size: a huge JPEG costs far less CPU.
                max_side = settings.PHOTO_STORED_MAX_SIDE
                img.draft(None, (max_side, max_side))
            img.load()
        except Exception:
            raise not_image from None

    gps = extract_gps(img)
    img = ImageOps.exif_transpose(img)
    img = _to_rgb(img)
    # Pillow writes some of these back on save (a JPEG's comment, for one).
    img.info = {}
    max_side = settings.PHOTO_STORED_MAX_SIDE
    img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    image_bytes = _encode_jpeg(img, quality=PHOTO_JPEG_QUALITY)

    thumb = img.copy()
    thumb_side = settings.PHOTO_THUMB_SIDE
    thumb.thumbnail((thumb_side, thumb_side), Image.Resampling.LANCZOS)
    thumb_bytes = _encode_jpeg(thumb, quality=THUMB_JPEG_QUALITY)

    return ProcessedPhoto(
        image_bytes=image_bytes,
        thumb_bytes=thumb_bytes,
        width=img.width,
        height=img.height,
        sha256=hashlib.sha256(raw).hexdigest(),
        phash=dhash(img),
        gps=gps,
    )
