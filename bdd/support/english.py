"""What an English reader does on the English pages (/en/), and how their emails are read.

Fields are found by their names and buttons by the form they belong to, not
by their English words: the English copy is still being written
(locale/en/LC_MESSAGES/django.po), and a step should not break when a label
is reworded.
"""

import re

from playwright.sync_api import Page

from . import photos as photo_files
from . import ui
from .mailbox import URL_RE, Email
from .places import PLACES

PREFIX = "/en"
TYPE_SLUG = {"lost": "nestao", "found": "pronaden", "spotted": "viden"}
DEFAULT_DESCRIPTION = {"cat": "Ginger cat with white paws, shy.", "dog": "Small brown dog."}
# The site's name (SITE_NAME in bdd/run.py) is the same in both languages.
SITE_NAME = "Repići"
CROATIAN_LETTERS = re.compile("[čćđšžČĆĐŠŽ]")
LIST_UNSUBSCRIBE = re.compile(r"<([^>]+)>")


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
) -> ui.Report:
    """Post a complete report through the English form; the report's own
    text has no Croatian letters."""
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
    fill(page, "description", DEFAULT_DESCRIPTION[species])
    fill(page, "email", email)
    tick(page, "consent_publish")
    tick(page, "consent_contact")
    if nearby_finds:
        tick(page, "nearby_finds")
    submit(page, "form:has([name=consent_publish])")
    return ui.Report(
        public_id=ui.published_report_id(page),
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
