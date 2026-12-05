"""A report's three share images, drawn with Pillow from a ``PublicReport`` only.

- ``slika.jpg``, 1080x1350 (POST): for social posts and messages. The cover
  photo, what happened to which animal ("NESTALA MAČKA", reports/wording.py)
  in its colour, the animal's name, the area and date, and a band with the
  call to action and the short address to type (``host/QD7JM8``,
  reports/codes.py) in large white letters that are shrunk, never cut.
- ``prica.jpg``, 1080x1920 (STORY): for an Instagram story. The top 250 and
  bottom 340 pixels stay empty for Instagram's own bars, and a marked box
  shows where the "Poveznica" sticker goes, with the address under it.
- ``pregled.jpg``, 1200x630 (PREVIEW): for link previews only. The photo
  fills it with the type chip as on cards; apps print the title beside it.

A photo whose shape is far from its box (a portrait photo in a wide box) is
shown whole on a soft tint instead of being cut to a band. A report that is
no longer active says so on every image: a green band "KOD KUĆE" (or "OGLAS
JE ZATVOREN") or a grey "OGLAS JE ISTEKAO"; its type word becomes a grey
line. Each image is under 300 KB.

The photo is opened through Django's storage API, so it works the same with
files on disk and on S3. Colours and type follow static/css/site.css.
Figtree is the variable TTF from the google/fonts repository (reports/fonts/,
see THIRD_PARTY_NOTICES.md); the web page uses the woff2 files in
static/fonts/, which Pillow cannot read.
"""

import functools
import hashlib
import io
import logging
from pathlib import Path

from django.conf import settings
from django.core.files.storage import default_storage
from django.utils.translation import get_language, pgettext
from PIL import Image, ImageDraw, ImageFont, ImageOps

from core import dates

from . import codes, wording
from .models import ReportType
from .public import PublicReport

logger = logging.getLogger(__name__)

POST, STORY, PREVIEW = "objava", "prica", "pregled"
SIZES = {POST: (1080, 1350), STORY: (1080, 1920), PREVIEW: (1200, 630)}
FILE_SUFFIXES = {STORY: "prica", PREVIEW: "pregled"}
WIDTH, HEIGHT = SIZES[POST]
# Bump when the drawing changes, so cached copies are replaced.
LAYOUT_VERSION = "7"
MAX_BYTES = 300 * 1024
JPEG_QUALITIES = (86, 80, 74, 68, 60)

FONT_PATH = Path(__file__).resolve().parent / "fonts" / "Figtree-wght.ttf"

PAPER = "#ffffff"
TINT = "#f3eefb"
HEAD = "#23135c"
ACCENT = "#5b2aa5"
ON_ACCENT = "#ffffff"
ON_ACCENT_MUTED = "#e2d6f5"
MUTED = "#5c5a66"
GOOD = "#1f6b45"
TYPE_COLOURS = {
    ReportType.LOST: "#b3321f",
    ReportType.FOUND: "#1f6b45",
    ReportType.SPOTTED: "#7a5200",
}
# The band of a report that is no longer active, by PublicReport.ending.
ENDING_COLOURS = {"home": GOOD, "died": MUTED, "closed": GOOD, "expired": MUTED}

MARGIN = 56
INNER = WIDTH - 2 * MARGIN
GAP = 40
PANEL_HEIGHT = 132
TYPE_STEP = 80
DETAIL_STEP = 52
CTA_STEP = 64
DESCRIPTION_LINES = 4
DESCRIPTION_STEP = 58
CITY = "Zagreb"
ELLIPSIS = "…"
# A photo is cut to fill its box only while at least this much of it stays.
KEEP_AT_LEAST = 0.75
# Instagram's own bars on a story (the sizes are from memory: check on a phone).
STORY_TOP, STORY_BOTTOM = 250, 340
STICKER_BOX = (760, 200)
ADDRESS_SIZES = range(48, 35, -2)


@functools.lru_cache(maxsize=48)
def _font(size: int, weight: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(FONT_PATH), size)
    font.set_variation_by_axes([weight])
    return font


def _width(text: str, font: ImageFont.FreeTypeFont) -> float:
    return font.getlength(text)


def _clip(text: str, font: ImageFont.FreeTypeFont, width: int) -> str:
    """The text, cut with an ellipsis if it is wider than ``width``."""
    if _width(text, font) <= width:
        return text
    while text and _width(text.rstrip(" ,.;:-") + ELLIPSIS, font) > width:
        text = text[:-1]
    return text.rstrip(" ,.;:-") + ELLIPSIS


def _wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    """Words broken into lines no wider than ``width`` (a very long word is cut later)."""
    lines: list[str] = []
    for word in text.split():
        if lines and _width(f"{lines[-1]} {word}", font) <= width:
            lines[-1] = f"{lines[-1]} {word}"
        else:
            lines.append(word)
    return lines or [""]


def _fit(
    text: str, weight: int, sizes: range, width: int, max_lines: int
) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    """The largest size at which the text fits in ``max_lines`` lines; at the
    smallest size, extra text is cut with an ellipsis."""
    for size in sizes:
        font = _font(size, weight)
        lines = _wrap(text, font, width)
        if len(lines) <= max_lines and all(_width(line, font) <= width for line in lines):
            return font, lines
    font = _font(sizes[-1], weight)
    lines = _wrap(text, font, width)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] += ELLIPSIS
    return font, [_clip(line, font, width) for line in lines]


def _fit_one_line(text: str, weight: int, sizes: range, width: int) -> ImageFont.FreeTypeFont:
    """The largest size at which ``text`` fits on one line; below the smallest
    size it keeps shrinking, because the text must never be cut."""
    size = sizes[0]
    while size > 12:
        font = _font(size, weight)
        if _width(text, font) <= width:
            return font
        size -= 2
    return _font(12, weight)


def fitted_photo(photo: Image.Image, size: tuple[int, int]) -> Image.Image:
    """The photo in a box of ``size``: cut to fill it while at least three
    quarters of the photo stay, otherwise whole and centred on a soft tint,
    so a portrait photo is never cut to a band."""
    box_ratio = size[0] / size[1]
    photo_ratio = photo.width / photo.height
    kept = min(box_ratio / photo_ratio, photo_ratio / box_ratio)
    if kept >= KEEP_AT_LEAST:
        return ImageOps.fit(photo, size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.4))
    whole = ImageOps.contain(photo, size, method=Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", size, TINT)
    canvas.paste(whole, ((size[0] - whole.width) // 2, (size[1] - whole.height) // 2))
    return canvas


def _has_stored_cover(report: PublicReport) -> bool:
    return report.cover is not None and bool(report.cover.name)


def _open_cover(report: PublicReport) -> Image.Image | None:
    """The cover photo, or None if there is none or its file is missing or
    cannot be decoded."""
    if not _has_stored_cover(report):
        return None
    name = report.cover.name
    try:
        with default_storage.open(name, "rb") as stored:
            img = Image.open(io.BytesIO(stored.read()))
            img.load()
    # A person sharing a lost pet must still get an image, so a missing or
    # broken file (FileNotFoundError, UnidentifiedImageError and truncated
    # data are all OSError) draws it without the photo. A decompression bomb
    # is a broken file too: stored photos were already cut to size on upload.
    except (OSError, Image.DecompressionBombError):
        logger.exception(
            "Share image of report %s drawn without its photo: file %s cannot be read",
            report.public_id,
            name,
        )
        return None
    # Stored photos are already upright RGB JPEGs without metadata.
    return img.convert("RGB")


def _paste_rounded(canvas: Image.Image, photo: Image.Image, at: tuple[int, int]) -> None:
    mask = Image.new("L", photo.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, photo.width - 1, photo.height - 1), radius=16, fill=255
    )
    canvas.paste(photo, at, mask)


def _description_lines(text: str, font: ImageFont.FreeTypeFont, max_lines: int) -> list[str]:
    """The description's first ``max_lines`` lines, the last cut with "…" if more follows."""
    if not text.strip() or max_lines < 1:
        return []
    lines = _wrap(" ".join(text.split()), font, INNER)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = _clip(lines[-1] + ELLIPSIS, font, INNER)
    return [_clip(line, font, INNER) for line in lines]


def ending_words(report: PublicReport) -> str:
    """The band's words for a report that is no longer active, in capitals;
    a pet found no longer alive is said quietly, in its own words."""
    if report.ending == "died":
        return report.status_label
    return {
        "home": pgettext("share image band", "Home"),
        "closed": pgettext("share image band", "The report is closed"),
        "expired": pgettext("share image band", "The report has expired"),
    }[report.ending].upper()


def _short_ending_words(report: PublicReport) -> str:
    if report.ending == "died":
        return report.status_label
    return {
        "home": pgettext("share image band", "Home"),
        "closed": pgettext("preview band", "Closed"),
        "expired": pgettext("preview band", "Expired"),
    }[report.ending].upper()


def _type_words(report: PublicReport) -> tuple[str, str]:
    """The headline as the image's type line and its colour: an animal no
    longer alive in plain grey words, never in capitals or the found green."""
    if report.is_dead:
        return report.headline, MUTED
    return report.headline.upper(), TYPE_COLOURS.get(report.report_type)


def etag(report: PublicReport, kind: str = POST) -> str:
    """Changes whenever anything drawn on the image changes."""
    cover = report.cover
    parts = (
        LAYOUT_VERSION,
        kind,
        get_language() or "",
        settings.SITE_NAME,
        settings.SITE_URL,
        report.public_id,
        report.report_type,
        str(report.is_dead),
        report.status,
        report.ending,
        report.name,
        report.species,
        report.sex,
        report.area_name,
        report.event_at.isoformat(),
        cover.name if cover else "",
        report.description,
    )
    return '"' + hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:32] + '"'


def jpeg(canvas: Image.Image) -> bytes:
    """The picture as a JPEG under MAX_BYTES (the quality steps down if needed)."""
    for quality in JPEG_QUALITIES:
        out = io.BytesIO()
        canvas.save(out, format="JPEG", quality=quality, optimize=True, progressive=True)
        if out.tell() <= MAX_BYTES:
            break
    return out.getvalue()


def render(report: PublicReport, kind: str = POST) -> tuple[bytes, bool]:
    """One of the three images as JPEG bytes, and whether it is whole: False
    when the report's photo could not be read, so callers do not keep it."""
    drawing = {POST: _draw_post, STORY: _draw_story, PREVIEW: _draw_preview}[kind]
    cover = _open_cover(report)
    return jpeg(drawing(report, cover)), cover is not None or not _has_stored_cover(report)


# --- Shared parts of the post and the story -----------------------------------------


def _place(report: PublicReport) -> str:
    """Where, with the city unless the area already names it; "" when the
    title already is the place (an unnamed animal)."""
    place = report.area_name if report.name else ""
    if CITY.lower() not in (report.area_name or "").lower() and (report.name or report.area_name):
        place = f"{place}, {CITY}" if place else CITY
    return place


def _text_block(report: PublicReport, title_sizes: range, max_title_lines: int, width: int):
    """The type line, the title and the detail rows, measured: (rows, height)."""
    rows = []
    if report.is_active:
        type_font = _font(56, 700)
        words, colour = _type_words(report)
        rows.append((_clip(words, type_font, width), type_font, colour, TYPE_STEP))
    else:
        # The red "NESTALA MAČKA" would contradict the green band: a grey line instead.
        since_font = _font(40, 500)
        day = dates.day(report.event_at)
        since = f"{report.chip_label.lower()} {day}"
        rows.append((_clip(since, since_font, width), since_font, MUTED, 60))
    title_font, title = _fit(
        report.name or report.area_name or CITY, 700, title_sizes, width, max_title_lines
    )
    title_step = int(title_font.size * 1.12)
    rows += [(line, title_font, HEAD, title_step) for line in title]
    rows[-1] = (*rows[-1][:3], rows[-1][3] + 12)
    detail_font = _font(38, 400)
    place = _place(report)
    when = dates.full_date(report.event_at)
    if place:
        rows.append((_clip(place, detail_font, width), detail_font, HEAD, DETAIL_STEP))
    rows.append(
        (_clip(f"{report.event_label} {when}", detail_font, width), detail_font, MUTED, DETAIL_STEP)
    )
    return rows, sum(row[3] for row in rows)


def _draw_rows(draw, rows, x: int, y: int) -> int:
    for text, font, colour, step in rows:
        draw.text((x, y), text, font=font, fill=colour)
        y += step
    return y


def _address_row(draw, report: PublicReport, box: tuple[int, int, int], colour: str) -> None:
    """The site's name and the typed address on one line, centred on ``box``'s
    middle line (x, centre y, width). The name goes first when there is no
    room; the address shrinks from 48 px to 36 px and below, never cut."""
    x, centre, width = box
    typed = codes.typed_address(report.public_id)
    site_font = _font(48, 700)
    site = settings.SITE_NAME
    address_font = _font(ADDRESS_SIZES[0], 700)
    room = width - _width(site, site_font) - 32
    if _width(typed, address_font) <= room:
        draw.text((x, centre), site, font=site_font, fill=ON_ACCENT_MUTED, anchor="lm")
        x += int(_width(site, site_font)) + 32
    else:
        address_font = _fit_one_line(typed, 700, ADDRESS_SIZES, width)
    draw.text((x, centre), typed, font=address_font, fill=colour, anchor="lm")


def _band(draw, report: PublicReport, top: int, height: int) -> None:
    """The band at the bottom: the call to action or how the report ended,
    then the address to type."""
    fill = ENDING_COLOURS.get(report.ending, ACCENT)
    draw.rounded_rectangle((MARGIN, top, WIDTH - MARGIN, top + height), radius=16, fill=fill)
    pad = 40
    if report.is_active:
        line = wording.call_to_action(report.report_type, report.species, report.sex)
        line_font = _font(44, 700)
    else:
        line = ending_words(report)
        line_font = _font(56, 800)
    draw.text(
        (MARGIN + pad, top + 30),
        _clip(line, line_font, INNER - 2 * pad),
        font=line_font,
        fill=ON_ACCENT,
    )
    centre = top + height - PANEL_HEIGHT // 2
    _address_row(draw, report, (MARGIN + pad, centre, INNER - 2 * pad), ON_ACCENT)


# --- The post, 1080x1350 -------------------------------------------------------------


def _draw_post(report: PublicReport, cover: Image.Image | None) -> Image.Image:
    """Laid out from the bottom up: the band, then the text block above it,
    and the photo fills whatever height is left, so long names never run
    into the band."""
    canvas = Image.new("RGB", SIZES[POST], PAPER)
    draw = ImageDraw.Draw(canvas)
    title_sizes = range(96, 59, -4) if cover else range(150, 71, -6)
    rows, block = _text_block(report, title_sizes, 2 if cover else 3, INNER)
    band_height = PANEL_HEIGHT + CTA_STEP + (8 if not report.is_active else 0)
    band_top = HEIGHT - MARGIN - band_height
    room_bottom = band_top - GAP // 2

    if cover is not None:
        top = room_bottom - block
        size = (INNER, top - GAP - MARGIN)
        _paste_rounded(canvas, fitted_photo(cover, size), (MARGIN, MARGIN))
        _draw_rows(draw, rows, MARGIN, top)
    else:
        # A text-only card starts at the top and uses the photo's room for up
        # to four lines of the description, so there is no empty top third.
        y = _draw_rows(draw, rows, MARGIN, MARGIN + GAP)
        description_font = _font(42, 400)
        room = room_bottom - y - GAP
        lines = min(DESCRIPTION_LINES, max(0, room // DESCRIPTION_STEP))
        y += 24
        for line in _description_lines(report.description, description_font, lines):
            draw.text((MARGIN, y), line, font=description_font, fill=HEAD)
            y += DESCRIPTION_STEP

    _band(draw, report, band_top, band_height)
    return canvas


# --- The story, 1080x1920 ------------------------------------------------------------


def _draw_story(report: PublicReport, cover: Image.Image | None) -> Image.Image:
    """Inside Instagram's bars, from the bottom up: the address to type, the
    marked place for the link sticker (or, when the report has ended, a band
    that says so), the call to action, the text block, and the photo."""
    width, height = SIZES[STORY]
    canvas = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(canvas)
    bottom = height - STORY_BOTTOM
    centre_x = width // 2

    typed = codes.typed_address(report.public_id)
    address_font = _fit_one_line(typed, 700, ADDRESS_SIZES, INNER)
    # Kept 16 px clear of the bar, where the JPEG's blocks would smear it.
    draw.text((centre_x, bottom - 46), typed, font=address_font, fill=HEAD, anchor="mm")
    y = bottom - 76 - 24

    if report.is_active:
        box_w, box_h = STICKER_BOX
        box = (centre_x - box_w // 2, y - box_h, centre_x + box_w // 2, y)
        draw.rounded_rectangle(box, radius=24, outline=ACCENT, width=6, fill=TINT)
        label_font = _font(40, 700)
        draw.text(
            (centre_x, y - box_h // 2),
            pgettext("story sticker place", "Link to the report"),
            font=label_font,
            fill=ACCENT,
            anchor="mm",
        )
        y = box[1] - 32
        cta_font = _font(48, 800)
        cta = _clip(
            wording.call_to_action(report.report_type, report.species, report.sex), cta_font, INNER
        )
        draw.text((MARGIN, y - CTA_STEP), cta, font=cta_font, fill=HEAD)
        y -= CTA_STEP + 24
    else:
        band_h = 140
        draw.rounded_rectangle(
            (MARGIN, y - band_h, width - MARGIN, y),
            radius=16,
            fill=ENDING_COLOURS[report.ending],
        )
        band_font = _font(60, 800)
        draw.text(
            (centre_x, y - band_h // 2),
            _clip(ending_words(report), band_font, INNER - 80),
            font=band_font,
            fill=ON_ACCENT,
            anchor="mm",
        )
        y -= band_h + 32

    title_sizes = range(104, 63, -4) if cover else range(150, 71, -6)
    rows, block = _text_block(report, title_sizes, 2 if cover else 3, INNER)
    top = y - block
    if cover is not None:
        # 16 px clear of the top bar: JPEG's 16 px blocks would smear the photo into it.
        photo_top = STORY_TOP + 16
        size = (INNER, top - GAP - photo_top)
        _paste_rounded(canvas, fitted_photo(cover, size), (MARGIN, photo_top))
        _draw_rows(draw, rows, MARGIN, top)
    else:
        _draw_rows(draw, rows, MARGIN, STORY_TOP + GAP)
    return canvas


# --- The preview, 1200x630 -----------------------------------------------------------


def _draw_preview(report: PublicReport, cover: Image.Image | None) -> Image.Image:
    """The photo filling the picture with the type chip as on cards; apps
    print the title and description beside it. Without a photo, a text card."""
    width, height = SIZES[PREVIEW]
    canvas = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(canvas)
    if cover is not None:
        canvas.paste(
            ImageOps.fit(
                cover, (width, height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.4)
            )
        )
        chip_font = _font(40, 700)
        chip = report.chip_label
        chip_w = int(_width(chip, chip_font)) + 56
        draw.rounded_rectangle(
            (32, 32, 32 + chip_w, 32 + 72), radius=36, fill=TYPE_COLOURS.get(report.report_type)
        )
        draw.text((32 + chip_w // 2, 68), chip, font=chip_font, fill=ON_ACCENT, anchor="mm")
    else:
        margin = 64
        head_font = _font(72, 800)
        words, colour = _type_words(report)
        draw.text(
            (margin, 90), _clip(words, head_font, width - 2 * margin), font=head_font, fill=colour
        )
        where_font, where = _fit(
            report.area_name or CITY, 700, range(64, 39, -4), width - 2 * margin, 2
        )
        y = 200
        for line in where:
            draw.text((margin, y), line, font=where_font, fill=HEAD)
            y += int(where_font.size * 1.15)
        date_font = _font(44, 400)
        when = dates.full_date(report.event_at)
        draw.text((margin, y + 16), f"{report.event_label} {when}", font=date_font, fill=MUTED)
    if not report.is_active:
        band_h = 120
        draw.rectangle((0, height - band_h, width, height), fill=ENDING_COLOURS[report.ending])
        band_font = _font(64, 800)
        draw.text(
            (width // 2, height - band_h // 2),
            _short_ending_words(report),
            font=band_font,
            fill=ON_ACCENT,
            anchor="mm",
        )
    return canvas
