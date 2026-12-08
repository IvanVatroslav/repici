"""core/uploads.py: the size cap of uploaded files and which posts count as uploads."""

from django.test import SimpleTestCase, override_settings
from django.urls import URLResolver, get_resolver

from core.uploads import FILE_VIEWS, PhotoSizeLimitHandler, counts_as_upload

LIMIT_BYTES = 10
AT_LIMIT_CHUNKS = [b"12345", b"67890"]
OVERSIZED_CHUNKS = [b"12345", b"678901", b"x" * 100]
UNDER_LIMIT_FILE = b"123456789"
# Django's own count of the file's size, which the handler does not trust.
DECLARED_SIZE_BYTES = 5


def feed(handler: PhotoSizeLimitHandler, chunks: list[bytes]) -> list[bytes | None]:
    handler.new_file("photos", "a.jpg", "image/jpeg", None)
    passed, start = [], 0
    for chunk in chunks:
        passed.append(handler.receive_data_chunk(chunk, start))
        start += len(chunk)
    return passed


@override_settings(PHOTO_MAX_BYTES=LIMIT_BYTES)
class PhotoSizeLimitHandlerTests(SimpleTestCase):
    def test_a_file_at_the_limit_is_passed_on_whole(self):
        """A photo of exactly the allowed size must reach the form as it is."""
        handler = PhotoSizeLimitHandler()
        self.assertEqual(feed(handler, AT_LIMIT_CHUNKS), AT_LIMIT_CHUNKS)
        self.assertIsNone(handler.file_complete(LIMIT_BYTES))

    def test_bytes_past_the_limit_are_not_passed_on(self):
        """A 300 MB "photo" was written whole to disk before the form refused it."""
        handler = PhotoSizeLimitHandler()
        self.assertEqual(feed(handler, OVERSIZED_CHUNKS), [b"12345", None, None])

    def test_an_oversized_file_reaches_the_form_with_its_size(self):
        """The form must still say "too large", which it decides from the size."""
        handler = PhotoSizeLimitHandler()
        feed(handler, OVERSIZED_CHUNKS)
        stand_in = handler.file_complete(DECLARED_SIZE_BYTES)
        self.assertEqual(stand_in.size, sum(map(len, OVERSIZED_CHUNKS)))
        self.assertEqual(stand_in.name, "a.jpg")
        self.assertEqual(stand_in.read(), b"")

    def test_each_file_is_counted_on_its_own(self):
        """A second photo in the same form must not inherit the first one's bytes."""
        handler = PhotoSizeLimitHandler()
        feed(handler, [UNDER_LIMIT_FILE])
        self.assertIsNone(handler.file_complete(len(UNDER_LIMIT_FILE)))
        self.assertEqual(feed(handler, [UNDER_LIMIT_FILE]), [UNDER_LIMIT_FILE])


def url_names(patterns, namespace: str = "") -> set[str]:
    names = set()
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            inner = f"{namespace}{pattern.namespace}:" if pattern.namespace else namespace
            names |= url_names(pattern.url_patterns, inner)
        elif pattern.name:
            names.add(namespace + pattern.name)
    return names


class CountsAsUploadTests(SimpleTestCase):
    def test_only_a_post_with_files_to_a_view_that_takes_files_counts(self):
        """One-byte posts to any other address used up a connection's hour for everyone."""
        self.assertTrue(counts_as_upload("POST", "reports:create", True))
        self.assertFalse(counts_as_upload("POST", "reports:link_request", True))
        self.assertFalse(counts_as_upload("POST", "admin:index", True))
        self.assertFalse(counts_as_upload("POST", "reports:create", False))
        self.assertFalse(counts_as_upload("GET", "reports:create", True))

    def test_every_view_named_as_taking_files_exists(self):
        """A renamed view would silently drop out of the upload limit."""
        self.assertLessEqual(FILE_VIEWS, url_names(get_resolver().url_patterns))
