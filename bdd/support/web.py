"""Plain HTTP requests, for things a browser adds nothing to (JSON, raw
HTML source, downloading a served photo). No cookies are sent: these are
anonymous visitors."""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class Response:
    status: int
    content_type: str
    body: bytes

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.body)


def get(url: str) -> Response:
    req = urllib.request.Request(url, headers={"Accept-Language": "hr"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return Response(r.status, r.headers.get("Content-Type", ""), r.read())
    except urllib.error.HTTPError as exc:
        return Response(exc.code, exc.headers.get("Content-Type", ""), exc.read())
