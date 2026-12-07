"""Steps for the poster, the share block, the image pages, the short address
and the link preview.

The phone's share sheet and the clipboard cannot be driven by a test
browser, so the person's browser is given ones that behave in a stated way
(Playwright init scripts) and the steps check what the page asked of them.
"""

import io
import re
import time
import urllib.error
import urllib.request
from http import HTTPStatus
from urllib.parse import parse_qs, unquote, urlparse

import segno
from behave import given, then, when
from PIL import Image
from playwright.sync_api import expect
from support import connections, photos, web
from support.scenario import page, person, report, share_image_url, visitor

META = re.compile(r'<meta\s+property="og:([\w:]+)"\s+content="([^"]*)"')
SIZES = {"post": (1080, 1350), "story": (1080, 1920), "preview": (1200, 630)}
MAX_PICTURE_BYTES = 300 * 1024
# The colours of share_card.py's bands, as the suite reads them off a JPEG.
GREEN_BAND = (0x1F, 0x6B, 0x45)
ACCENT = (0x5B, 0x2A, 0xA5)
# Instagram's bars on a story ("its top 250 and bottom 340 pixels are empty").
STORY_TOP = 250
STORY_BOTTOM = 340
# The height above the story's bottom bar searched for the sticker's place.
STICKER_SEARCH_HEIGHT = 420
# The darkest channel of an empty part of a story: nothing drawn there.
EMPTY_BRIGHTNESS = 240
# How far a channel of a JPEG's colour may be from the colour it was drawn in.
COLOUR_TOLERANCE = 30
# Points inside the green band at the bottom of the post and the preview.
POST_BAND_SPOT = (64, 1350 - 64)
PREVIEW_BAND_SPOT = (10, 630 - 10)
# The short address is the first six characters of the public id (reports' short links).
SHORT_ADDRESS_LENGTH = 6
# "the Viber text is at most 200 characters"
VIBER_TEXT_LIMIT = 200
# "the preview's title is at most 60 characters and its description at most 110"
PREVIEW_TITLE_LIMIT = 60
PREVIEW_DESCRIPTION_LIMIT = 110
# How much of the page a failed "reads" step shows.
SHOWN_TEXT_CHARS = 1500
LINK_CHECK_TIMEOUT_S = 15
NOT_FOUND_HEADING = "Ovdje nema oglasa"

# A share sheet that records what the page handed it. MODE: "files" (takes
# pictures), "text" (takes no pictures), "cancel" (the person closes it),
# "refuse-files" (fails on pictures, takes text), "none" (no share sheet).
SHARE_SHEET = """
(() => {
  const mode = "MODE";
  if (mode === "none") {
    const gone = { get: () => undefined, configurable: true };
    Object.defineProperty(Navigator.prototype, "share", gone);
    Object.defineProperty(Navigator.prototype, "canShare", gone);
    return;
  }
  window.bddShares = [];
  const describe = (data) => ({
    title: data.title || null, text: data.text || null, url: data.url || null,
    files: (data.files || []).map((f) => ({ name: f.name, type: f.type, size: f.size })),
  });
  Object.defineProperty(Navigator.prototype, "share", { configurable: true, value: function (data) {
    window.bddShares.push(describe(data));
    const files = !!(data.files && data.files.length);
    if (mode === "cancel") return Promise.reject(new DOMException("Share canceled", "AbortError"));
    if (mode === "refuse-files" && files) {
      return Promise.reject(new DOMException("Permission denied", "NotAllowedError"));
    }
    return Promise.resolve();
  } });
  const canShare = (data) => !(data && data.files && data.files.length && mode === "text");
  Object.defineProperty(Navigator.prototype, "canShare", { configurable: true, value: canShare });
})();
"""
SHARE_SHEETS = {
    "a share sheet that takes pictures": "files",
    "a share sheet that takes no pictures": "text",
    "a share sheet that he cancels": "cancel",
    "a share sheet that refuses pictures": "refuse-files",
    "no share sheet": "none",
}


def _short_url(context, label: str | None = None) -> str:
    """The short address as the site writes it: the first six characters in capitals."""
    return f"{context.base_url}/{report(context, label).public_id[:SHORT_ADDRESS_LENGTH].upper()}"


def _typed_address(context) -> str:
    return _short_url(context).split("://", 1)[1]


def _assert_picture(data: bytes, kind: str, where: str) -> dict:
    info = photos.describe(data)
    assert info["format"] == "JPEG" and info["size"] == SIZES[kind], (
        f"{where} is not a {SIZES[kind]} JPEG: {info['format']} {info['size']}"
    )
    return info


def _rgb(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def _share_block(context, who):
    return page(context, who).locator("section.spread")


# The visible links and buttons in the page's main content whose background is
# the action violet: what a person sees as filled.
FILLED_BUTTONS = """() => {
  const probe = document.createElement("span");
  probe.style.color = getComputedStyle(document.documentElement).getPropertyValue("--accent");
  document.body.appendChild(probe);
  const violet = getComputedStyle(probe).color;
  probe.remove();
  return [...document.querySelectorAll("main a, main button")]
    .filter(e => e.getClientRects().length && getComputedStyle(e).backgroundColor === violet)
    .map(e => e.textContent.trim());
}"""


def _filled_buttons(context, who) -> list[str]:
    p = page(context, who)
    # share.js (deferred) shows the share sheet's button before "load".
    p.wait_for_load_state("load")
    return p.evaluate(FILLED_BUTTONS)


@then('the one filled button on {who:Person}\'s page is "{label:Q}"')
def step_one_filled_button(context, who, label):
    filled = _filled_buttons(context, who)
    assert filled == [label], f"The filled buttons are {filled}, not only {label!r}"


@then('on {who:Person}\'s page "{filled:Q}" is filled and "{outlined:Q}" is not')
def step_filled_not(context, who, filled, outlined):
    expect(page(context, who).get_by_role("button", name=outlined, exact=True)).to_be_visible()
    shown = _filled_buttons(context, who)
    assert filled in shown and outlined not in shown, f"The filled buttons are {shown}"


@when('{who:Person} presses the "Podijeli" link in the first screen')
def step_share_pill(context, who):
    p = page(context, who)
    p.evaluate("window.scrollTo(0, 0)")
    pill = p.get_by_role("link", name="Podijeli", exact=True)
    expect(pill).to_be_in_viewport()
    pill.click()


@then("the share block is in {who:Person}'s view")
def step_share_block_in_view(context, who):
    expect(_share_block(context, who)).to_be_in_viewport()


@then("nothing on {who:Person}'s page is a filled button")
def step_no_filled_button(context, who):
    filled = _filled_buttons(context, who)
    assert filled == [], f"Filled buttons: {filled}"


# --- The poster -----------------------------------------------------------------------


@then("the poster shows the report's photo")
def step_poster_photo(context):
    p = page(context, "he")
    photo = p.locator(".poster-photo")
    expect(photo).to_be_visible()
    loaded = photo.evaluate("img => img.complete && img.naturalWidth > 0")
    assert loaded, "The poster's photo did not load"


@then("the poster prints the short address of the report")
def step_poster_address(context):
    expect(page(context, "he").locator(".poster-url")).to_have_text(_typed_address(context))


@then("the poster is the main content of its page")
def step_poster_main(context):
    p = page(context, "he")
    main = p.get_by_role("main")
    expect(main).to_have_count(1)
    # The heading says what happened ("Nestala mačka"); the name is under it.
    expect(main.get_by_role("heading", level=1)).to_have_count(1)
    expect(main).to_contain_text(report(context).name)


@then("the poster prints on one A4 page")
def step_poster_one_page(context):
    # Chrome's own print to PDF, with the page's print stylesheet. Playwright
    # prints to PDF only in headless Chrome, so a headed run skips this check.
    if context.cfg.headed:
        print("Skipped: printing to PDF needs headless Chrome (BDD_HEADED is set)")
        return
    p = page(context, "he")
    p.emulate_media(media="print")
    try:
        pdf = p.pdf(format="A4", print_background=True)
    finally:
        p.emulate_media(media="screen")
    pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf))
    assert pages == 1, f"The poster prints on {pages} A4 pages"


# How each place draws its code, as the app does (reports/codes.py).
QR_DRAWINGS = {
    ".poster-qr": {"border": 4, "omitsize": True},
    ".spread-qr-code": {"border": 4, "scale": 8, "light": "#fff"},
}


def _check_qr(context, who, where):
    """The page's code must be the QR code of the report's full address in
    capitals (fewer, bigger modules), and that address must open the report.
    The suite encodes the address itself and compares the drawn modules."""
    p = page(context, who)
    drawn = p.locator(f"{where} svg path").evaluate_all("ps => ps.map(p => p.getAttribute('d'))")
    the_report = report(context)
    address = f"{context.base_url}/{the_report.public_id}".upper()
    expected = segno.make(address, error="q").svg_inline(**QR_DRAWINGS[where])
    assert drawn == re.findall(r'\sd="([^"]+)"', expected), (
        f"The QR code at {where} is not the code of {address}"
    )
    opened = web.get(address)  # follows the redirect, as a phone's camera app does
    assert opened.status == HTTPStatus.OK, f"{address} answered {opened.status}"
    assert f'rel="canonical" href="{the_report.url}"' in opened.body.decode(), (
        f"{address} did not open {the_report.url}"
    )


@then("the QR code on the poster holds the address of the report page")
def step_poster_qr(context):
    _check_qr(context, "he", ".poster-qr")


@then("{who:Person} sees the report's short address")
def step_sees_short_address(context, who):
    short = report(context).public_id[:SHORT_ADDRESS_LENGTH].upper()
    typed = f"{urlparse(context.base_url).netloc}/{short}"
    expect(page(context, who).locator(".spread-qr")).to_contain_text(f"Ili neka upiše: {typed}")


@then("{who:Person} is shown a QR code that holds the address of the report page")
def step_screen_qr(context, who):
    p = page(context, who)
    p.get_by_text("Pokaži QR kod").click()
    expect(p.locator(".spread-qr-code svg")).to_be_visible()
    _check_qr(context, who, ".spread-qr-code")


@when("{who:Person} opens the poster page")
def step_open_poster(context, who):
    page(context, who).goto(f"{report(context).url}plakat/")


@then("the poster address leads {who:Person} back to the report page")
def step_poster_redirects(context, who):
    p = page(context, who)
    p.goto(f"{report(context).url}plakat/")
    assert p.url == report(context).url, f"Expected the report page, got {p.url}"
    assert p.locator(".poster").count() == 0, "A poster is shown"


# --- Layers 1 and 2: the share sheet ---------------------------------------------------


@given("{who:Person}'s phone has {sheet}")
def step_share_sheet(context, who, sheet):
    mode = SHARE_SHEETS[sheet]
    person(context, who).browser_context.add_init_script(SHARE_SHEET.replace("MODE", mode))


@when('{who:Person} presses "Podijeli" once the picture is ready')
def step_press_share(context, who):
    """The picture is fetched when the block comes into view; a real person
    reads the block before pressing, so the step waits for it too."""
    block = _share_block(context, who)
    block.scroll_into_view_if_needed()
    expect(block).to_have_attribute("data-picture", re.compile("ready|missing"))
    block.get_by_role("button", name="Podijeli", exact=True).click()


@when('{who:Person} presses "Podijeli novost" once the picture is ready')
def step_press_share_news(context, who):
    block = page(context, who).locator("#share-update")
    block.scroll_into_view_if_needed()
    expect(block).to_have_attribute("data-picture", re.compile("ready|missing"))
    block.get_by_role("button", name="Podijeli novost", exact=True).click()


@then(
    "{who:Person}'s share sheet got the share image with its green band "
    'and a text beginning "{text:Q}"'
)
def step_shared_news(context, who, text):
    shares = _shares(context, who)
    assert len(shares) == 1, shares
    shared = shares[0]
    image = web.get(share_image_url(context))
    assert [f["size"] for f in shared["files"]] == [len(image.body)], shared["files"]
    colour = _rgb(image.body).getpixel(POST_BAND_SPOT)
    assert photos.close_to(colour, GREEN_BAND, COLOUR_TOLERANCE), (
        f"The shared image has {colour}, not green"
    )
    assert shared["text"].startswith(text), shared["text"]
    assert shared["text"].endswith(" " + _short_url(context)), shared["text"]


@then('the WhatsApp link on {who:Person}\'s page sends a text beginning "{text:Q}"')
def step_whatsapp_news(context, who, text):
    href = page(context, who).locator("#share-update .spread-whatsapp").get_attribute("href")
    sent = parse_qs(urlparse(href).query)["text"][0]
    assert sent.startswith(text), sent


def _shares(context, who="he") -> list[dict]:
    return page(context, who).evaluate("window.bddShares")


@then("the share sheet got the share image and a text that ends with the report's short address")
def step_shared_picture(context):
    expect(page(context, "he").locator("[data-share-after]")).to_be_visible()
    shares = _shares(context)
    assert len(shares) == 1, shares
    shared = shares[0]
    image = web.get(share_image_url(context))
    assert [(f["type"], f["size"]) for f in shared["files"]] == [("image/jpeg", len(image.body))], (
        f"The share sheet got {shared['files']}, not the {len(image.body)}-byte share image"
    )
    assert shared["files"][0]["name"] == "nestala-macka-mrkva-tresnjevka.jpg", shared["files"]
    assert shared["text"].endswith(" " + _short_url(context)), shared["text"]
    assert shared["url"] is None, "The link was also passed on its own"


@then("the share sheet got the text and the report's short address, and no picture")
def step_shared_text(context):
    shared = _shares(context)[-1]
    assert shared["files"] == [], f"A picture was shared: {shared['files']}"
    assert shared["url"] == _short_url(context), shared
    assert shared["text"].startswith("NESTALA MAČKA") and "http" not in shared["text"], shared


@then("the share sheet was opened once")
def step_shared_once(context):
    assert len(_shares(context)) == 1, _shares(context)


@then("the page shows no message about sharing")
def step_no_share_message(context):
    block = _share_block(context, "he")
    for marker in ("[data-share-after]", "[data-share-failed]", "[data-share-viber-help]"):
        expect(block.locator(marker)).to_be_hidden()


@then('the page offers no "Podijeli" button')
def step_no_share_button(context):
    p = page(context, "he")
    expect(p.get_by_role("button", name="Podijeli", exact=True)).to_have_count(0)


@then("the report page, the list and the home page allow the share sheet for the site itself")
def step_web_share_header(context):
    for url in (report(context).url, f"{context.base_url}/oglasi/", f"{context.base_url}/"):
        policy = web.get(url).headers.get("permissions-policy", "")
        assert "web-share=(self)" in policy, f"{url} sends Permissions-Policy {policy!r}"


# --- Layer 3: app links ------------------------------------------------------------------


def _link_query(context, who, name) -> dict[str, list[str]]:
    href = page(context, who).get_by_role("link", name=name).get_attribute("href")
    return parse_qs(urlparse(href).query)


def _message_text(context, who="he") -> str:
    return page(context, who).locator("#share-message").input_value()


@then("the WhatsApp link carries the text for a message, ending with the report's short address")
def step_whatsapp(context):
    text = _link_query(context, "he", "Podijeli na WhatsAppu")["text"][0]
    assert text == _message_text(context), text
    assert text.endswith(" " + _short_url(context)), text


@then('the text for a message begins "{text:Q}"')
def step_message_begins(context, text):
    shown = _message_text(context)
    assert shown.startswith(text), f"The text for a message is {shown!r}"


@then("the Telegram link carries the report's short address")
def step_telegram(context):
    query = _link_query(context, "he", "Telegram")
    assert query["url"] == [_short_url(context)], query


@then('the email link\'s subject is "{subject:Q}"')
def step_email(context, subject):
    href = page(context, "he").get_by_role("link", name="E-mail", exact=True).get_attribute("href")
    query = parse_qs(urlparse(href).query)
    assert query["subject"] == [subject], query
    assert query["body"][0].endswith("Hvala svima koji podijele!"), query["body"]


@then("the Facebook link carries the address of the report page")
def step_facebook(context):
    shared = _link_query(context, "he", "Podijeli na Facebooku")["u"][0]
    assert shared == report(context).url, shared


@then("the Viber text is at most 200 characters and ends with the report's whole short address")
def step_viber(context):
    href = page(context, "he").get_by_role("link", name="Podijeli na Viberu").get_attribute("href")
    assert href.startswith("viber://forward?text="), href
    text = unquote(href.removeprefix("viber://forward?text="))
    assert len(text) <= VIBER_TEXT_LIMIT, f"The Viber text has {len(text)} characters: {text!r}"
    assert text.endswith(" " + _short_url(context)), text


@when("{who:Person} follows the Viber link and the page stays in front")
def step_follow_viber(context, who):
    """No Viber here: the browser cannot open viber:// and the page stays."""
    p = page(context, who)
    p.get_by_role("link", name="Podijeli na Viberu").click()


@then("the text for a Facebook group reads, line by line:")
def step_group_lines(context):
    shown = page(context, "she").locator("#share-group").input_value().split("\n")
    expected = [row["line"] for row in context.table]
    assert len(shown) == len(expected), shown
    for got, wanted in zip(shown, expected, strict=True):
        if wanted == "<short address>":
            assert got == _short_url(context), got
        elif wanted.endswith("<date and time>"):
            prefix = wanted.removesuffix("<date and time>")
            assert got.startswith(prefix) and re.search(r"\d+\. \d+\. oko \d+:\d\d\.$", got), got
        else:
            assert got == wanted, f"{got!r} is not {wanted!r}"


# --- Layers 4 and 5: copying --------------------------------------------------------------


@when('{who:Person} presses the button "{label:Q}"')
def step_press_copy(context, who, label):
    """A button that stays on the page, such as a copy button."""
    p = page(context, who)
    # A person's browser lets a page they pressed a button on use the clipboard.
    p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=context.base_url)
    p.get_by_role("button", name=label, exact=True).first.click()


def _clipboard(context, who) -> str:
    # The site's Permissions-Policy lets none of its pages read the clipboard,
    # so it is read the way a paste elsewhere would: from a blank page that
    # this browser is given in place of an address of the site.
    p = page(context, who)
    blank = context.base_url + "/bdd-clipboard-reader"
    p.context.route(blank, lambda route: route.fulfill(content_type="text/html", body=""))
    reader = p.context.new_page()
    reader.goto(blank)
    copied = reader.evaluate("navigator.clipboard.readText()")
    reader.close()
    return copied


@then("the text for a Facebook group is on {who:Person}'s clipboard")
def step_group_clipboard(context, who):
    expect(page(context, who).get_by_role("button", name="Tekst je kopiran")).to_be_visible()
    # The Windows clipboard hands back line ends as CR LF.
    copied = _clipboard(context, who).replace("\r\n", "\n")
    assert copied == page(context, who).locator("#share-group").input_value(), copied


@then("the report's short address is on {who:Person}'s clipboard")
def step_link_clipboard(context, who):
    copied = _clipboard(context, who)
    assert copied == _short_url(context), copied


@then("the read-only texts are not shown while the copy buttons work")
def step_copies_hidden(context):
    p = page(context, "he")
    for label in ("Poveznica na ovaj oglas", "Tekst za poruku", "Tekst za Facebook grupu"):
        expect(p.get_by_label(label)).to_be_hidden()


@given("{who:Person}'s browser cannot copy to the clipboard")
def step_no_clipboard(context, who):
    # Older browsers, and pages not served over HTTPS, have no navigator.clipboard.
    person(context, who).browser_context.add_init_script(
        "Object.defineProperty(Navigator.prototype, 'clipboard', { get: () => undefined });"
    )


@given("{who:Person}'s browser refuses to copy")
def step_clipboard_refuses(context, who):
    # In-app browsers and some settings refuse writeText even after a tap.
    person(context, who).browser_context.add_init_script(
        "Object.defineProperty(Navigator.prototype, 'clipboard', { get: () => ({"
        " writeText: () => Promise.reject(new DOMException('Write permission denied',"
        " 'NotAllowedError')) }) });"
    )


def _all_selected(field) -> bool:
    return field.evaluate(
        "el => el.value.length > 0"
        " && el.selectionStart === 0 && el.selectionEnd === el.value.length"
    )


@then('the field "{label:Q}" is shown, focused, with all its text selected')
def step_field_selected(context, label):
    field = page(context, "he").get_by_label(label)
    expect(field).to_be_visible()
    expect(field).to_be_focused()
    assert _all_selected(field), f"The field {label!r} is not wholly selected"


@then('after {seconds:N} seconds {who:Person} still sees "{text:Q}"')
def step_still_sees(context, seconds, who, text):
    time.sleep(seconds)
    # Each field has its own note: the one beside the failed copy is shown.
    shown = page(context, who).get_by_text(text, exact=True).locator("visible=true")
    expect(shown).to_have_count(1)


@then('{who:Person} reads "{text:Q}"')
def step_reads(context, who, text):
    # Playwright's text matchers skip <noscript> even with JavaScript off; the
    # rendered text does not.
    shown = page(context, who).locator("body").inner_text()
    assert text in shown, f"{text!r} is not on the page:\n{shown[:SHOWN_TEXT_CHARS]}"


@when('{who:Person} taps the field "{label:Q}"')
def step_tap_field(context, who, label):
    page(context, who).get_by_label(label).click()
    context.focused_label = label


@then("the whole link in it is selected")
def step_link_selected(context):
    field = page(context, "he").get_by_label(context.focused_label)
    expect(field).to_be_visible()
    assert _all_selected(field), "Tapping the link field does not select the whole link"


@then('the page offers the links "{names:Q}"')
def step_links_offered(context, names):
    block = _share_block(context, "he")
    for name in [n.strip() for n in names.split(",")]:
        expect(block.get_by_role("link", name=name, exact=False).first).to_be_visible()


@then('the page shows the fields "{labels:Q}"')
def step_fields_shown(context, labels):
    p = page(context, "he")
    for label in [n.strip() for n in labels.split(",")]:
        field = p.get_by_label(label)
        expect(field).to_be_visible()
        assert field.input_value().strip(), f"The field {label!r} is empty"


# --- Layer 6: the image page ---------------------------------------------------------------


@then("the page shows the report's share image")
def step_image_page_picture(context):
    picture = page(context, "he").locator(".image-page-picture")
    expect(picture).to_be_visible()
    # The server draws the picture on the first request: wait for it, as a person would.
    page(context, "he").wait_for_function(
        f"img => img.complete && img.naturalWidth === {SIZES['post'][0]}",
        arg=picture.element_handle(),
    )


@then('the "{label:Q}" link downloads a {width:N} by {height:N} picture called "{name:Q}"')
def step_download_link(context, label, width, height, name):
    """The suite's browsers do not save downloads, so the file is fetched from
    the link's address; its name is the link's and the server's."""
    link = page(context, "he").get_by_role("link", name=label, exact=True)
    assert link.get_attribute("download") == name, link.get_attribute("download")
    response = web.get(link.evaluate("a => a.href"))
    assert response.status == HTTPStatus.OK, response.status
    assert f'filename="{name}"' in response.headers.get("content-disposition", ""), response.headers
    info = photos.describe(response.body)
    assert info["size"] == (width, height), info


# --- Instagram ----------------------------------------------------------------------------


@when('{who:Person} opens the section "{name:Q}"')
def step_open_section(context, who, name):
    """Opens every closed section of that name the visitor can see: an English
    page has one in each language's set."""
    summaries = page(context, who).locator("summary", has_text=name)
    expect(summaries.first).to_be_visible()
    for summary in summaries.all():
        is_closed = summary.evaluate("s => !s.parentElement.open")
        if summary.is_visible() and is_closed:
            summary.click()


def _caption(context) -> str:
    return page(context, "he").locator("#share-caption").input_value()


@then("the caption for Instagram holds the report's short address as text to type, and no link")
def step_caption_address(context):
    lines = _caption(context).split("\n")
    assert _typed_address(context) in lines, lines
    assert "http" not in _caption(context), _caption(context)


@then("the caption for Instagram says the link in a caption cannot be tapped")
def step_caption_says(context):
    assert "poveznica u opisu ne može dodirnuti" in _caption(context), _caption(context)


@then('the caption for Instagram ends with the hashtags "{tags:Q}"')
def step_caption_tags(context, tags):
    assert _caption(context).split("\n")[-1] == tags, _caption(context)


def _download(context, name: str) -> None:
    url = f"{report(context).url}{name}"
    context.share_image = web.get(url)
    assert context.share_image.status == HTTPStatus.OK, (
        f"{url} answered {context.share_image.status}"
    )


@when("a visitor downloads the report's story image")
def step_download_story(context):
    _download(context, "prica.jpg")


@when("a visitor downloads the report's preview image")
def step_download_preview(context):
    _download(context, "pregled.jpg")


@then("its top 250 and bottom 340 pixels are empty")
def step_story_bars(context):
    picture = _rgb(context.share_image.body)
    width, height = picture.size
    for top, bottom in ((0, STORY_TOP), (height - STORY_BOTTOM, height)):
        darkest = min(low for low, _high in picture.crop((0, top, width, bottom)).getextrema())
        assert darkest >= EMPTY_BRIGHTNESS, f"Something is drawn between {top} and {bottom} px"


@then("it marks a place for the link sticker above the bottom bar")
def step_story_sticker(context):
    picture = _rgb(context.share_image.body)
    width, height = picture.size
    above = picture.crop(
        (0, height - STORY_BOTTOM - STICKER_SEARCH_HEIGHT, width, height - STORY_BOTTOM)
    )
    violet = [
        c
        for _n, c in above.getcolors(width * STICKER_SEARCH_HEIGHT)
        if photos.close_to(c, ACCENT, COLOUR_TOLERANCE)
    ]
    assert violet, "No outlined place for the sticker above Instagram's bottom bar"


# --- The short address -----------------------------------------------------------------


def _opens_report(context, address: str) -> None:
    p = visitor(context).page
    p.goto(address)
    assert p.url == report(context).url, f"{address} led to {p.url}"


@then("typing the report's short address in capitals opens the report page")
def step_code_capitals(context):
    _opens_report(context, _short_url(context))


@then("typing the report's short address in small letters opens the report page")
def step_code_small(context):
    _opens_report(context, f"{context.base_url}/{report(context).public_id[:SHORT_ADDRESS_LENGTH]}")


@then("typing the report's whole code in capitals opens the report page")
def step_code_whole(context):
    _opens_report(context, f"{context.base_url}/{report(context).public_id.upper()}")


def _assert_not_found(context, url: str) -> None:
    response = web.get(url)
    assert response.status == HTTPStatus.NOT_FOUND, f"{url} answered {response.status}"
    p = visitor(context).page
    p.goto(url)
    expect(p.get_by_role("heading", level=1)).to_have_text(NOT_FOUND_HEADING)


@then(
    'the report page, the short address and the share image of "{label:Q}" give the not-found page'
)
@then(
    "the report page, the short address and the share image of the latest report"
    " give the not-found page"
)
def step_gone_everywhere(context, label=None):
    gone = report(context, label)
    for url in (gone.url, _short_url(context, label)):
        _assert_not_found(context, url)
    image = web.get(f"{gone.url}slika.jpg")
    assert image.status == HTTPStatus.NOT_FOUND, f"The share image answered {image.status}"


@then("a mistyped short address gives the not-found page")
def step_mistyped(context):
    # "2222" is a code no report in the scenario starts with (ids are random).
    code = "2222" if not report(context).public_id.startswith("2222") else "3333"
    _assert_not_found(context, f"{context.base_url}/{code}")


# --- The link preview ---------------------------------------------------------------------


def _read_preview(context) -> dict[str, str]:
    source = web.get(report(context).url, headers={"User-Agent": "facebookexternalhit/1.1"})
    assert source.status == HTTPStatus.OK, source.status
    return dict(META.findall(source.text))


@when("a link-preview robot reads the report page")
@when("a link-preview robot reads the report page again")
def step_robot(context):
    previous = getattr(context, "preview", None)
    context.preview = _read_preview(context)
    context.previous_preview = previous


@then('the preview is titled "{title:Q}"')
def step_preview_titled(context, title):
    assert context.preview.get("title") == title, context.preview


@then('the preview\'s title begins "{text:Q}"')
def step_preview_title_begins(context, text):
    assert context.preview.get("title", "").startswith(text), context.preview


@then('the preview\'s description begins "{text:Q}"')
def step_preview_description_begins(context, text):
    assert context.preview.get("description", "").startswith(text), context.preview


@then('the preview\'s language is "{locale:Q}"')
def step_preview_locale(context, locale):
    assert context.preview.get("locale") == locale, context.preview


@then("the preview's title is at most 60 characters and its description at most 110")
def step_preview_lengths(context):
    title, description = context.preview["title"], context.preview["description"]
    assert len(title) <= PREVIEW_TITLE_LIMIT and len(description) <= PREVIEW_DESCRIPTION_LIMIT, (
        title,
        description,
    )


@then('the preview\'s picture is a 1200 by 630 JPEG under 300 KB, described as "{alt:Q}"')
def step_preview_picture(context, alt):
    preview = context.preview
    assert (preview.get("image:width"), preview.get("image:height")) == ("1200", "630"), preview
    assert preview.get("image:alt") == alt, preview
    response = web.get(preview["image"].replace("&amp;", "&"))
    assert response.status == HTTPStatus.OK, response.status
    _assert_picture(response.body, "preview", "The preview picture")
    assert len(response.body) <= MAX_PICTURE_BYTES, len(response.body)


@then("the preview points to the report page")
def step_preview_url(context):
    assert context.preview.get("url") == report(context).url, context.preview


@then("the preview picture's address has changed")
def step_preview_changed(context):
    before, after = context.previous_preview["image"], context.preview["image"]
    assert before != after, f"The preview picture is still {after}"


@then("the preview's picture and the share image carry the green band of a closed report")
def step_green_band(context):
    preview = _rgb(web.get(context.preview["image"].replace("&amp;", "&")).body)
    post = _rgb(web.get(share_image_url(context)).body)
    for name, picture, spot in (
        ("the preview picture", preview, PREVIEW_BAND_SPOT),
        ("the share image", post, POST_BAND_SPOT),
    ):
        colour = picture.getpixel(spot)
        assert photos.close_to(colour, GREEN_BAND, COLOUR_TOLERANCE), (
            f"{name} has {colour} at {spot}"
        )


# --- The share image -----------------------------------------------------------------------


@when("a visitor downloads the report's share image")
def step_download_share_image(context):
    url = share_image_url(context)
    response = web.get(url)
    assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
    assert response.content_type == "image/jpeg", response.content_type
    context.share_image = response


@then("it is a picture of {width:N} by {height:N} pixels")
def step_share_image_size(context, width, height):
    kind = {size: name for name, size in SIZES.items()}[(width, height)]
    _assert_picture(context.share_image.body, kind, "The picture")


@then("asking for it again with its ETag answers that nothing changed")
def step_share_image_etag(context):
    etag = context.share_image.headers.get("etag", "")
    assert etag, f"No ETag: {context.share_image.headers}"
    again = web.get(share_image_url(context), headers={"If-None-Match": etag})
    assert again.status == HTTPStatus.NOT_MODIFIED, f"Expected 304 Not Modified, got {again.status}"


@then("the share image carries no EXIF data or GPS coordinates")
def step_share_image_no_exif(context):
    info = photos.describe(context.share_image.body)
    assert info["exif_tags"] == 0 and not info["gps"] and not info["has_exif_block"], (
        f"The share image carries metadata: {info}"
    )


@then("the report's share image is still served")
def step_share_image_served(context):
    response = web.get(share_image_url(context))
    assert response.status == HTTPStatus.OK, f"Expected the share image, got {response.status}"
    _assert_picture(response.body, "post", "The share image")


@then("the report's share image is no longer served")
def step_share_image_gone(context):
    response = web.get(share_image_url(context))
    assert response.status == HTTPStatus.NOT_FOUND, (
        f"Expected 404 for the share image, got {response.status}"
    )


@then('right after posting the page is headed "{heading:Q}" and says first, in bold, "{text:Q}"')
def step_posted_heading(context, heading, text):
    p = page(context, "she")
    expect(p.get_by_role("heading", level=1)).to_have_text(heading)
    posted = p.locator("section.posted")
    expect(posted.locator(".notice p").first.locator("strong")).to_have_text(text)
    # The heading comes first on the page: nothing, not sharing either, above it.
    first = p.evaluate("() => document.querySelector('main h1, main h2').textContent.trim()")
    assert first == heading, f"The first heading on the page is {first!r}"


# --- Where sharing is offered ------------------------------------------------------------


@then("the sharing links come right after the notice that {who:Person}'s report is published")
def step_sharing_first(context, who):
    p = page(context, who)
    notice = p.locator("section.posted")
    expect(notice).to_contain_text("Oglas je objavljen")
    # Nothing but the sharing section stands between the notice and the report.
    order = p.evaluate(
        """() => {
            const notice = document.querySelector('section.posted');
            const spread = document.querySelector('section.spread');
            const photo = document.querySelector('.gallery, .photo-none, .report-detail');
            const after = (a, b) =>
                !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
            return {
                spreadAfterNotice: after(notice, spread),
                spreadBeforeReport: after(spread, photo),
            };
        }"""
    )
    assert order == {"spreadAfterNotice": True, "spreadBeforeReport": True}, order
    box = p.locator("section.spread").bounding_box()
    assert box["y"] < p.viewport_size["height"], f"The sharing starts below the first screen: {box}"


# --- Asking with HEAD ---------------------------------------------------------------------


def _address_of(context, name: str) -> str:
    base = context.base_url
    posted = report(context)
    return {
        "the home page": f"{base}/",
        "the list of reports": f"{base}/oglasi/",
        "the map": f"{base}/oglasi/karta/",
        "the privacy page": f"{base}/privatnost/",
        "the emergency page": f"{base}/hitno/",
        "the page of vets and shelters": f"{base}/veterinari/",
        "the report page": posted.url,
        "the poster": f"{posted.url}plakat/",
        "the image page": f"{posted.url}slika/",
        "the story image page": f"{posted.url}slika/prica/",
        "the share image": f"{posted.url}slika.jpg",
        "the story image": f"{posted.url}prica.jpg",
        "the preview image": f"{posted.url}pregled.jpg",
        "the report's short address": _short_url(context),
        "a short address that matches no report": f"{base}/ZZZZZZ",
    }[name]


def _status(url: str, method: str) -> int:
    # A plain request on the shared connection (support/connections.py), as a
    # link checker would send it; redirects are followed, as a browser does.
    request = urllib.request.Request(
        url, method=method, headers=connections.header(connections.SHARED_ADDRESS)
    )
    try:
        with urllib.request.urlopen(request, timeout=LINK_CHECK_TIMEOUT_S) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


@then("asking for {name} with HEAD gives the same status as with GET, which is {status:d}")
def step_head_like_get(context, name, status):
    url = _address_of(context, name)
    answers = {method: _status(url, method) for method in ("GET", "HEAD")}
    assert answers == {"GET": status, "HEAD": status}, f"{url} answered {answers}"
