"""The people in the scenarios. Each one has their own browser (a separate
browser context: own cookies, own storage), as if on their own phone."""

import re
import time
from dataclasses import dataclass, field
from http import HTTPStatus

from playwright.sync_api import Browser, BrowserContext, Page

from .connections import SHARED_ADDRESS, header

# A page has settled when nothing moved for this long, checked this often,
# and must settle within the timeout.
QUIET_S = 0.5
SETTLE_TIMEOUT_S = 10
SETTLE_POLL_MS = 100
# A real phone has twice the pixels of its viewport.
PHONE_PIXEL_RATIO = 2

PHONE = {"width": 390, "height": 844}
DESKTOP = {"width": 1280, "height": 900}

# Who is who. Ana posts reports; Marko, Ivo, Petra and Luka write to posters.
CAST = {
    "Ana": {"email": "ana.vlasnica@example.test", "first_name": "Ana"},
    "Marko": {"email": "marko.nalaznik@example.test", "first_name": "Marko"},
    "Ivo": {"email": "ivo.susjed@example.test", "first_name": "Ivo"},
    "Petra": {"email": "petra.setac@example.test", "first_name": "Petra"},
    "Luka": {"email": "luka.biciklist@example.test", "first_name": "Luka"},
    # Reads the site in English (/en/; bdd/support/english.py), in a browser
    # that prefers English.
    "Emma": {"email": "emma.reader@example.test", "first_name": "Emma", "locale": "en-GB"},
    "a stranger": {"email": "", "first_name": ""},
    # The app's OPERATOR_EMAIL (bdd/run.py): the moderator runs the site too.
    "the moderator": {"email": "operater@bdd.example.test", "first_name": ""},
    # Staff who enter a vet's reading of first-aid and guide entries in the
    # administration (bdd/support/first_aid.py), in a browser of their own.
    "the editor": {"email": "", "first_name": ""},
}
PERSON_PATTERN = "|".join(re.escape(name) for name in CAST)

# Runs in every page before its own scripts: tells the scenario about anything
# the browser refused because of the page's Content-Security-Policy. Only
# the page itself reports, not a frame from another site inside it.
REPORT_CSP_VIOLATIONS = """
if (window === window.top) {
  document.addEventListener("securitypolicyviolation", function (event) {
    window.bddCspViolation(
      event.effectiveDirective + " refused " + (event.blockedURI || "inline") +
      " on " + event.documentURI +
      (event.sourceFile ? " (" + event.sourceFile + ":" + event.lineNumber + ")" : "")
    );
  });
}
"""

# A 1x1 transparent PNG, served instead of map tiles from outside the site.
BLANK_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


@dataclass
class Person:
    name: str
    email: str
    first_name: str
    phone: str = ""
    browser_context: BrowserContext | None = None
    page: Page | None = None
    # (url, html) of every page this person was shown, captured after each step.
    seen: list[tuple[str, str]] = field(default_factory=list)
    # (resource type, address) of every request this person's browser tried
    # to make to another site; none of them is let through (Cast._route).
    outside_requests: list[tuple[str, str]] = field(default_factory=list)
    # (address, Referer header or None) of the same requests, as the browser
    # was about to send them.
    outside_referers: list[tuple[str, str | None]] = field(default_factory=list)
    # What this person's browser refused to load or run because of a page's
    # Content-Security-Policy, in any page they opened.
    csp_violations: list[str] = field(default_factory=list)
    # Requests this person's browser has started and not yet finished or
    # failed, by Playwright's request object, and when the last one changed.
    open_requests: dict[int, str] = field(default_factory=dict)
    last_request_change: float = 0.0

    def request_started(self, request) -> None:
        self.open_requests[id(request)] = request.url
        self.last_request_change = time.monotonic()

    def request_ended(self, request) -> None:
        self.open_requests.pop(id(request), None)
        self.last_request_change = time.monotonic()

    def wait_until_settled(
        self, quiet_seconds: float = QUIET_S, timeout_seconds: float = SETTLE_TIMEOUT_S
    ) -> None:
        """Wait until the page and every frame in it have loaded and no
        request has been open for ``quiet_seconds``.

        Not Playwright's "networkidle": Chromium does not always send that
        signal for a frame whose navigation failed (every request to another
        site is refused here, so a video player's frame shows Chrome's error
        page), and the wait then lasts for ever on a quiet page."""
        self.page.wait_for_load_state("load")
        for frame in self.page.frames:
            frame.wait_for_load_state("load")
        deadline = time.monotonic() + timeout_seconds
        while self.open_requests or time.monotonic() - self.last_request_change < quiet_seconds:
            if time.monotonic() > deadline:
                raise AssertionError(
                    f"{self.name}'s page kept loading: {list(self.open_requests.values())}"
                )
            self.page.wait_for_timeout(SETTLE_POLL_MS)


class Cast:
    def __init__(self, browser: Browser, allowed_origins: list[str], timeout_ms: int):
        self.browser = browser
        self.allowed_origins = allowed_origins
        self.timeout_ms = timeout_ms
        self.people: dict[str, Person] = {}

    def _route(self, route, person: Person):
        url = route.request.url
        if any(url.startswith(origin) for origin in self.allowed_origins) or url.startswith(
            ("data:", "blob:")
        ):
            route.continue_()
            return
        person.outside_requests.append((route.request.resource_type, url))
        person.outside_referers.append((url, route.request.header_value("referer")))
        if route.request.resource_type == "image":
            # Map tiles: keep the scenarios independent of outside services.
            route.fulfill(status=HTTPStatus.OK, content_type="image/png", body=BLANK_PNG)
        else:
            route.abort()

    def new_browser(
        self,
        person: Person,
        viewport: dict | None = None,
        javascript: bool = True,
        user_agent: str | None = None,
        phone: bool | None = None,
    ) -> Page:
        """Give the person a fresh browser: no cookies, nothing remembered.

        ``javascript=False`` is a browser with scripts switched off, for the
        pages that have to work without them. ``user_agent`` replaces the
        browser's own, to stand for an app's built-in browser. ``phone``
        says whether it behaves as a phone (touch, a mobile viewport that
        grows to content wider than the screen, two pixels per point) at
        any ``viewport``; by default only the PHONE viewport does, at one
        pixel per point.
        """
        if person.browser_context is not None:
            person.browser_context.close()
        if viewport is None:
            viewport = DESKTOP if person.name in ("the moderator", "the editor") else PHONE
        options = {"user_agent": user_agent} if user_agent else {}
        if phone:
            options["device_scale_factor"] = PHONE_PIXEL_RATIO
        if phone is None:
            phone = viewport is PHONE
        ctx = self.browser.new_context(
            viewport=viewport,
            locale=CAST.get(person.name, {}).get("locale", "hr-HR"),
            timezone_id="Europe/Zagreb",
            is_mobile=phone,
            has_touch=phone,
            accept_downloads=False,
            java_script_enabled=javascript,
            **options,
        )
        ctx.set_default_timeout(self.timeout_ms)
        ctx.set_extra_http_headers(header(SHARED_ADDRESS))
        person.outside_requests.clear()
        person.outside_referers.clear()
        person.open_requests.clear()
        ctx.on("request", lambda r: person.request_started(r))
        ctx.on("requestfinished", lambda r: person.request_ended(r))
        ctx.on("requestfailed", lambda r: person.request_ended(r))
        ctx.route("**/*", lambda route: self._route(route, person))
        ctx.expose_binding(
            "bddCspViolation", lambda _source, text: person.csp_violations.append(text)
        )
        ctx.add_init_script(REPORT_CSP_VIOLATIONS)
        person.browser_context = ctx
        person.page = ctx.new_page()
        return person.page

    def get(self, name: str) -> Person:
        if name not in self.people:
            info = CAST[name]
            person = Person(name=name, email=info["email"], first_name=info["first_name"])
            self.people[name] = person
            self.new_browser(person)
        return self.people[name]

    def close(self) -> None:
        for person in self.people.values():
            if person.browser_context is not None:
                person.browser_context.close()
        self.people.clear()
