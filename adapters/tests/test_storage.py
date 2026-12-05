"""adapters/storage.py: where private message photos may be kept."""

import os
from pathlib import Path
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from adapters.storage import build_storages, private_folder

MEDIA = Path("C:/srv/repici/media") if os.name == "nt" else Path("/srv/repici/media")


class PrivateFolderTests(SimpleTestCase):
    def test_a_folder_inside_media_root_is_refused(self):
        """Everything under MEDIA_ROOT may be served to anyone, private photos included."""
        for raw in (str(MEDIA), str(MEDIA / "private"), str(MEDIA / "x" / ".." / "private")):
            with (
                self.subTest(raw=raw),
                self.assertRaisesMessage(ImproperlyConfigured, "MEDIA_ROOT"),
            ):
                private_folder(raw, media_root=MEDIA, default=None)

    def test_a_folder_beside_media_root_is_used(self):
        """The folder next to the media folder is the intended layout."""
        beside = MEDIA.parent / "private-media"
        self.assertEqual(private_folder(str(beside), media_root=MEDIA, default=None), beside)

    def test_production_without_the_folder_stops_the_start(self):
        """Without a default, a forgotten PRIVATE_MEDIA_ROOT must not fall back anywhere."""
        for raw in (None, ""):
            with (
                self.subTest(raw=raw),
                self.assertRaisesMessage(ImproperlyConfigured, "PRIVATE_MEDIA_ROOT"),
            ):
                private_folder(raw, media_root=MEDIA, default=None)


S3 = {
    "STORAGE_BACKEND": "s3",
    "S3_BUCKET": "pet-photos",
    "S3_ENDPOINT_URL": "https://example.test",
}


class S3PrivateBucketTests(SimpleTestCase):
    def _build(self, **extra):
        with mock.patch.dict(os.environ, {**S3, **extra}):
            if "S3_PRIVATE_BUCKET" not in extra:
                os.environ.pop("S3_PRIVATE_BUCKET", None)
            return build_storages(debug=False, media_root=MEDIA, default_private_root=None)

    def test_s3_without_a_private_bucket_stops_the_start(self):
        """Message photos in the public bucket could be fetched by anyone who has the name."""
        with self.assertRaisesMessage(ImproperlyConfigured, "S3_PRIVATE_BUCKET"):
            self._build()

    def test_the_private_bucket_must_not_be_the_public_one(self):
        """Naming the public bucket twice would put private photos back in public."""
        with self.assertRaisesMessage(ImproperlyConfigured, "S3_PRIVATE_BUCKET"):
            self._build(S3_PRIVATE_BUCKET="pet-photos")

    def test_private_photos_are_not_sent_as_public_and_cacheable(self):
        """The public bucket's one-year public caching would let proxies keep a private photo."""
        options = self._build(S3_PRIVATE_BUCKET="pet-messages")["private"]["OPTIONS"]
        self.assertEqual(options["bucket_name"], "pet-messages")
        self.assertEqual(options["object_parameters"], {"CacheControl": "private, no-store"})
        self.assertIsNone(options["custom_domain"])
