"""Test photos, generated on the fly, plus four real cat photos.

A photo's file name says what it is:

* ``<colour>-<anything>.jpg|png|webp``: 800 x 600, mostly that colour (a
  small patch derived from the name makes every file unique);
* ``tiny-...``: 300 x 200, below the app's minimum side;
* ``...-gps-<place>.jpg``: a JPEG with the place's coordinates in its EXIF;
* ``....heic``: a real HEIC (as an iPhone takes them), encoded by pillow-heif;
* ``not-a-photo...``: a text file with an image extension;
* the names in ``cc0/`` (``myshinka-1.jpg`` to ``myshinka-3.jpg``, one cat
  photographed in 2014 and 2015, and ``tuffy-1.jpg``, another cat): real
  photos their photographers released into the public domain (CC0), for the
  look-alike scenarios, because the real matching model cannot tell drawn
  animals apart. Sources: THIRD_PARTY_NOTICES.md. ``myshinka-2-mirrored.jpg``
  is that photo mirrored.
"""

import hashlib
import io
import shutil
from fractions import Fraction
from pathlib import Path

import pillow_heif
from PIL import Image

from .places import PLACES

pillow_heif.register_heif_opener()

COLOURS = {
    "ginger": (226, 120, 38),
    "black": (22, 22, 22),
    "white": (242, 242, 242),
    "grey": (128, 128, 128),
    "brown": (110, 66, 30),
    "cream": (238, 220, 180),
    "red": (200, 30, 30),
    "green": (40, 160, 60),
    "blue": (40, 70, 200),
    "yellow": (230, 210, 40),
    "purple": (120, 40, 150),
    "teal": (20, 140, 140),
}
GPS_IFD = 0x8825
CC0_DIR = Path(__file__).resolve().parent / "cc0"


def colour_of(name: str) -> tuple[int, int, int]:
    first = Path(name).name.split("-")[0].lower()
    return COLOURS.get(first, COLOURS["teal"])


def _image(name: str, size: tuple[int, int]) -> Image.Image:
    img = Image.new("RGB", size, colour_of(name))
    digest = hashlib.sha256(name.encode()).digest()
    # Four patches placed by the name: two names rarely share a perceptual
    # hash, which the site treats as the same photo (flags/screening.py).
    for i in range(0, 20, 5):
        patch = Image.new("RGB", (40, 40), (digest[i], digest[i + 1], digest[i + 2]))
        img.paste(patch, (digest[i + 3] * 3 % (size[0] - 40), digest[i + 4] * 2 % (size[1] - 40)))
    return img


def _dms(value: float) -> tuple[Fraction, Fraction, Fraction]:
    value = abs(value)
    degrees = int(value)
    minutes_full = (value - degrees) * 60
    minutes = int(minutes_full)
    seconds = Fraction(round((minutes_full - minutes) * 60 * 10000), 10000)
    return Fraction(degrees), Fraction(minutes), seconds


def gps_exif(lat: float, lng: float) -> Image.Exif:
    exif = Image.Exif()
    exif[0x010F] = "BDD Camera"  # Make
    gps = exif.get_ifd(GPS_IFD)
    gps[1] = "N" if lat >= 0 else "S"
    gps[2] = _dms(lat)
    gps[3] = "E" if lng >= 0 else "W"
    gps[4] = _dms(lng)
    return exif


def place_in_name(name: str) -> tuple[float, float] | None:
    lowered = name.lower()
    if "-gps-" not in lowered:
        return None
    key = Path(lowered).stem.split("-gps-", 1)[1]
    for place, coords in PLACES.items():
        if place.lower() == key:
            return coords
    raise KeyError(f"Unknown place {key!r} in photo name {name!r}; known: {list(PLACES)}")


def make(name: str, directory: Path) -> Path:
    """Create the photo described by ``name`` in ``directory`` and return its path."""
    path = directory / name
    if path.exists():
        return path
    real = CC0_DIR / name
    if real.is_file():
        shutil.copyfile(real, path)
        return path
    mirrored = CC0_DIR / name.replace("-mirrored", "")
    if name.endswith("-mirrored.jpg") and mirrored.is_file():
        # The same cat as another report's photo, in a photo the site does
        # not take for the same one (flags/screening.py holds those).
        with Image.open(mirrored) as original:
            original.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(path, quality=90)
        return path
    lowered = name.lower()
    if lowered.startswith("not-a-photo"):
        path.write_text("This is a shopping list, not a photo.\nmlijeko, kruh, hrana za mačke\n")
        return path
    size = (300, 200) if lowered.startswith("tiny") else (800, 600)
    img = _image(name, size)
    if lowered.startswith("huge"):
        # A real photo followed by 11 MB of padding: over the 10 MB limit,
        # yet its first 10 MB still decode as a photo.
        with path.open("wb") as out:
            img.save(out, format="JPEG", quality=90)
            out.write(b"\0" * (11 * 1024 * 1024))
        return path
    suffix = path.suffix.lower()
    if suffix == ".heic":
        img.save(path, format="HEIF", quality=80)
    elif suffix == ".png":
        img.save(path, format="PNG")
    elif suffix == ".webp":
        img.save(path, format="WEBP")
    else:
        coords = place_in_name(name)
        if coords:
            img.save(path, format="JPEG", quality=90, exif=gps_exif(*coords))
        else:
            img.save(path, format="JPEG", quality=90)
    return path


def average_colour(data: bytes) -> tuple[int, int, int]:
    with Image.open(io.BytesIO(data)) as img:
        return img.convert("RGB").resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))


def close_to(a, b, tolerance: int = 40) -> bool:
    return all(abs(x - y) <= tolerance for x, y in zip(a, b, strict=True))


def describe(data: bytes) -> dict:
    """What a downloaded image file really is and what metadata it carries."""
    with Image.open(io.BytesIO(data)) as img:
        exif = img.getexif()
        return {
            "format": img.format,
            "size": img.size,
            "exif_tags": len(exif),
            "gps": dict(exif.get_ifd(GPS_IFD)),
            "has_exif_block": b"Exif\x00\x00" in data,
        }
