"""Reading the emails the app sent, through the mail catcher's HTTP API."""

import json
import re
import time
import urllib.request
from dataclasses import dataclass, field

URL_RE = re.compile(r"https?://\S+")
# A link to a conversation: (conversation id, token).
THREAD_LINK = re.compile(r"/razgovor/([A-Za-z0-9]+)/([\w-]+)/$")
# How long a step waits for an email, and how often it asks the catcher.
MAIL_WAIT_S = 30
MAIL_POLL_S = 0.2
HELD_POLL_S = 0.1
CATCHER_TIMEOUT_S = 10


@dataclass(frozen=True)
class Email:
    id: int
    received_at: float
    to: list[str]
    subject: str
    body: str
    # Header lines as the catcher saw them, by name (lower case).
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def links(self) -> list[str]:
        return URL_RE.findall(self.body)

    def link_containing(self, fragment: str) -> str:
        for link in self.links:
            if fragment in link:
                return link
        raise AssertionError(
            f"The email {self.subject!r} has no link containing {fragment!r}. Links: {self.links}"
        )

    @property
    def text(self) -> str:
        return f"{self.subject}\n{self.body}"


class Mailbox:
    def __init__(self, api_url: str):
        self.api_url = api_url

    def _request(self, method: str) -> list:
        req = urllib.request.Request(f"{self.api_url}/messages", method=method)
        with urllib.request.urlopen(req, timeout=CATCHER_TIMEOUT_S) as response:
            return json.loads(response.read().decode())

    def clear(self) -> None:
        self._request("DELETE")

    def _post(self, path: str, address: str) -> None:
        req = urllib.request.Request(
            f"{self.api_url}{path}",
            data=json.dumps({"to": address}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=CATCHER_TIMEOUT_S):
            pass

    def refuse_next(self, address: str) -> None:
        """Make the mail server turn away the next email to ``address`` once."""
        self._post("/refuse", address)

    def hold_next(self, address: str) -> None:
        """Make the mail server keep the next email to ``address`` waiting (see release)."""
        self._post("/hold", address)

    def release(self, address: str) -> None:
        self._post("/release", address)

    def wait_until_held(self, address: str, timeout: float = MAIL_WAIT_S) -> None:
        """Wait until an email to ``address`` is waiting at the mail server."""
        deadline = time.monotonic() + timeout
        while True:
            with urllib.request.urlopen(
                f"{self.api_url}/held", timeout=CATCHER_TIMEOUT_S
            ) as response:
                if address.lower() in json.loads(response.read().decode()):
                    return
            if time.monotonic() > deadline:
                raise AssertionError(f"No email to {address} reached the mail server in {timeout}s")
            time.sleep(HELD_POLL_S)

    def all(self) -> list[Email]:
        return [
            Email(
                m["id"],
                m["received_at"],
                [t.lower() for t in m["to"]],
                m["subject"],
                m["body"],
                {k.lower(): v for k, v in m.get("headers", {}).items()},
            )
            for m in self._request("GET")
        ]

    def to(self, address: str) -> list[Email]:
        address = address.lower()
        return [m for m in self.all() if address in m.to]

    def wait_until(self, address: str, predicate, description: str, timeout: float = MAIL_WAIT_S):
        """Wait until one of ``address``'s emails matches; return the latest match."""
        deadline = time.monotonic() + timeout
        while True:
            found = [m for m in self.to(address) if predicate(m)]
            if found:
                return found[-1]
            if time.monotonic() > deadline:
                subjects = [m.subject for m in self.to(address)]
                raise AssertionError(
                    f"Expected an email to {address} {description} within {timeout:.0f} s, "
                    f"but it received {subjects}"
                )
            time.sleep(MAIL_POLL_S)

    def wait_for(
        self, address: str, *, subject: str = "", count: int = 1, timeout: float = MAIL_WAIT_S
    ):
        """Wait until ``address`` has at least ``count`` emails whose subject
        contains ``subject``; return them (oldest first)."""
        deadline = time.monotonic() + timeout
        while True:
            found = [m for m in self.to(address) if subject in m.subject]
            if len(found) >= count:
                return found
            if time.monotonic() > deadline:
                subjects = [m.subject for m in self.to(address)]
                raise AssertionError(
                    f"Expected {count} email(s) to {address} with {subject!r} in the subject "
                    f"within {timeout:.0f} s, but it received {subjects}"
                )
            time.sleep(MAIL_POLL_S)
