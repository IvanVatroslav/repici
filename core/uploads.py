"""Limits on uploaded files, applied before any photo is decoded.

``PhotoSizeLimitHandler`` stops keeping a file once it passes
``PHOTO_MAX_BYTES``; ``UploadRateLimitMiddleware`` counts every form that
carries files against ``UPLOAD_POST_RATE_LIMIT`` per connection, whether the
form is then accepted or refused. Why: docs/DECISIONS.md, "Uploads".
"""

import io

from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.core.files.uploadhandler import FileUploadHandler
from django.shortcuts import render

from core import ratelimit
from core.net import client_network


class PhotoSizeLimitHandler(FileUploadHandler):
    """First in FILE_UPLOAD_HANDLERS: passes a file on until it passes PHOTO_MAX_BYTES.

    After that the rest of the file is read and dropped, never written to
    disk, and the form gets an empty stand-in that reports the size it
    reached, so reports/images.py still answers with its own "too large"
    sentence. StopUpload is not used: it ends the whole parse, so every
    field after the photo would be lost and the form could not say why.
    """

    def new_file(self, *args, **kwargs):
        super().new_file(*args, **kwargs)
        self.received = 0

    def receive_data_chunk(self, raw_data, start):
        self.received += len(raw_data)
        if self.received > settings.PHOTO_MAX_BYTES:
            return None
        return raw_data

    def file_complete(self, file_size):
        if self.received <= settings.PHOTO_MAX_BYTES:
            return None  # the next handler holds the whole file
        return UploadedFile(
            file=io.BytesIO(),
            name=self.file_name,
            content_type=self.content_type,
            size=self.received,
            charset=self.charset,
        )


class UploadRateLimitMiddleware:
    """Answers 429 to a connection that sent too many forms with files this hour."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST" and request.FILES:
            network = client_network(request)
            window = settings.UPLOAD_POST_RATE_WINDOW
            if ratelimit.is_limited("upload", network, settings.UPLOAD_POST_RATE_LIMIT, window):
                return render(
                    request,
                    "uploads_limited.html",
                    {"window_minutes": window // 60},
                    status=429,
                )
            ratelimit.record("upload", network, window)
        return self.get_response(request)
