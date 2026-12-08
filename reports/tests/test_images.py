"""reports/images.py: what of an uploaded photo's metadata reaches the stored files."""

import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from PIL import Image
from PIL.ExifTags import GPS, Base

from reports.images import GPS_IFD, process_upload

SECRET = b"COMSECRET 091 778 1234 Ilica 1"
PHOTO_SIZE = (900, 700)
GREEN = (30, 140, 60)
# 45° 48' 36" N, 15° 58' 30" E: a point in Zagreb, as a camera writes it.
LATITUDE_DEGREES_MINUTES_SECONDS = (45.0, 48.0, 36.0)
LONGITUDE_DEGREES_MINUTES_SECONDS = (15.0, 58.0, 30.0)
PHOTO_GPS = (45.81, 15.975)


def jpeg_bytes(**save_options) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", PHOTO_SIZE, GREEN).save(out, "JPEG", **save_options)
    return out.getvalue()


class StoredPhotoMetadataTests(SimpleTestCase):
    def test_a_jpeg_comment_is_not_in_the_stored_photo_or_thumbnail(self):
        """A COM segment (a phone number, a home address) must not be published."""
        upload = jpeg_bytes(comment=SECRET)
        self.assertIn(SECRET, upload)
        photo = process_upload(SimpleUploadedFile("a.jpg", upload))
        self.assertNotIn(b"COMSECRET", photo.image_bytes)
        self.assertNotIn(b"COMSECRET", photo.thumb_bytes)

    def test_exif_is_not_in_the_stored_photo_or_thumbnail(self):
        """The camera's EXIF (GPS, owner name) must not be published; GPS is kept privately."""
        exif = Image.Exif()
        exif[Base.Artist] = "EXIFSECRET Ivana Horvat"
        exif.get_ifd(GPS_IFD).update(
            {
                GPS.GPSLatitudeRef: "N",
                GPS.GPSLatitude: LATITUDE_DEGREES_MINUTES_SECONDS,
                GPS.GPSLongitudeRef: "E",
                GPS.GPSLongitude: LONGITUDE_DEGREES_MINUTES_SECONDS,
            }
        )
        upload = jpeg_bytes(exif=exif.tobytes())
        photo = process_upload(SimpleUploadedFile("a.jpg", upload))
        self.assertEqual(photo.gps, PHOTO_GPS)
        for stored in (photo.image_bytes, photo.thumb_bytes):
            self.assertNotIn(b"EXIFSECRET", stored)
            self.assertNotIn(b"Exif\x00\x00", stored)
