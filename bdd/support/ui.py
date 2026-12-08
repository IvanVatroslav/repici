"""What a person does in the browser, written once and shared by the steps.

Elements are found the way a person finds them: by their visible Croatian
label, role or text.
"""

import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from http import HTTPStatus
from zoneinfo import ZoneInfo

from playwright.sync_api import Page, expect

from . import photos as photo_files
from .places import PLACES

# The moments the steps' phrases stand for, as (hour, minute).
EVENING = (19, 30)
TOMORROW_MORNING = (10, 0)
DAYS_AGO_MORNING = (9, 0)
# How much of a page a failed check shows.
SHOWN_TEXT_CHARS = 400
# How long a sent form may take to land on the report or manage page.
SUBMIT_WAIT_MS = 15000
# Random bytes that make a photo's file name unique.
UNIQUE_NAME_BYTES = 4

ZAGREB = ZoneInfo("Europe/Zagreb")

ENTRY_LINK = {
    "lost": "Nestao mi je ljubimac",
    "found": "Pronašao/la sam životinju",
    "spotted": "Vidio/la sam životinju",
}
FORM_TITLE = {
    "lost": "Prijavi nestalog ljubimca",
    "found": "Prijavi pronađenu životinju",
    "spotted": "Prijavi viđenu životinju",
}
SPECIES_LABEL = {"cat": "Mačka", "dog": "Pas", "other": "Druga životinja"}
SEX_LABEL = {"male": "Mužjak", "female": "Ženka"}
SHOW_PHONE = "Prikaži moj broj na oglasu i plakatu"
COLOUR_LABEL = {
    "ginger": "Riđa / narančasta",
    "black": "Crna",
    "white": "Bijela",
    "grey": "Siva",
    "brown": "Smeđa",
    "cream": "Krem",
}
DESCRIPTION_LABEL = {"lost": "Opis", "found": "Opis", "spotted": "Kratka napomena"}
PUBLISH_CONSENT = "Slažem se da se oglas i fotografije objave na ovoj stranici."
CONTACT_CONSENT = "Ljudi mi se mogu javiti preko stranice"
DEAD = "Životinja je, nažalost, uginula"
NEARBY_FINDS = "Javi mi e-mailom kad netko u blizini prijavi pronađenu ili viđenu životinju"
REPORT_URL = re.compile(r"/oglas/([a-z0-9]+)/$")
MANAGE_URL = re.compile(r"/oglas/([a-z0-9]+)/vlasnik/$")
VIDEO_LABEL = "Poveznica na video"
FUNDRAISER_LABEL = "Poveznica na prikupljanje novca"
IBAN_LABEL = "IBAN za donacije"
HOLDER_LABEL = "Ime vlasnika računa"


@dataclass
class Report:
    """What the scenario knows about a report it posted."""

    public_id: str
    base_url: str
    kind: str
    species: str
    poster: str
    name: str = ""
    area: str = ""
    email: str = ""
    exact: tuple[float, float] | None = None
    photos: list[str] = field(default_factory=list)
    # Absolute addresses of the served photos and thumbnails, seen after posting.
    photo_urls: list[str] = field(default_factory=list)

    @property
    def url(self) -> str:
        return f"{self.base_url}/oglas/{self.public_id}/"

    @property
    def manage_url(self) -> str:
        return f"{self.base_url}/oglas/{self.public_id}/vlasnik/"

    @property
    def label(self) -> str:
        return self.name or self.area or self.public_id


def when_text(when: str) -> tuple[str, str]:
    """(date, time) in Zagreb for phrases like "yesterday evening"."""
    now = datetime.now(ZAGREB)
    if when == "yesterday evening":
        moment = (now - timedelta(days=1)).replace(hour=EVENING[0], minute=EVENING[1])
    elif when == "an hour ago":
        moment = now - timedelta(hours=1)
    elif when == "tomorrow":
        moment = (now + timedelta(days=1)).replace(
            hour=TOMORROW_MORNING[0], minute=TOMORROW_MORNING[1]
        )
    elif re.fullmatch(r"\d+ days ago", when):
        moment = (now - timedelta(days=int(when.split()[0]))).replace(
            hour=DAYS_AGO_MORNING[0], minute=DAYS_AGO_MORNING[1]
        )
    else:
        raise ValueError(f"Unknown time {when!r}")
    return moment.strftime("%Y-%m-%d"), moment.strftime("%H:%M")


def open_form(page: Page, base_url: str, kind: str) -> None:
    page.goto(base_url + "/")
    page.get_by_role("link", name=ENTRY_LINK[kind]).click()
    expect(page.get_by_role("heading", level=1)).to_have_text(FORM_TITLE[kind])


def photo_input(page: Page):
    return page.get_by_label(re.compile(r"^Dodaj (od 1 do|do \d|fotografij)"))


def add_photos(page: Page, photo_dir, names: list[str]) -> None:
    paths = [str(photo_files.make(n, photo_dir)) for n in names]
    photo_input(page).set_input_files(paths)


def open_coordinates(page: Page) -> None:
    summary = page.get_by_text("Upiši koordinate ručno")
    if not page.get_by_label("Geografska širina").is_visible():
        summary.click()


def set_coordinates(page: Page, lat: float, lng: float) -> None:
    open_coordinates(page)
    page.get_by_label("Geografska širina").fill(f"{lat:.6f}")
    page.get_by_label("Geografska dužina").fill(f"{lng:.6f}")
    page.get_by_label("Geografska dužina").blur()


def coordinates(page: Page) -> tuple[float | None, float | None]:
    open_coordinates(page)
    lat = page.get_by_label("Geografska širina").input_value()
    lng = page.get_by_label("Geografska dužina").input_value()
    return (float(lat) if lat else None, float(lng) if lng else None)


def set_when(page: Page, when: str) -> None:
    date, time = when_text(when)
    page.get_by_label("Datum").fill(date)
    page.get_by_label("Vrijeme").fill(time)


def reveal(page: Page, locator):
    """Open the folded section that holds the field ("Dodaj više detalja" on a
    form, "Filtri" on the list and the map), as a person would."""
    if not locator.first.is_visible():
        summary = locator.first.locator("xpath=ancestor::details[not(@open)][last()]/summary")
        if summary.count() and summary.is_visible():
            summary.click()
    return locator


def choose(page: Page, label: str) -> None:
    reveal(page, page.get_by_label(label, exact=True)).check()


def choose_filter(page: Page, label: str, option: str) -> None:
    """Pick a filter value: a type chip (a tap shows the result at once) or an
    option of a select."""
    group = reveal(page, page.get_by_role("group", name=label, exact=True, include_hidden=True))
    if group.count():
        chip = group.get_by_label(option, exact=True)
        if chip.is_checked():
            return
        if chip.evaluate("el => el.form.hasAttribute('data-submit-on-type')"):
            with page.expect_navigation(wait_until="domcontentloaded"):
                chip.check()
        else:
            chip.check()
        return
    reveal(page, page.get_by_label(label, exact=True)).select_option(label=option)


def fill(page: Page, label: str, value: str) -> None:
    reveal(page, page.get_by_label(label)).fill(value)


def set_consent(page: Page, label: str, ticked: bool) -> None:
    box = page.get_by_label(label)
    if ticked:
        box.check()
    else:
        box.uncheck()


def click_and_wait(page: Page, locator) -> None:
    """Click something that loads a new page, and wait until it has loaded."""
    with page.expect_navigation(wait_until="domcontentloaded"):
        locator.click()


def goto_checked(page: Page, url: str, heading: str) -> None:
    """Open a link and make sure the expected page opened (not an error page)."""
    page.goto(url)
    title = page.get_by_role("heading", level=1).inner_text()
    if heading not in title:
        raise AssertionError(
            f"Opening {url} should show {heading!r}, but it shows {title!r}: "
            f"{visible_text(page)[:SHOWN_TEXT_CHARS]}"
        )


def publish(page: Page) -> None:
    click_and_wait(page, page.get_by_role("button", name="Objavi oglas"))


def fill_complete_form(
    page: Page,
    photo_dir,
    *,
    kind: str,
    species: str = "cat",
    name: str = "",
    sex: str = "",
    colours: tuple[str, ...] = ("ginger",),
    description: str = "",
    place: str = "Trešnjevka",
    exact: tuple[float, float] | None = None,
    area: str | None = None,
    when: str = "yesterday evening",
    photos: tuple[str, ...] | None = None,
    email: str,
    phone: str = "",
    show_phone: bool = False,
    microchip: str = "",
    secret_mark: str = "",
    contact: bool = True,
    nearby_finds: bool = False,
    dead: bool = False,
    video: str = "",
    fundraiser: str = "",
    iban: str = "",
    holder: str = "",
) -> None:
    """Fill in every field a careful person would, on an open form. Without
    ``photos``, one photo no other report has; ``()`` for none."""
    if photos is None:
        photos = (default_photo(species),)
    if photos:
        add_photos(page, photo_dir, list(photos))
    lat, lng = exact or PLACES[place]
    set_coordinates(page, lat, lng)
    area = place if area is None else area
    if area:
        fill(page, "Kvart ili ulica", area)
    set_when(page, when)
    choose(page, SPECIES_LABEL[species])
    if name and kind == "lost":
        fill(page, "Ime životinje", name)
    for colour in colours:
        choose(page, COLOUR_LABEL[colour])
    if sex:
        choose(page, SEX_LABEL[sex])
    if description:
        fill(page, DESCRIPTION_LABEL[kind], description)
    if microchip:
        fill(page, "Broj čipa", microchip)
    if secret_mark:
        fill(page, "Tajni detalj", secret_mark)
    fill(page, "Tvoja e-mail adresa", email)
    if phone:
        fill(page, "Telefon", phone)
    if show_phone:
        reveal(page, page.get_by_label(SHOW_PHONE)).check()
    if video:
        fill(page, VIDEO_LABEL, video)
    if fundraiser:
        fill(page, FUNDRAISER_LABEL, fundraiser)
    if iban:
        fill(page, IBAN_LABEL, iban)
    if holder:
        fill(page, HOLDER_LABEL, holder)
    set_consent(page, PUBLISH_CONSENT, True)
    set_consent(page, CONTACT_CONSENT, contact)
    if nearby_finds:
        set_consent(page, NEARBY_FINDS, True)
    if dead:
        set_consent(page, DEAD, True)


def published_report_id(page: Page) -> str:
    """After publishing: the public id from the report page the browser landed on."""
    try:
        page.wait_for_url(REPORT_URL, timeout=SUBMIT_WAIT_MS)
    except Exception as exc:
        errors = page.locator(".errors").all_inner_texts()
        raise AssertionError(
            f"Expected the report to be published and its page to open, but the browser is "
            f"on {page.url} showing these errors: {errors}"
        ) from exc
    return REPORT_URL.search(page.url).group(1)


DEFAULT_DESCRIPTION = {
    ("lost", "cat"): "Riđi mačak s bijelim šapama, plašljiv.",
    ("lost", "dog"): "Mali smeđi pas, odaziva se na ime.",
    ("found", "cat"): "Pronađena mačka, mirna, sada je kod mene.",
    ("found", "dog"): "Pronađen pas s plavom ogrlicom, kod mene je.",
    ("spotted", "cat"): "Mačka sjedi ispod klupe.",
    ("spotted", "dog"): "Pas trči uz cestu.",
}
DEFAULT_COLOURS = {"cat": ("ginger",), "dog": ("brown",), "other": ("grey",)}
DEFAULT_PHOTO = {"cat": "ginger-cat.jpg", "dog": "brown-dog.jpg", "other": "grey-animal.jpg"}


def default_photo(species: str) -> str:
    """A photo of the species' colour that no other report has: the site
    holds a report whose photo another public report already has."""
    stem, suffix = DEFAULT_PHOTO[species].rsplit(".", 1)
    return f"{stem}-{secrets.token_hex(UNIQUE_NAME_BYTES)}.{suffix}"


def held_report_id(page: Page) -> str:
    """After publishing a report the site held for a moderator: the public id
    from the manage page the browser landed on instead of the report page."""
    page.wait_for_url(MANAGE_URL, timeout=SUBMIT_WAIT_MS)
    return MANAGE_URL.search(page.url).group(1)


def post_report(
    page: Page,
    photo_dir,
    base_url: str,
    *,
    kind: str,
    species: str,
    poster: str,
    held: bool = False,
    **fields,
) -> Report:
    """Post a complete report through the form and return what we know about
    it. ``held``: the site is expected to hold it for a moderator."""
    fields.setdefault("description", DEFAULT_DESCRIPTION.get((kind, species), ""))
    fields.setdefault("colours", DEFAULT_COLOURS[species])
    fields.setdefault("photos", (default_photo(species),))
    open_form(page, base_url, kind)
    fill_complete_form(page, photo_dir, kind=kind, species=species, **fields)
    publish(page)
    public_id = held_report_id(page) if held else published_report_id(page)
    photo_urls = [
        base_url + src
        for img in page.locator(".gallery img").all()
        for src in (img.get_attribute("src"), thumbnail_url(img))
    ]
    place = fields.get("place", "Trešnjevka")
    area = fields.get("area")
    return Report(
        public_id=public_id,
        base_url=base_url,
        kind=kind,
        species=species,
        poster=poster,
        name=fields.get("name", "") if kind == "lost" else "",
        area=place if area is None else area,
        email=fields["email"],
        exact=fields.get("exact") or PLACES[place],
        photos=list(fields["photos"]),
        photo_urls=photo_urls,
    )


def thumbnail_url(img) -> str:
    """The small version of a photo on the report page: the first of its srcset."""
    return img.get_attribute("srcset").split(",")[0].split()[0]


def card_titles(page: Page) -> list[str]:
    return [t.strip() for t in page.locator(".card .card-title").all_inner_texts()]


def visible_text(page: Page) -> str:
    return page.locator("body").inner_text()


# The site's lavender, as the browser reports it: the one tile on a page and
# the selected chips.
TINT = "rgb(243, 238, 251)"


def lavender_tiles(page: Page) -> list[str]:
    """The texts of the lavender tiles in the page's main part (not its pills)."""
    return page.locator("main").evaluate(
        """(main, tint) => {
            // Pills are rounder than this; tiles are not.
            const PILL_RADIUS_PX = 100;
            return [...main.querySelectorAll('*')]
              .filter(el => getComputedStyle(el).backgroundColor === tint
                && parseFloat(getComputedStyle(el).borderTopLeftRadius) < PILL_RADIUS_PX)
              .map(el => el.innerText);
        }""",
        TINT,
    )


# The HTTP status of the document the page shows (Navigation Timing).
DOCUMENT_STATUS = "performance.getEntriesByType('navigation')[0]?.responseStatus ?? 0"


def wait_for_page_without_error(page: Page) -> None:
    """Wait until the page has finished loading, and make sure it is a page
    the site meant to show: not an empty tab, not a browser error page and
    not a server error. A check that something is absent proves nothing on
    a page that never loaded. A 4xx page passes: "no access", "too many" and
    a refused form are pages the scenarios check for what they leave out."""
    page.wait_for_load_state("load")
    if not page.url.startswith(("http://", "https://")):
        raise AssertionError(f"The browser shows no page from the site, only {page.url}")
    status = page.evaluate(DOCUMENT_STATUS)
    if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        raise AssertionError(
            f"{page.url} is an error page (HTTP {status}): {visible_text(page)[:SHOWN_TEXT_CHARS]}"
        )


MESSAGE_CONSENT = "Slažem se da se moja poruka i e-mail adresa spremaju"


def send_contact_form(
    page: Page, report_url: str, message: str, *, email: str, first_name: str = "", photo=None
) -> None:
    """Write to a report's poster with the form on the report page and send
    it. ``photo`` is the path of a file to attach; without ``first_name`` the
    name field stays empty."""
    page.goto(report_url)
    page.get_by_label("Tvoja poruka").fill(message)
    if photo:
        page.get_by_label("Fotografija (nije obavezno)").set_input_files(str(photo))
    page.get_by_label("Tvoja e-mail adresa").fill(email)
    if first_name:
        page.get_by_label("Tvoje ime").fill(first_name)
    page.get_by_label(MESSAGE_CONSENT).check()
    click_and_wait(page, page.get_by_role("button", name="Pošalji poruku"))


def save_edit(page: Page) -> None:
    """Press the save button on the owner's edit page and wait for the confirmation."""
    click_and_wait(page, page.get_by_role("button", name="Spremi promjene"))
    expect(page.locator(".messages")).to_contain_text("Promjene su spremljene.")
