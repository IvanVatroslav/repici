"""The 1080x1350 share image of a report, drawn with Pillow.

A portrait picture for social posts and link previews: the cover photo
(cropped to fill its box, never stretched), the report type as a coloured
word, the animal's name or species, the area and date, and the site's name
and the report's short address on a butter panel. It is drawn on request
from a ``PublicReport`` only, so it can show nothing that the public report
page does not show. The photo is opened through Django's storage API, so it
works the same with files on disk and on S3.

Colours and type follow static/css/site.css ("butter and plum"). Lexend is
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
from django.utils.translation import gettext as _
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .models import ReportType, Status
from .public import PublicReport

WIDTH, HEIGHT = 1080, 1350
# Bump when the drawing changes, so cached copies are replaced.
LAYOUT_VERSION = "1"

FONT_PATH = Path(__file__).resolve().parent / "fonts" / "Lexend-wght.ttf"

PAPER = "#fffcf5"
BUTTER = "#fbeec4"
PLUM = "#3b2550"
MUTED = "#65586d"
TYPE_COLOURS = {
    ReportType.LOST: "#b3402a",
    ReportType.FOUND: "#2b724c",
    ReportType.SPOTTED: "#845900",
}

MARGIN = 56
INNER = WIDTH - 2 * MARGIN
GAP = 40
PANEL_HEIGHT = 132
PANEL_TOP = HEIGHT - MARGIN - PANEL_HEIGHT
TYPE_STEP = 80
DETAIL_STEP = 52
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


def _event_label(report: PublicReport) -> str:
    if report.report_type == ReportType.LOST:
        return _("Last seen")
    if report.report_type == ReportType.FOUND:
        return _("Found")
    return _("Seen")


def short_address(report: PublicReport) -> str:
    return f"{settings.SITE_URL}{report.url}".split("://", 1)[-1]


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
        report.area_name,
        report.event_at.isoformat(),
        cover.name if cover else "",
    )
    return '"' + hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:32] + '"'


def render(report: PublicReport) -> bytes:
    """The share image as JPEG bytes.

    Laid out from the bottom up: the butter panel, then the text block above
    it, and the photo fills whatever height is left, so long names never run
    into the panel.
    """
    canvas = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(canvas)
    photo_wanted = report.cover is not None

    # The text, measured before anything is drawn.
    type_font = _font(56, 700)
    type_word = report.report_type_label.upper()
    title_sizes = range(96, 59, -4) if photo_wanted else range(150, 71, -6)
    title_font, title = _fit(
        report.name or report.species_label, 600, title_sizes, INNER, 2 if photo_wanted else 3
    )
    title_step = int(title_font.size * 1.12)
    detail_font = _font(38, 400)
    details = [report.species_label] if report.name else []
    if report.area_name:
        details.append(report.area_name)
    when = dateformat.format(timezone.localtime(report.event_at), "j. n. Y.")
    rows = [(_clip(" · ".join(details), detail_font, INNER), PLUM)] if details else []
    rows.append((_clip(f"{_event_label(report)} {when}", detail_font, INNER), MUTED))
    block = TYPE_STEP + len(title) * title_step + 12 + len(rows) * DETAIL_STEP
    room_bottom = PANEL_TOP - GAP

    photo = None
    if photo_wanted:
        top = room_bottom - block
        box = (MARGIN, MARGIN, WIDTH - MARGIN, top - GAP)
        size = (box[2] - box[0], box[3] - box[1])
        photo = _cover_photo(report, size)
        if photo is not None:
            mask = Image.new("L", size, 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, size[0] - 1, size[1] - 1), radius=30, fill=255
            )
            canvas.paste(photo, box[:2], mask)
            y = top
    if photo is None:
        # A text-only card: the words sit in the middle of the space.
        y = MARGIN + max(0, (room_bottom - MARGIN - block) // 2)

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
        draw.text((MARGIN, y), line, font=title_font, fill=PLUM)
        y += title_step
    y += 12

    # Species (when the title is a name) and area, then the date.
    for text, colour in rows:
        draw.text((MARGIN, y), text, font=detail_font, fill=colour)
        y += DETAIL_STEP

    # The butter panel: where to find the report.
    draw.rounded_rectangle(
        (MARGIN, PANEL_TOP, WIDTH - MARGIN, PANEL_TOP + PANEL_HEIGHT), radius=30, fill=BUTTER
    )
    pad = 40
    centre = PANEL_TOP + PANEL_HEIGHT // 2
    site_font = _font(48, 700)
    site = _clip(settings.SITE_NAME, site_font, INNER // 2)
    draw.text((MARGIN + pad, centre), site, font=site_font, fill=PLUM, anchor="lm")
    address_x = MARGIN + pad + _width(site, site_font) + 32
    address_font = _font(34, 400)
    draw.text(
        (address_x, centre),
        _clip(short_address(report), address_font, int(WIDTH - MARGIN - pad - address_x)),
        font=address_font,
        fill=PLUM,
        anchor="lm",
    )

    out = io.BytesIO()
    canvas.save(out, format="JPEG", quality=88, optimize=True, progressive=True)
    return out.getvalue()
