"""Plain HTTP requests, for things a browser adds nothing to (JSON, raw
HTML source, downloading a served photo). No cookies are sent: these are
anonymous visitors."""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .connections import SHARED_ADDRESS, header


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
    req = urllib.request.Request(
        url, headers={"Accept-Language": "hr", **header(SHARED_ADDRESS), **(headers or {})}
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return Response(
                r.status, r.headers.get("Content-Type", ""), r.read(), _headers(r.headers)
            )
    except urllib.error.HTTPError as exc:
        return Response(
            exc.code, exc.headers.get("Content-Type", ""), exc.read(), _headers(exc.headers)
        )
