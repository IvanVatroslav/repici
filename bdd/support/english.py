"""What an English reader does on the English pages (/en/), and how their emails are read.

Fields are found by their names and buttons by the form they belong to, not
by their English words: the English copy is still being written
(locale/en/LC_MESSAGES/django.po), and a step should not break when a label
is reworded.
"""

import re
from collections import deque
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlsplit

from playwright.sync_api import Page

from . import photos as photo_files
from . import ui, web
from .mailbox import URL_RE, Email
from .places import PLACES

# How much of a text a failed check shows.
SHOWN_TEXT_CHARS = 160

PREFIX = "/en"
TYPE_SLUG = {"lost": "nestao", "found": "pronaden", "spotted": "viden"}
DEFAULT_DESCRIPTION = {"cat": "Ginger cat with white paws, shy.", "dog": "Small brown dog."}
# The site's name (SITE_NAME in bdd/run.py) is the same in both languages.
SITE_NAME = "Repići"
# Names the site is given in its settings, shown as they are in both
# languages: the site's name and the support page's recipient (bdd/run.py).
SETTING_NAMES = (SITE_NAME, "Ivo Izmišljeni")
CROATIAN_LETTERS = re.compile("[čćđšžČĆĐŠŽ]")
LIST_UNSUBSCRIBE = re.compile(r"<([^>]+)>")
# A browser that prefers English, as an English reader's does.
ENGLISH_BROWSER = {"Accept-Language": "en-GB,en;q=0.9"}

# What the English check reads besides the text: the attributes a person sees
# or hears, and the preview tags. Data attributes become visible text when a
# script shows them ("Sending...", "Text copied"), all but the share sheet's
# payload, which is the Croatian set's own text on an English page (D6).
READ_ATTRIBUTES = ("title", "alt", "aria-label", "placeholder")
SHARE_PAYLOAD = ("data-title", "data-text-without-link")
PREVIEW_TAG = re.compile(r"^(description|og:.+|twitter:.+)$")
VOID_ELEMENTS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "source", "track", "wbr",
}  # fmt: skip
# Not pages: pictures and machine files the crawl does not read.
NOT_PAGES = re.compile(r"\.(jpe?g|png|svg|webp|xml|txt|geojson|ico|css|js|woff2?)$")
CRAWL_LIMIT = 120


def field(page: Page, name: str):
    return page.locator(f':is(input, textarea, select)[name="{name}"]')


def fill(page: Page, name: str, value: str) -> None:
    ui.reveal(page, field(page, name)).fill(value)


def tick(page: Page, name: str, value: str | None = None) -> None:
    selector = f'input[name="{name}"]' + (f'[value="{value}"]' if value else "")
    ui.reveal(page, page.locator(selector)).check()


def submit(page: Page, form: str) -> None:
    """Press the submit button of the form ``form`` (a CSS selector) and wait for the next page."""
    ui.click_and_wait(page, page.locator(f"{form} button[type=submit]").first)


def is_english(page: Page) -> bool:
    return page.locator("html").get_attribute("lang") == "en"


def post_report(
    page: Page,
    photo_dir,
    base_url: str,
    *,
    kind: str,
    species: str,
    poster: str,
    email: str,
    name: str = "",
    place: str = "Maksimir",
    nearby_finds: bool = False,
    description: str = "",
    held: bool = False,
) -> ui.Report:
    """Post a complete report through the English form; the report's own
    text has no Croatian letters, and Maksimir's district has none either.
    ``held``: the site is expected to hold it for a moderator."""
    page.goto(f"{base_url}{PREFIX}/prijava/{TYPE_SLUG[kind]}/")
    photo = photo_files.make(ui.default_photo(species), photo_dir)
    field(page, "photos").set_input_files(str(photo))
    lat, lng = PLACES[place]
    fill(page, "lat", f"{lat:.6f}")
    fill(page, "lng", f"{lng:.6f}")
    field(page, "lng").blur()
    fill(page, "area_name", place)
    date, time = ui.when_text("yesterday evening")
    fill(page, "event_date", date)
    fill(page, "event_time", time)
    tick(page, "species", species)
    tick(page, "colours", ui.DEFAULT_COLOURS[species][0])
    if name and kind == "lost":
        fill(page, "name", name)
    fill(page, "description", description or DEFAULT_DESCRIPTION[species])
    fill(page, "email", email)
    tick(page, "consent_publish")
    tick(page, "consent_contact")
    if nearby_finds:
        tick(page, "nearby_finds")
    submit(page, "form:has([name=consent_publish])")
    return ui.Report(
        public_id=ui.held_report_id(page) if held else ui.published_report_id(page),
        base_url=base_url,
        kind=kind,
        species=species,
        poster=poster,
        name=name if kind == "lost" else "",
        area=place,
        email=email,
        exact=PLACES[place],
        photos=[photo.name],
    )


def site_links(email: Email, base_urls: tuple[str, ...]) -> list[str]:
    """The email's links to the site, its List-Unsubscribe header's included.

    ``base_urls``: the site's addresses (the worker writes the main app's
    address into every email, also for reports of the short-expiry app)."""
    header = email.headers.get("list-unsubscribe", "")
    links = email.links + LIST_UNSUBSCRIBE.findall(header) + URL_RE.findall(email.subject)
    return [link for link in links if link.startswith(base_urls)]


def english_links_missing(links: list[str], base_urls: tuple[str, ...]) -> list[str]:
    """The links that do not open an English page."""
    english = tuple(f"{base}{PREFIX}/" for base in base_urls)
    return [link for link in links if not link.startswith(english)]


def croatian_letters(email: Email) -> list[str]:
    """The Croatian letters in the email, leaving out the site's own name."""
    return CROATIAN_LETTERS.findall(email.text.replace(SITE_NAME, ""))


def _without_setting_names(text: str) -> str:
    for name in SETTING_NAMES:
        text = text.replace(name, "")
    return text


class _PageReader(HTMLParser):
    """Collects what an English page says outside elements marked lang="hr":
    its text and the attributes in READ_ATTRIBUTES, data attributes and
    preview tags. Notes the language of <html>."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.html_lang = None
        self.croatian_depth = 0  # open elements inside the outermost lang="hr"
        self.style_depth = 0
        self.said: list[tuple[str, str]] = []  # (where, what)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "html":
            self.html_lang = attributes.get("lang")
            return
        if tag not in VOID_ELEMENTS and (self.croatian_depth or attributes.get("lang") == "hr"):
            self.croatian_depth += 1
            return
        if self.croatian_depth or attributes.get("lang") == "hr":
            return
        if tag == "style":
            self.style_depth += 1
        self._read_attributes(tag, attributes)

    def handle_startendtag(self, tag, attrs):
        attributes = dict(attrs)
        if not self.croatian_depth and attributes.get("lang") != "hr":
            self._read_attributes(tag, attributes)

    def handle_endtag(self, tag):
        if self.croatian_depth:
            self.croatian_depth -= 1
        elif tag == "style" and self.style_depth:
            self.style_depth -= 1

    def handle_data(self, data):
        if not self.croatian_depth and not self.style_depth and data.strip():
            self.said.append(("text", data.strip()))

    def _read_attributes(self, tag, attributes):
        for name, value in attributes.items():
            if not value:
                continue
            read = name in READ_ATTRIBUTES or (
                name.startswith("data-") and name not in SHARE_PAYLOAD
            )
            preview = (
                tag == "meta"
                and name == "content"
                and PREVIEW_TAG.match(attributes.get("name") or attributes.get("property") or "")
            )
            if read or preview:
                self.said.append((f"<{tag} {name}>", value))


def page_language(html: str) -> str | None:
    reader = _PageReader()
    reader.feed(html)
    return reader.html_lang


def croatian_on_page(html: str) -> list[str]:
    """What an English page says with Croatian letters, outside elements
    marked lang="hr" and the names the site's settings give it. The test data
    of english.feature has no Croatian letters, so what people wrote passes."""
    reader = _PageReader()
    reader.feed(html)
    return [
        f"{where}: {what[:SHOWN_TEXT_CHARS]!r}"
        for where, what in reader.said
        if CROATIAN_LETTERS.search(_without_setting_names(what))
    ]


def is_english_address(url: str, base_urls: tuple[str, ...]) -> bool:
    return url.startswith(tuple(f"{base}{PREFIX}/" for base in base_urls))


def crawl(base_url: str, start_paths: list[str]) -> dict[str, web.Response]:
    """Every English page reachable by links from ``start_paths``, as an
    anonymous visitor whose browser prefers English sees it, by address.
    Pages are told apart by their path: a list with other filters is the
    same page."""
    english_root = f"{base_url}{PREFIX}/"
    queue = deque(urljoin(base_url, path) for path in start_paths)
    seen_paths: set[str] = set()
    pages: dict[str, web.Response] = {}
    while queue and len(pages) < CRAWL_LIMIT:
        url = queue.popleft()
        path = urlsplit(url).path
        if path in seen_paths or NOT_PAGES.search(path):
            continue
        seen_paths.add(path)
        response = web.get(url, headers=ENGLISH_BROWSER)
        if not response.content_type.startswith("text/html"):
            continue
        pages[url] = response
        for link in re.findall(r'href="([^"]+)"', response.text):
            target = urldefrag(urljoin(url, link.replace("&amp;", "&")))[0]
            if target.startswith(english_root):
                queue.append(target)
    assert len(pages) < CRAWL_LIMIT, f"The crawl stopped at {CRAWL_LIMIT} pages"
    return pages
