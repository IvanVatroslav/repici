"""reports/share_card.py: the three share images' sizes, bands, photo boxes and text fitting."""

import io
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest import mock

from django.core.files.storage import FileSystemStorage
from django.test import SimpleTestCase, override_settings
from PIL import Image, ImageFilter

from reports import share_card
from reports.public import PublicPhoto
from reports.share_card import ELLIPSIS, INNER, _description_lines, _fit_one_line, _font, _width
from reports.tests.test_public import ACTIVE_LOST_CAT

FONT = _font(42, 400)
NO_PHOTO = replace(ACTIVE_LOST_CAT, photos=[])
OUTCOMES = {"active": "", "resolved": "home", "expired": ""}
COVER_NAME = "reports/2026/12/mrvica.jpg"
WITH_STORED_PHOTO = replace(
    ACTIVE_LOST_CAT,
    photos=[PublicPhoto(url="/media/m.jpg", thumb_url="", width=800, height=600, name=COVER_NAME)],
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
        Image.new("RGB", (800, 600), "#000000").save(photo, format="JPEG")
        self._store(photo.getvalue())
        self.assertTrue(share_card.render(WITH_STORED_PHOTO)[1])


def _near(colour: tuple, hex_colour: str, tolerance: int = 12) -> bool:
    wanted = tuple(int(hex_colour[i : i + 2], 16) for i in (1, 3, 5))
    return all(abs(a - b) <= tolerance for a, b in zip(colour, wanted, strict=True))


class DescriptionLinesTests(SimpleTestCase):
    def test_no_description_draws_nothing(self):
        """A blank description leaves no empty lines on the card."""
        self.assertEqual(_description_lines("  \n ", FONT, 4), [])

    def test_a_long_description_stops_at_four_lines_with_an_ellipsis(self):
        """More text than fits ends in "…", and no line is wider than the card."""
        lines = _description_lines("Riđi mačak s bijelim šapama, plašljiv. " * 20, FONT, 4)
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[-1].endswith(ELLIPSIS))
        self.assertTrue(all(_width(line, FONT) <= INNER for line in lines))


@override_settings(SITE_URL="https://repici.example", TIME_ZONE="Europe/Zagreb")
class ImageTests(SimpleTestCase):
    def test_each_image_has_its_size_and_stays_under_300_kb(self):
        """WhatsApp drops preview images over about 300 KB; stories need 9:16, previews 1.91:1."""
        sizes = {
            share_card.POST: (1080, 1350),
            share_card.STORY: (1080, 1920),
            share_card.PREVIEW: (1200, 630),
        }
        for kind, size in sizes.items():
            data, _is_whole = share_card.render(NO_PHOTO, kind)
            self.assertEqual(_picture(data).size, size, kind)
            self.assertLessEqual(len(data), share_card.MAX_BYTES, kind)

    def test_a_detailed_photo_is_saved_at_a_lower_quality_to_stay_under_300_kb(self):
        """A full-frame photo at the first quality is about 315 KB, over WhatsApp's limit."""
        noise = Image.effect_noise(share_card.SIZES[share_card.STORY], 60)
        texture = Image.merge("RGB", [noise.filter(ImageFilter.GaussianBlur(1.5))] * 3)
        self.assertLessEqual(len(share_card.jpeg(texture)), share_card.MAX_BYTES)

    def test_a_resolved_lost_report_gets_a_green_band_and_an_expired_one_a_grey_band(self):
        """A share that still looks like an alarm after the cat is home misleads people."""
        width, height = share_card.SIZES[share_card.POST]
        band = (share_card.MARGIN + 8, height - share_card.MARGIN - 8)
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
        self.assertTrue(_near(preview.getpixel((8, 630 - 8)), share_card.GOOD))

    def test_a_pet_found_no_longer_alive_gets_a_quiet_grey_band_in_its_own_words(self):
        """A green "KOD KUĆE"-style band in capitals would read as a celebration."""
        died = replace(NO_PHOTO, status="resolved", outcome="died", status_label="Nije živa")
        self.assertEqual(share_card.ending_words(died), "Nije živa")
        width, height = share_card.SIZES[share_card.POST]
        band = (share_card.MARGIN + 8, height - share_card.MARGIN - 8)
        picture = _picture(share_card.render(died)[0])
        self.assertTrue(_near(picture.getpixel(band), share_card.MUTED))

    def test_the_story_keeps_instagrams_bars_empty(self):
        """Instagram draws its own bars over the top and bottom of a story."""
        story = _picture(share_card.render(NO_PHOTO, share_card.STORY)[0])
        width, height = story.size
        for top, bottom in ((0, share_card.STORY_TOP), (height - share_card.STORY_BOTTOM, height)):
            band = story.crop((0, top, width, bottom))
            # JPEG may tint white by a few levels, never draw a word there.
            darkest = min(low for low, _high in band.getextrema())
            self.assertGreaterEqual(darkest, 245, (top, bottom))

    def test_a_portrait_photo_is_shown_whole_and_a_landscape_one_fills_its_box(self):
        """A standing cat cut to a band shows only its middle; a near fit should fill."""
        box = (968, 680)
        portrait = share_card.fitted_photo(Image.new("RGB", (600, 800), "#000000"), box)
        self.assertEqual(portrait.size, box)
        self.assertTrue(_near(portrait.getpixel((2, 340)), share_card.TINT))
        self.assertEqual(portrait.getpixel((484, 2)), (0, 0, 0))
        landscape = share_card.fitted_photo(Image.new("RGB", (800, 600), "#000000"), box)
        self.assertEqual(landscape.getpixel((2, 340)), (0, 0, 0))

    def test_the_typed_address_is_shrunk_to_fit_never_cut(self):
        """A cut address cannot be typed; it must shrink until it fits the band."""
        typed = "repici-izgubljeni-ljubimci.example.hr/QD7JM8"
        font = _fit_one_line(typed, 700, share_card.ADDRESS_SIZES, INNER - 80)
        self.assertLessEqual(_width(typed, font), INNER - 80)
        self.assertLess(font.size, 48)
        short = _fit_one_line("repici.hr/QD7JM8", 700, share_card.ADDRESS_SIZES, INNER - 80)
        self.assertEqual(short.size, 48)

    def test_the_etag_differs_per_image_and_changes_with_the_status(self):
        """A cached post image must not be served for a story, nor an old one after "home"."""
        tags = {share_card.etag(NO_PHOTO, kind) for kind in share_card.SIZES}
        self.assertEqual(len(tags), 3)
        home = replace(NO_PHOTO, status="resolved", outcome="home")
        self.assertNotEqual(share_card.etag(NO_PHOTO), share_card.etag(home))
        # Reactivated and closed again: a cached "home" picture must not stay.
        self.assertNotEqual(share_card.etag(home), share_card.etag(replace(home, outcome="closed")))
