"""The people in the scenarios. Each one has their own browser (a separate
browser context: own cookies, own storage), as if on their own phone."""

import re
from dataclasses import dataclass, field

from playwright.sync_api import Browser, BrowserContext, Page

from .connections import SHARED_ADDRESS, header

PHONE = {"width": 390, "height": 844}
DESKTOP = {"width": 1280, "height": 900}

# Who is who. Ana posts reports; Marko, Ivo, Petra and Luka write to posters.
CAST = {
    "Ana": {"email": "ana.vlasnica@example.test", "first_name": "Ana"},
    "Marko": {"email": "marko.nalaznik@example.test", "first_name": "Marko"},
    "Ivo": {"email": "ivo.susjed@example.test", "first_name": "Ivo"},
    "Petra": {"email": "petra.setac@example.test", "first_name": "Petra"},
    "Luka": {"email": "luka.biciklist@example.test", "first_name": "Luka"},
    "a stranger": {"email": "", "first_name": ""},
    "the moderator": {"email": "", "first_name": ""},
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
    # What this person's browser refused to load or run because of a page's
    # Content-Security-Policy, in any page they opened.
    csp_violations: list[str] = field(default_factory=list)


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
        if route.request.resource_type == "image":
            # Map tiles: keep the scenarios independent of outside services.
            route.fulfill(status=200, content_type="image/png", body=BLANK_PNG)
        else:
            route.abort()

    def new_browser(
        self, person: Person, viewport: dict | None = None, javascript: bool = True
    ) -> Page:
        """Give the person a fresh browser: no cookies, nothing remembered.

        ``javascript=False`` is a browser with scripts switched off, for the
        pages that have to work without them.
        """
        if person.browser_context is not None:
            person.browser_context.close()
        if viewport is None:
            viewport = DESKTOP if person.name == "the moderator" else PHONE
        ctx = self.browser.new_context(
            viewport=viewport,
            locale="hr-HR",
            timezone_id="Europe/Zagreb",
            is_mobile=viewport is PHONE,
            has_touch=viewport is PHONE,
            accept_downloads=False,
            java_script_enabled=javascript,
        )
        ctx.set_default_timeout(self.timeout_ms)
        ctx.set_extra_http_headers(header(SHARED_ADDRESS))
        person.outside_requests.clear()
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
