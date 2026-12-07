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
# Hex digits of the drawn parts' hash kept in the ETag.
ETAG_LENGTH = 32
MAX_BYTES = 300 * 1024
JPEG_QUALITIES = (86, 80, 74, 68, 60)

FONT_PATH = Path(__file__).resolve().parent / "fonts" / "Figtree-wght.ttf"
# Sizes and weights asked of _font, kept for the life of the process.
FONT_CACHE_SIZE = 48
# Figtree's weight axis, as site.css's --weight-regular, -medium, -bold, -heavy.
WEIGHT_REGULAR = 400
WEIGHT_MEDIUM = 500
WEIGHT_BOLD = 700
WEIGHT_HEAVY = 800
# _fit_one_line shrinks the text in these steps down to this size.
FONT_SIZE_STEP = 2
SMALLEST_FONT_SIZE = 12

# Colours, each the site.css token of the same name in lower case
# (PAPER is --page, GOOD is --found).
PAPER = "#ffffff"
TINT = "#f3eefb"
HEAD = "#23135c"
ACCENT = "#5b2aa5"
ON_ACCENT = "#ffffff"
ON_ACCENT_MUTED = "#e2d6f5"
MUTED = "#5c5a66"
GOOD = "#1f6b45"
# site.css's --lost, --found and --spotted.
TYPE_COLOURS = {
    ReportType.LOST: "#b3321f",
    ReportType.FOUND: "#1f6b45",
    ReportType.SPOTTED: "#7a5200",
}
# The band of a report that is no longer active, by PublicReport.ending.
ENDING_COLOURS = {"home": GOOD, "died": MUTED, "closed": GOOD, "expired": MUTED}

# Layout shared by the post and the story, in pixels.
MARGIN = 56
INNER = WIDTH - 2 * MARGIN
GAP = 40
# The corners of the photo and of the bands.
CORNER_RADIUS = 16
# A fully opaque pixel of the photo's rounded mask (mode "L").
OPAQUE = 255
# A photo cut to fill its box keeps its middle across and a little more of its top.
PHOTO_CENTRING = (0.5, 0.4)
# Titles: one line is this many times the font size; the last has this much more below.
TITLE_LINE_HEIGHT = 1.12
TITLE_GAP_BELOW = 12
# Titles fit in this many lines: fewer beside a photo, more on a text-only card.
TITLE_LINES_WITH_PHOTO = 2
TITLE_LINES_TEXT_ONLY = 3
TITLE_SIZES_TEXT_ONLY = range(150, 71, -6)
# The text block's rows: the type line, or the grey "since" line of an ended
# report, then the details (place and date).
TYPE_LINE_SIZE = 56
SINCE_LINE_SIZE = 40
SINCE_STEP = 60
DETAIL_SIZE = 38
# The address row: the site's name, then the typed address this far after it.
SITE_NAME_SIZE = 48
SITE_NAME_GAP = 32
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
STORY_TOP = 250
STORY_BOTTOM = 340
STICKER_BOX = (760, 200)
ADDRESS_SIZES = range(48, 35, -2)

# The post's band: its text inset, the first line's top, the call to action's
# size, an ended report's words' size and the extra height their size needs.
BAND_PADDING = 40
BAND_LINE_TOP = 30
CTA_SIZE = 44
ENDED_SIZE = 56
ENDED_BAND_EXTRA = 8
# The post: title sizes beside a photo, and the description of a text-only card.
POST_TITLE_SIZES_WITH_PHOTO = range(96, 59, -4)
DESCRIPTION_SIZE = 42
DESCRIPTION_GAP_ABOVE = 24

# The story, from the bottom up: the address's centre above the bottom bar, the
# room it takes, the gap above it, the sticker's box, the call to action, or
# the band of an ended report, then the title sizes beside a photo.
STORY_ADDRESS_CENTRE = 46
STORY_ADDRESS_ROOM = 76
STORY_ADDRESS_GAP = 24
STICKER_RADIUS = 24
STICKER_OUTLINE = 6
STICKER_LABEL_SIZE = 40
STICKER_GAP_ABOVE = 32
STORY_CTA_SIZE = 48
STORY_CTA_GAP_ABOVE = 24
STORY_ENDED_BAND_HEIGHT = 140
STORY_ENDED_SIZE = 60
STORY_ENDED_GAP_ABOVE = 32
STORY_TITLE_SIZES_WITH_PHOTO = range(104, 63, -4)
# JPEG's blocks are 16 px: a photo this far from the top bar is not smeared into it.
JPEG_BLOCK = 16

# The preview: the type chip on a photo (inset, height, size, side padding in
# all), the text card without one, and the band of an ended report.
CHIP_INSET = 32
CHIP_HEIGHT = 72
CHIP_SIZE = 40
CHIP_PADDING = 56
PREVIEW_MARGIN = 64
PREVIEW_TYPE_SIZE = 72
PREVIEW_TYPE_TOP = 90
PREVIEW_PLACE_SIZES = range(64, 39, -4)
PREVIEW_PLACE_LINES = 2
PREVIEW_PLACE_TOP = 200
PREVIEW_PLACE_LINE_HEIGHT = 1.15
PREVIEW_DATE_SIZE = 44
PREVIEW_DATE_GAP = 16
PREVIEW_BAND_HEIGHT = 120
PREVIEW_ENDED_SIZE = 64


@functools.lru_cache(maxsize=FONT_CACHE_SIZE)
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
    while size > SMALLEST_FONT_SIZE:
        font = _font(size, weight)
        if _width(text, font) <= width:
            return font
        size -= FONT_SIZE_STEP
    return _font(SMALLEST_FONT_SIZE, weight)


def fitted_photo(photo: Image.Image, size: tuple[int, int]) -> Image.Image:
    """The photo in a box of ``size``: cut to fill it while at least three
    quarters of the photo stay, otherwise whole and centred on a soft tint,
    so a portrait photo is never cut to a band."""
    box_ratio = size[0] / size[1]
    photo_ratio = photo.width / photo.height
    kept = min(box_ratio / photo_ratio, photo_ratio / box_ratio)
    if kept >= KEEP_AT_LEAST:
        return ImageOps.fit(photo, size, method=Image.Resampling.LANCZOS, centering=PHOTO_CENTRING)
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
        (0, 0, photo.width - 1, photo.height - 1), radius=CORNER_RADIUS, fill=OPAQUE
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
    return '"' + hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:ETAG_LENGTH] + '"'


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
        type_font = _font(TYPE_LINE_SIZE, WEIGHT_BOLD)
        words, colour = _type_words(report)
        rows.append((_clip(words, type_font, width), type_font, colour, TYPE_STEP))
    else:
        # The red "NESTALA MAČKA" would contradict the green band: a grey line instead.
        since_font = _font(SINCE_LINE_SIZE, WEIGHT_MEDIUM)
        day = dates.day(report.event_at)
        since = f"{report.chip_label.lower()} {day}"
        rows.append((_clip(since, since_font, width), since_font, MUTED, SINCE_STEP))
    title_font, title = _fit(
        report.name or report.area_name or CITY, WEIGHT_BOLD, title_sizes, width, max_title_lines
    )
    title_step = int(title_font.size * TITLE_LINE_HEIGHT)
    rows += [(line, title_font, HEAD, title_step) for line in title]
    text, font, colour, step = rows[-1]
    rows[-1] = (text, font, colour, step + TITLE_GAP_BELOW)
    detail_font = _font(DETAIL_SIZE, WEIGHT_REGULAR)
    place = _place(report)
    when = dates.full_date(report.event_at)
    if place:
        rows.append((_clip(place, detail_font, width), detail_font, HEAD, DETAIL_STEP))
    rows.append(
        (_clip(f"{report.event_label} {when}", detail_font, width), detail_font, MUTED, DETAIL_STEP)
    )
    return rows, sum(step for *_, step in rows)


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
    site_font = _font(SITE_NAME_SIZE, WEIGHT_BOLD)
    site = settings.SITE_NAME
    address_font = _font(ADDRESS_SIZES[0], WEIGHT_BOLD)
    room = width - _width(site, site_font) - SITE_NAME_GAP
    if _width(typed, address_font) <= room:
        draw.text((x, centre), site, font=site_font, fill=ON_ACCENT_MUTED, anchor="lm")
        x += int(_width(site, site_font)) + SITE_NAME_GAP
    else:
        address_font = _fit_one_line(typed, WEIGHT_BOLD, ADDRESS_SIZES, width)
    draw.text((x, centre), typed, font=address_font, fill=colour, anchor="lm")


def _band(draw, report: PublicReport, top: int, height: int) -> None:
    """The band at the bottom: the call to action or how the report ended,
    then the address to type."""
    fill = ENDING_COLOURS.get(report.ending, ACCENT)
    draw.rounded_rectangle(
        (MARGIN, top, WIDTH - MARGIN, top + height), radius=CORNER_RADIUS, fill=fill
    )
    pad = BAND_PADDING
    if report.is_active:
        line = wording.call_to_action(report.report_type, report.species, report.sex)
        line_font = _font(CTA_SIZE, WEIGHT_BOLD)
    else:
        line = ending_words(report)
        line_font = _font(ENDED_SIZE, WEIGHT_HEAVY)
    draw.text(
        (MARGIN + pad, top + BAND_LINE_TOP),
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
    title_sizes = POST_TITLE_SIZES_WITH_PHOTO if cover else TITLE_SIZES_TEXT_ONLY
    title_lines = TITLE_LINES_WITH_PHOTO if cover else TITLE_LINES_TEXT_ONLY
    rows, block = _text_block(report, title_sizes, title_lines, INNER)
    band_height = PANEL_HEIGHT + CTA_STEP + (ENDED_BAND_EXTRA if not report.is_active else 0)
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
        description_font = _font(DESCRIPTION_SIZE, WEIGHT_REGULAR)
        room = room_bottom - y - GAP
        lines = min(DESCRIPTION_LINES, max(0, room // DESCRIPTION_STEP))
        y += DESCRIPTION_GAP_ABOVE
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
    address_font = _fit_one_line(typed, WEIGHT_BOLD, ADDRESS_SIZES, INNER)
    # Kept 16 px clear of the bar, where the JPEG's blocks would smear it.
    draw.text(
        (centre_x, bottom - STORY_ADDRESS_CENTRE), typed, font=address_font, fill=HEAD, anchor="mm"
    )
    y = bottom - STORY_ADDRESS_ROOM - STORY_ADDRESS_GAP

    if report.is_active:
        box_w, box_h = STICKER_BOX
        box = (centre_x - box_w // 2, y - box_h, centre_x + box_w // 2, y)
        draw.rounded_rectangle(
            box, radius=STICKER_RADIUS, outline=ACCENT, width=STICKER_OUTLINE, fill=TINT
        )
        label_font = _font(STICKER_LABEL_SIZE, WEIGHT_BOLD)
        draw.text(
            (centre_x, y - box_h // 2),
            pgettext("story sticker place", "Link to the report"),
            font=label_font,
            fill=ACCENT,
            anchor="mm",
        )
        y = box[1] - STICKER_GAP_ABOVE
        cta_font = _font(STORY_CTA_SIZE, WEIGHT_HEAVY)
        cta = _clip(
            wording.call_to_action(report.report_type, report.species, report.sex), cta_font, INNER
        )
        draw.text((MARGIN, y - CTA_STEP), cta, font=cta_font, fill=HEAD)
        y -= CTA_STEP + STORY_CTA_GAP_ABOVE
    else:
        band_h = STORY_ENDED_BAND_HEIGHT
        draw.rounded_rectangle(
            (MARGIN, y - band_h, width - MARGIN, y),
            radius=CORNER_RADIUS,
            fill=ENDING_COLOURS[report.ending],
        )
        band_font = _font(STORY_ENDED_SIZE, WEIGHT_HEAVY)
        draw.text(
            (centre_x, y - band_h // 2),
            _clip(ending_words(report), band_font, INNER - 2 * BAND_PADDING),
            font=band_font,
            fill=ON_ACCENT,
            anchor="mm",
        )
        y -= band_h + STORY_ENDED_GAP_ABOVE

    title_sizes = STORY_TITLE_SIZES_WITH_PHOTO if cover else TITLE_SIZES_TEXT_ONLY
    title_lines = TITLE_LINES_WITH_PHOTO if cover else TITLE_LINES_TEXT_ONLY
    rows, block = _text_block(report, title_sizes, title_lines, INNER)
    top = y - block
    if cover is not None:
        # 16 px clear of the top bar: JPEG's 16 px blocks would smear the photo into it.
        photo_top = STORY_TOP + JPEG_BLOCK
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
                cover, (width, height), method=Image.Resampling.LANCZOS, centering=PHOTO_CENTRING
            )
        )
        chip_font = _font(CHIP_SIZE, WEIGHT_BOLD)
        chip = report.chip_label
        chip_w = int(_width(chip, chip_font)) + CHIP_PADDING
        draw.rounded_rectangle(
            (CHIP_INSET, CHIP_INSET, CHIP_INSET + chip_w, CHIP_INSET + CHIP_HEIGHT),
            radius=CHIP_HEIGHT // 2,
            fill=TYPE_COLOURS.get(report.report_type),
        )
        draw.text(
            (CHIP_INSET + chip_w // 2, CHIP_INSET + CHIP_HEIGHT // 2),
            chip,
            font=chip_font,
            fill=ON_ACCENT,
            anchor="mm",
        )
    else:
        margin = PREVIEW_MARGIN
        head_font = _font(PREVIEW_TYPE_SIZE, WEIGHT_HEAVY)
        words, colour = _type_words(report)
        draw.text(
            (margin, PREVIEW_TYPE_TOP),
            _clip(words, head_font, width - 2 * margin),
            font=head_font,
            fill=colour,
        )
        where_font, where = _fit(
            report.area_name or CITY,
            WEIGHT_BOLD,
            PREVIEW_PLACE_SIZES,
            width - 2 * margin,
            PREVIEW_PLACE_LINES,
        )
        y = PREVIEW_PLACE_TOP
        for line in where:
            draw.text((margin, y), line, font=where_font, fill=HEAD)
            y += int(where_font.size * PREVIEW_PLACE_LINE_HEIGHT)
        date_font = _font(PREVIEW_DATE_SIZE, WEIGHT_REGULAR)
        when = dates.full_date(report.event_at)
        draw.text(
            (margin, y + PREVIEW_DATE_GAP),
            f"{report.event_label} {when}",
            font=date_font,
            fill=MUTED,
        )
    if not report.is_active:
        band_h = PREVIEW_BAND_HEIGHT
        draw.rectangle((0, height - band_h, width, height), fill=ENDING_COLOURS[report.ending])
        band_font = _font(PREVIEW_ENDED_SIZE, WEIGHT_HEAVY)
        draw.text(
            (width // 2, height - band_h // 2),
            _short_ending_words(report),
            font=band_font,
            fill=ON_ACCENT,
            anchor="mm",
        )
    return canvas
