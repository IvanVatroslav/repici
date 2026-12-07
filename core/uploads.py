"""Limits on uploaded files, applied before any photo is decoded.

``PhotoSizeLimitHandler`` stops keeping a file once it passes
``PHOTO_MAX_BYTES``; ``UploadRateLimitMiddleware`` counts every form with
files that passed the CSRF check and reached a view that takes files
against ``UPLOAD_POST_RATE_LIMIT`` per connection, whether the form is then
accepted or refused. Why: docs/DECISIONS.md, "Uploads".
"""

import io
from http import HTTPStatus

from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.core.files.uploadhandler import FileUploadHandler
from django.shortcuts import render

from core import ratelimit
from core.dates import SECONDS_PER_MINUTE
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


# The views that take files. A form with files sent anywhere else (an address
# that does not exist, a form without files) is not counted: its files are
# never decoded, and counting it let anyone use up a connection's hour.
FILE_VIEWS = frozenset(
    {
        "reports:create",
        "reports:owner:edit",
        "reports:owner_token:edit",
        "messaging:contact",
        "messaging:thread",
        "messaging:thread_token",
    }
)


def counts_as_upload(method: str, view_name: str, has_files: bool) -> bool:
    """Whether a request counts against UPLOAD_POST_RATE_LIMIT."""
    return method == "POST" and has_files and view_name in FILE_VIEWS


class UploadRateLimitMiddleware:
    """Answers 429 to a connection that sent too many forms with files this hour.

    Counted in ``process_view``, after CsrfViewMiddleware's: a post without a
    valid token is refused before it is counted, and an address that does
    not resolve never gets here.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        view_name = request.resolver_match.view_name
        if not counts_as_upload(request.method, view_name, bool(request.FILES)):
            return None
        network = client_network(request)
        window = settings.UPLOAD_POST_RATE_WINDOW
        if ratelimit.is_limited("upload", network, settings.UPLOAD_POST_RATE_LIMIT, window):
            return render(
                request,
                "uploads_limited.html",
                {"window_minutes": window // SECONDS_PER_MINUTE},
                status=HTTPStatus.TOO_MANY_REQUESTS,
            )
        ratelimit.record("upload", network, window)
        return None
