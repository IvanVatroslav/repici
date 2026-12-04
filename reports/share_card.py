"""The 1080x1350 share image of a report, drawn with Pillow.

A portrait picture for social posts and link previews: the cover photo
(cropped to fill its box, never stretched), what happened to which animal
("NESTALA MAČKA", reports/wording.py) in its colour, the animal's name, the
area and date, and a solid violet band with the call to action, the site's
name and the report's short address. Without a photo (a sighting may have none)
the words start at the top and up to four lines of the description fill the
photo's room. It is drawn on request
from a ``PublicReport`` only, so it can show nothing that the public report
page does not show. The photo is opened through Django's storage API, so it
works the same with files on disk and on S3.

Colours and type follow static/css/site.css. Figtree is
the variable TTF from the google/fonts repository (reports/fonts/, see
THIRD_PARTY_NOTICES.md); the web page uses the woff2 files in static/fonts/,
which Pillow cannot read.
"""

import functools
import hashlib
import io
from pathlib import Path

from django.conf import settings
from django.core.files.storage import default_storage
from django.utils import dateformat, timezone
from django.utils.translation import get_language
from PIL import Image, ImageDraw, ImageFont, ImageOps

from core.links import display_address

from . import wording
from .models import ReportType, Status
from .public import PublicReport

WIDTH, HEIGHT = 1080, 1350
# Bump when the drawing changes, so cached copies are replaced.
LAYOUT_VERSION = "5"

FONT_PATH = Path(__file__).resolve().parent / "fonts" / "Figtree-wght.ttf"

PAPER = "#ffffff"
HEAD = "#23135c"
ACCENT = "#5b2aa5"
ON_ACCENT = "#ffffff"
ON_ACCENT_MUTED = "#e2d6f5"
MUTED = "#5c5a66"
TYPE_COLOURS = {
    ReportType.LOST: "#b3321f",
    ReportType.FOUND: "#1f6b45",
    ReportType.SPOTTED: "#7a5200",
}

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


@functools.lru_cache(maxsize=32)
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
    while text and _width(text.rstrip() + ELLIPSIS, font) > width:
        text = text[:-1]
    return text.rstrip() + ELLIPSIS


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


def _cover_photo(report: PublicReport, size: tuple[int, int]) -> Image.Image | None:
    """The cover photo cropped to fill ``size``, or None if there is none or it
    cannot be read."""
    cover = report.cover
    if cover is None or not cover.name:
        return None
    try:
        with default_storage.open(cover.name, "rb") as stored:
            img = Image.open(io.BytesIO(stored.read()))
            img.load()
    except Exception:
        return None
    # Stored photos are already upright RGB JPEGs without metadata.
    return ImageOps.fit(
        img.convert("RGB"), size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.4)
    )


def _description_lines(text: str, font: ImageFont.FreeTypeFont, max_lines: int) -> list[str]:
    """The description's first ``max_lines`` lines, the last cut with "…" if more follows."""
    if not text.strip() or max_lines < 1:
        return []
    lines = _wrap(" ".join(text.split()), font, INNER)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = _clip(lines[-1] + ELLIPSIS, font, INNER)
    return [_clip(line, font, INNER) for line in lines]


def etag(report: PublicReport) -> str:
    """Changes whenever anything drawn on the image changes."""
    cover = report.cover
    parts = (
        LAYOUT_VERSION,
        get_language() or "",
        settings.SITE_NAME,
        settings.SITE_URL,
        report.public_id,
        report.report_type,
        report.status,
        report.name,
        report.species,
        report.sex,
        report.area_name,
        report.event_at.isoformat(),
        cover.name if cover else "",
        report.description,
    )
    return '"' + hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:32] + '"'


def render(report: PublicReport) -> bytes:
    """The share image as JPEG bytes.

    Laid out from the bottom up: the violet band, then the text block above
    it, and the photo fills whatever height is left, so long names never run
    into the panel.
    """
    canvas = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(canvas)
    photo_wanted = report.cover is not None

    # The text, measured before anything is drawn.
    type_font = _font(56, 700)
    type_word = _clip(report.headline.upper(), type_font, INNER)
    title_sizes = range(96, 59, -4) if photo_wanted else range(150, 71, -6)
    # The name, or for an unnamed animal the place: the headline already says what it is.
    title_font, title = _fit(
        report.name or report.area_name or CITY,
        700,
        title_sizes,
        INNER,
        2 if photo_wanted else 3,
    )
    title_step = int(title_font.size * 1.12)
    detail_font = _font(38, 400)
    # Where, with the city unless the area already names it.
    place = report.area_name if report.name else ""
    if CITY.lower() not in (report.area_name or "").lower() and (report.name or report.area_name):
        place = f"{place}, {CITY}" if place else CITY
    when = dateformat.format(timezone.localtime(report.event_at), "j. n. Y.")
    rows = [(_clip(place, detail_font, INNER), HEAD)] if place else []
    rows.append((_clip(f"{report.event_label} {when}", detail_font, INNER), MUTED))
    block = TYPE_STEP + len(title) * title_step + 12 + len(rows) * DETAIL_STEP
    active = report.status == Status.ACTIVE
    # The band grows by a line for the call to action, which only an active report has.
    band_height = PANEL_HEIGHT + CTA_STEP if active else PANEL_HEIGHT
    band_top = HEIGHT - MARGIN - band_height
    room_bottom = band_top - GAP // 2

    photo = None
    if photo_wanted:
        top = room_bottom - block
        box = (MARGIN, MARGIN, WIDTH - MARGIN, top - GAP)
        size = (box[2] - box[0], box[3] - box[1])
        photo = _cover_photo(report, size)
        if photo is not None:
            mask = Image.new("L", size, 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, size[0] - 1, size[1] - 1), radius=16, fill=255
            )
            canvas.paste(photo, box[:2], mask)
            y = top
    description = []
    if photo is None:
        # A text-only card starts at the top and uses the photo's room for up
        # to four lines of the description, so there is no empty top third.
        y = MARGIN + GAP
        description_font = _font(42, 400)
        room = room_bottom - y - block - GAP
        lines = min(DESCRIPTION_LINES, max(0, room // DESCRIPTION_STEP))
        description = _description_lines(report.description, description_font, lines)

    # The type word in its colour, and the status when the report is no longer active.
    draw.text((MARGIN, y), type_word, font=type_font, fill=TYPE_COLOURS.get(report.report_type))
    if report.status != Status.ACTIVE:
        x = MARGIN + _width(type_word, type_font) + 24
        status_font = _font(44, 500)
        draw.text(
            (x, y + 9),
            _clip(f"· {report.status_label}", status_font, int(WIDTH - MARGIN - x)),
            font=status_font,
            fill=MUTED,
        )
    y += TYPE_STEP

    # The animal's name, or its species when it has no name.
    for line in title:
        draw.text((MARGIN, y), line, font=title_font, fill=HEAD)
        y += title_step
    y += 12

    # Species (when the title is a name) and area, then the date.
    for text, colour in rows:
        draw.text((MARGIN, y), text, font=detail_font, fill=colour)
        y += DETAIL_STEP

    if description:
        y += 24
        for line in description:
            draw.text((MARGIN, y), line, font=description_font, fill=HEAD)
            y += DESCRIPTION_STEP

    # The violet band: the call to action, then where to find the report.
    draw.rounded_rectangle(
        (MARGIN, band_top, WIDTH - MARGIN, band_top + band_height), radius=16, fill=ACCENT
    )
    pad = 40
    if active:
        cta_font = _font(44, 700)
        draw.text(
            (MARGIN + pad, band_top + 30),
            _clip(
                wording.call_to_action(report.report_type, report.species, report.sex),
                cta_font,
                INNER - 2 * pad,
            ),
            font=cta_font,
            fill=ON_ACCENT,
        )
    centre = band_top + band_height - PANEL_HEIGHT // 2
    site_font = _font(48, 700)
    site = _clip(settings.SITE_NAME, site_font, INNER // 2)
    draw.text((MARGIN + pad, centre), site, font=site_font, fill=ON_ACCENT, anchor="lm")
    address_x = MARGIN + pad + _width(site, site_font) + 32
    address_font = _font(34, 400)
    draw.text(
        (address_x, centre),
        _clip(display_address(report.url), address_font, int(WIDTH - MARGIN - pad - address_x)),
        font=address_font,
        fill=ON_ACCENT_MUTED,
        anchor="lm",
    )

    out = io.BytesIO()
    canvas.save(out, format="JPEG", quality=88, optimize=True, progressive=True)
    return out.getvalue()
