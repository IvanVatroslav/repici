"""Plain HTTP requests, for things a browser adds nothing to (JSON, raw
HTML source, downloading a served photo). No cookies are sent: these are
anonymous visitors."""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .connections import SHARED_ADDRESS, header

REQUEST_TIMEOUT_S = 15


@dataclass(frozen=True)
class Response:
    status: int
    content_type: str
    body: bytes
    # Header names in lower case.
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.body)


def _headers(message) -> dict[str, str]:
    return {name.lower(): value for name, value in message.items()}


def get(url: str, headers: dict[str, str] | None = None) -> Response:
    return _send(urllib.request.Request(url, headers=_request_headers(headers)))


def post_without_token(url: str, headers: dict[str, str] | None = None) -> Response:
    """A form sent without the CSRF cookie and token, as after a stale page."""
    return _send(urllib.request.Request(url, data=b"email=x", headers=_request_headers(headers)))


def _request_headers(headers: dict[str, str] | None) -> dict[str, str]:
    return {"Accept-Language": "hr", **header(SHARED_ADDRESS), **(headers or {})}


def _send(req: urllib.request.Request) -> Response:
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_S) as r:
            return Response(
                r.status, r.headers.get("Content-Type", ""), r.read(), _headers(r.headers)
            )
    except urllib.error.HTTPError as exc:
        return Response(
            exc.code, exc.headers.get("Content-Type", ""), exc.read(), _headers(exc.headers)
        )
