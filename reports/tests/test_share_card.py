"""reports/share_card.py: the three share images' sizes, bands, photo boxes and text fitting."""

import io
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest import mock

from django.core.files.storage import FileSystemStorage
from django.test import SimpleTestCase, override_settings
from PIL import Image, ImageColor, ImageFilter

from reports import share_card
from reports.public import PublicPhoto
from reports.share_card import ELLIPSIS, INNER, _description_lines, _fit_one_line, _font, _width
from reports.tests.test_public import ACTIVE_LOST_CAT

FONT = _font(share_card.DESCRIPTION_SIZE, share_card.WEIGHT_REGULAR)
NO_PHOTO = replace(ACTIVE_LOST_CAT, photos=[])
OUTCOMES = {"active": "", "resolved": "home", "expired": ""}
COVER_NAME = "reports/2026/12/mrvica.jpg"
LANDSCAPE_SIZE = (800, 600)
PORTRAIT_SIZE = (600, 800)
BLACK = (0, 0, 0)
POST_SIZE = (1080, 1350)
STORY_SIZE = (1080, 1920)
PREVIEW_SIZE = (1200, 630)
DESCRIPTION_REPEATS = 20
# Fine noise, softened a little: about the detail of a full-frame photo.
NOISE_SIGMA = 60
BLUR_RADIUS = 1.5
COLOUR_CHANNELS = 3
# A JPEG shifts a flat colour by a few levels.
COLOUR_TOLERANCE = 12
# How far inside a band or a box a pixel is read, clear of anti-aliased edges.
BAND_INSET = 8
EDGE_INSET = 2
# JPEG may tint white by a few levels, never as dark as a word.
NEAR_WHITE = 245
PHOTO_BOX = (968, 680)
# A band narrower than the card, so the long address has to shrink.
NARROW_BAND = INNER - 80
WITH_STORED_PHOTO = replace(
    ACTIVE_LOST_CAT,
    photos=[
        PublicPhoto(
            url="/media/m.jpg",
            thumb_url="",
            width=LANDSCAPE_SIZE[0],
            height=LANDSCAPE_SIZE[1],
            name=COVER_NAME,
        )
    ],
)


def _picture(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


class CoverTests(SimpleTestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.folder = Path(folder)
        self.enterContext(
            mock.patch.object(share_card, "default_storage", FileSystemStorage(location=folder))
        )

    def _store(self, data: bytes) -> None:
        path = self.folder / COVER_NAME
        path.parent.mkdir(parents=True)
        path.write_bytes(data)

    def _assert_drawn_without_photo_and_logged_once(self):
        with self.assertLogs("reports.share_card", level="ERROR") as logs:
            self.assertIsNone(share_card._open_cover(WITH_STORED_PHOTO))
        self.assertEqual(len(logs.records), 1)
        self.assertIn(WITH_STORED_PHOTO.public_id, logs.output[0])
        self.assertIn(COVER_NAME, logs.output[0])

    def test_a_missing_photo_file_gives_no_cover_and_one_error_naming_the_report(self):
        """A photo lost after an interrupted rename must not vanish from share images silently."""
        self._assert_drawn_without_photo_and_logged_once()

    def test_a_file_that_is_not_an_image_gives_no_cover_and_one_error(self):
        """A broken stored photo still gives a share image, and someone hears about it."""
        self._store(b"not a picture")
        self._assert_drawn_without_photo_and_logged_once()

    def test_an_error_that_is_not_about_the_file_propagates(self):
        """A programming error must not hide behind the no-photo fallback."""
        bug = TypeError("bug")
        with (
            mock.patch.object(share_card.default_storage, "open", side_effect=bug),
            self.assertRaises(TypeError),
        ):
            share_card._open_cover(WITH_STORED_PHOTO)

    def test_only_a_picture_drawn_without_its_unreadable_photo_is_marked_not_whole(self):
        """The view caches only whole pictures, so one bad read does not stick for an hour."""
        with self.assertLogs("reports.share_card", level="ERROR"):
            self.assertFalse(share_card.render(WITH_STORED_PHOTO)[1])
        self.assertTrue(share_card.render(NO_PHOTO)[1])
        photo = io.BytesIO()
        Image.new("RGB", LANDSCAPE_SIZE, "#000000").save(photo, format="JPEG")
        self._store(photo.getvalue())
        self.assertTrue(share_card.render(WITH_STORED_PHOTO)[1])


def _near(colour: tuple, hex_colour: str, tolerance: int = COLOUR_TOLERANCE) -> bool:
    wanted = ImageColor.getrgb(hex_colour)
    return all(abs(a - b) <= tolerance for a, b in zip(colour, wanted, strict=True))


class DescriptionLinesTests(SimpleTestCase):
    def test_no_description_draws_nothing(self):
        """A blank description leaves no empty lines on the card."""
        self.assertEqual(_description_lines("  \n ", FONT, share_card.DESCRIPTION_LINES), [])

    def test_a_long_description_stops_at_four_lines_with_an_ellipsis(self):
        """More text than fits ends in "…", and no line is wider than the card."""
        description = "Riđi mačak s bijelim šapama, plašljiv. " * DESCRIPTION_REPEATS
        lines = _description_lines(description, FONT, share_card.DESCRIPTION_LINES)
        self.assertEqual(len(lines), share_card.DESCRIPTION_LINES)
        self.assertTrue(lines[-1].endswith(ELLIPSIS))
        self.assertTrue(all(_width(line, FONT) <= INNER for line in lines))


@override_settings(SITE_URL="https://repici.example", TIME_ZONE="Europe/Zagreb")
class ImageTests(SimpleTestCase):
    def test_each_image_has_its_size_and_stays_under_300_kb(self):
        """WhatsApp drops preview images over about 300 KB; stories need 9:16, previews 1.91:1."""
        sizes = {
            share_card.POST: POST_SIZE,
            share_card.STORY: STORY_SIZE,
            share_card.PREVIEW: PREVIEW_SIZE,
        }
        for kind, size in sizes.items():
            data, _is_whole = share_card.render(NO_PHOTO, kind)
            self.assertEqual(_picture(data).size, size, kind)
            self.assertLessEqual(len(data), share_card.MAX_BYTES, kind)

    def test_a_detailed_photo_is_saved_at_a_lower_quality_to_stay_under_300_kb(self):
        """A full-frame photo at the first quality is about 315 KB, over WhatsApp's limit."""
        noise = Image.effect_noise(share_card.SIZES[share_card.STORY], NOISE_SIGMA)
        blurred = noise.filter(ImageFilter.GaussianBlur(BLUR_RADIUS))
        texture = Image.merge("RGB", [blurred] * COLOUR_CHANNELS)
        self.assertLessEqual(len(share_card.jpeg(texture)), share_card.MAX_BYTES)

    def test_a_resolved_lost_report_gets_a_green_band_and_an_expired_one_a_grey_band(self):
        """A share that still looks like an alarm after the cat is home misleads people."""
        width, height = share_card.SIZES[share_card.POST]
        band = (share_card.MARGIN + BAND_INSET, height - share_card.MARGIN - BAND_INSET)
        pictures = {
            status: _picture(
                share_card.render(replace(NO_PHOTO, status=status, outcome=OUTCOMES[status]))[0]
            )
            for status in ("active", "resolved", "expired")
        }
        self.assertTrue(_near(pictures["active"].getpixel(band), share_card.ACCENT))
        self.assertTrue(_near(pictures["resolved"].getpixel(band), share_card.GOOD))
        self.assertTrue(_near(pictures["expired"].getpixel(band), share_card.MUTED))
        preview = _picture(
            share_card.render(replace(NO_PHOTO, status="resolved", outcome="home"), "pregled")[0]
        )
        self.assertTrue(
            _near(preview.getpixel((BAND_INSET, PREVIEW_SIZE[1] - BAND_INSET)), share_card.GOOD)
        )

    def test_a_pet_found_no_longer_alive_gets_a_quiet_grey_band_in_its_own_words(self):
        """A green "KOD KUĆE"-style band in capitals would read as a celebration."""
        died = replace(NO_PHOTO, status="resolved", outcome="died", status_label="Nije živa")
        self.assertEqual(share_card.ending_words(died), "Nije živa")
        width, height = share_card.SIZES[share_card.POST]
        band = (share_card.MARGIN + BAND_INSET, height - share_card.MARGIN - BAND_INSET)
        picture = _picture(share_card.render(died)[0])
        self.assertTrue(_near(picture.getpixel(band), share_card.MUTED))

    def test_the_story_keeps_instagrams_bars_empty(self):
        """Instagram draws its own bars over the top and bottom of a story."""
        story = _picture(share_card.render(NO_PHOTO, share_card.STORY)[0])
        width, height = story.size
        for top, bottom in ((0, share_card.STORY_TOP), (height - share_card.STORY_BOTTOM, height)):
            band = story.crop((0, top, width, bottom))
            darkest = min(low for low, _high in band.getextrema())
            self.assertGreaterEqual(darkest, NEAR_WHITE, (top, bottom))

    def test_a_portrait_photo_is_shown_whole_and_a_landscape_one_fills_its_box(self):
        """A standing cat cut to a band shows only its middle; a near fit should fill."""
        box_width, box_height = PHOTO_BOX
        left_middle = (EDGE_INSET, box_height // 2)
        top_middle = (box_width // 2, EDGE_INSET)
        black_portrait = Image.new("RGB", PORTRAIT_SIZE, "#000000")
        portrait = share_card.fitted_photo(black_portrait, PHOTO_BOX)
        self.assertEqual(portrait.size, PHOTO_BOX)
        self.assertTrue(_near(portrait.getpixel(left_middle), share_card.TINT))
        self.assertEqual(portrait.getpixel(top_middle), BLACK)
        black_landscape = Image.new("RGB", LANDSCAPE_SIZE, "#000000")
        landscape = share_card.fitted_photo(black_landscape, PHOTO_BOX)
        self.assertEqual(landscape.getpixel(left_middle), BLACK)

    def test_the_typed_address_is_shrunk_to_fit_never_cut(self):
        """A cut address cannot be typed; it must shrink until it fits the band."""
        typed = "repici-izgubljeni-ljubimci.example.hr/QD7JM8"
        bold, sizes = share_card.WEIGHT_BOLD, share_card.ADDRESS_SIZES
        font = _fit_one_line(typed, bold, sizes, NARROW_BAND)
        self.assertLessEqual(_width(typed, font), NARROW_BAND)
        self.assertLess(font.size, sizes[0])
        short = _fit_one_line("repici.hr/QD7JM8", bold, sizes, NARROW_BAND)
        self.assertEqual(short.size, sizes[0])

    def test_the_etag_differs_per_image_and_changes_with_the_status(self):
        """A cached post image must not be served for a story, nor an old one after "home"."""
        tags = {share_card.etag(NO_PHOTO, kind) for kind in share_card.SIZES}
        self.assertEqual(len(tags), len(share_card.SIZES))
        home = replace(NO_PHOTO, status="resolved", outcome="home")
        self.assertNotEqual(share_card.etag(NO_PHOTO), share_card.etag(home))
        # Reactivated and closed again: a cached "home" picture must not stay.
        self.assertNotEqual(share_card.etag(home), share_card.etag(replace(home, outcome="closed")))
