"""Steps for the printable poster and the sharing links on a report page."""

import re
from urllib.parse import parse_qs, urlparse

import segno
from behave import given, then, when
from playwright.sync_api import expect
from support import photos, web
from support.scenario import page, person, report, share_image_url

META = re.compile(r'<meta\s+property="og:([\w:]+)"\s+content="([^"]*)"')
SHARE_IMAGE_SIZE = (1080, 1350)


def _poster_url(context) -> str:
    return f"{report(context).url}plakat/"


def _assert_share_image(data: bytes, where: str) -> None:
    info = photos.describe(data)
    assert info["format"] == "JPEG" and info["size"] == SHARE_IMAGE_SIZE, (
        f"{where} is not a 1080x1350 JPEG: {info['format']} {info['size']}"
    )


@then("the poster shows the report's photo")
def step_poster_photo(context):
    p = page(context, "he")
    photo = p.locator(".poster-photo")
    expect(photo).to_be_visible()
    loaded = photo.evaluate("img => img.complete && img.naturalWidth > 0")
    assert loaded, "The poster's photo did not load"


@then("the poster prints the address of the report page")
def step_poster_address(context):
    p = page(context, "he")
    address = report(context).url.split("://", 1)[1]
    expect(p.locator(".poster-url")).to_have_text(address)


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


@then("the QR code on the poster holds the address of the report page")
def step_poster_qr(context):
    """The page's code must be the QR code of the report's address. The suite
    encodes the address itself and compares the drawn modules."""
    p = page(context, "he")
    drawn = p.locator(".poster-qr svg path").get_attribute("d")
    expected = segno.make(report(context).url, error="m").svg_inline(border=2, omitsize=True)
    expected_path = re.search(r'\sd="([^"]+)"', expected).group(1)
    assert drawn == expected_path, (
        "The QR code on the poster is not the code of the report page's address "
        f"{report(context).url}"
    )


@then("the poster address leads {who:Person} back to the report page")
def step_poster_redirects(context, who):
    p = page(context, who)
    p.goto(_poster_url(context))
    assert p.url == report(context).url, f"Expected the report page, got {p.url}"
    assert p.locator(".poster").count() == 0, "A poster is shown"


def _link_query(context, who, name) -> dict[str, list[str]]:
    p = page(context, who)
    href = p.get_by_role("link", name=name).get_attribute("href")
    return parse_qs(urlparse(href).query)


@then("the WhatsApp link carries the animal's name and the address of the report page")
def step_whatsapp(context):
    text = _link_query(context, "he", "Podijeli na WhatsAppu")["text"][0]
    assert "Mrkva" in text, text
    assert text.endswith(report(context).url), text


@then("the Facebook link carries the address of the report page")
def step_facebook(context):
    shared = _link_query(context, "he", "Podijeli na Facebooku")["u"][0]
    assert shared == report(context).url, shared


def _preview(context) -> dict[str, str]:
    source = web.get(report(context).url)
    assert source.status == 200, source.status
    return dict(META.findall(source.text))


@then('the report page\'s share preview is titled "{title:Q}"')
def step_preview_title(context, title):
    preview = _preview(context)
    assert preview.get("title") == title, preview
    assert "Mrkva" in preview.get("description", ""), preview


@then("the share preview points to the report page")
def step_preview_url(context):
    assert _preview(context).get("url") == report(context).url


@then("the share preview's picture is the report's share image, 1080 by 1350 pixels")
def step_preview_image(context):
    preview = _preview(context)
    image = preview.get("image", "")
    assert image == share_image_url(context), f"The preview picture is {image!r}"
    assert (preview.get("image:width"), preview.get("image:height")) == ("1080", "1350"), preview
    response = web.get(image)
    assert response.status == 200 and response.content_type == "image/jpeg", (
        f"{image} answered {response.status} {response.content_type}"
    )
    _assert_share_image(response.body, image)


# --- The share image ----------------------------------------------------------------


@when("a visitor downloads the report's share image")
def step_download_share_image(context):
    url = share_image_url(context)
    response = web.get(url)
    assert response.status == 200, f"{url} answered {response.status}"
    assert response.content_type == "image/jpeg", response.content_type
    context.share_image = response


@then("it is a picture of 1080 by 1350 pixels")
def step_share_image_size(context):
    _assert_share_image(context.share_image.body, "The share image")


@then("asking for it again with its ETag answers that nothing changed")
def step_share_image_etag(context):
    etag = context.share_image.headers.get("etag", "")
    assert etag, f"No ETag: {context.share_image.headers}"
    again = web.get(share_image_url(context), headers={"If-None-Match": etag})
    assert again.status == 304, f"Expected 304 Not Modified, got {again.status}"


@then("the share image carries no EXIF data or GPS coordinates")
def step_share_image_no_exif(context):
    info = photos.describe(context.share_image.body)
    assert info["exif_tags"] == 0 and not info["gps"] and not info["has_exif_block"], (
        f"The share image carries metadata: {info}"
    )


@then('the "{label:Q}" link gives {who:Person} the share image')
def step_share_image_link(context, label, who):
    """The link is a download link to the share image. (The suite's browsers
    do not save downloads, so the file is fetched from the link's address.)"""
    p = page(context, who)
    link = p.get_by_role("link", name=label)
    assert link.get_attribute("download") is not None, "The link is not a download link"
    url = link.evaluate("a => a.href")
    assert url == share_image_url(context), f"The link leads to {url}"
    response = web.get(url)
    assert response.status == 200, f"{url} answered {response.status}"
    _assert_share_image(response.body, "The downloaded image")


@then("the report's share image is still served")
def step_share_image_served(context):
    response = web.get(share_image_url(context))
    assert response.status == 200, f"Expected the share image, got {response.status}"
    _assert_share_image(response.body, "The share image")


@then("the report's share image is no longer served")
def step_share_image_gone(context):
    response = web.get(share_image_url(context))
    assert response.status == 404, f"Expected 404 for the share image, got {response.status}"


@then('right after posting the page is headed "{heading:Q}" and says first, in bold, "{text:Q}"')
def step_posted_heading(context, heading, text):
    p = page(context, "she")
    expect(p.get_by_role("heading", level=1)).to_have_text(heading)
    posted = p.locator("section.posted")
    expect(posted.locator(".notice p").first.locator("strong")).to_have_text(text)
    # The heading comes first on the page: nothing, not sharing either, above it.
    first = p.evaluate("() => document.querySelector('main h1, main h2').textContent.trim()")
    assert first == heading, f"The first heading on the page is {first!r}"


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


def _group_text(context) -> str:
    p = page(context, "she")
    return p.get_by_label("Tekst za Facebook grupe").input_value()


@then('the text for Facebook groups begins "{text:Q}"')
def step_group_begins(context, text):
    shown = _group_text(context)
    assert shown.startswith(text), f"The text for Facebook groups is {shown!r}"


@then('it ends "{text:Q}" and the address of the report page')
def step_group_ends(context, text):
    shown = _group_text(context)
    assert shown.endswith(f"{text} {report(context).url}"), (
        f"The text for Facebook groups is {shown!r}"
    )


@then("the WhatsApp link carries the same text")
def step_whatsapp_same(context):
    carried = _link_query(context, "she", "Podijeli na WhatsAppu")["text"][0]
    assert carried == _group_text(context), carried


@when('{who:Person} presses the button "{label:Q}"')
def step_press_copy(context, who, label):
    """A button that stays on the page, such as a copy button."""
    p = page(context, who)
    # A person's browser lets a page they pressed a button on use the clipboard.
    p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=context.base_url)
    p.get_by_role("button", name=label).click()


@then("the text for Facebook groups is on {who:Person}'s clipboard")
def step_group_clipboard(context, who):
    p = page(context, who)
    expect(p.get_by_role("button", name="Tekst je kopiran")).to_be_visible()
    # The site's Permissions-Policy lets none of its pages read the clipboard,
    # so it is read the way a paste elsewhere would: from a blank page that
    # this browser is given in place of an address of the site.
    blank = context.base_url + "/bdd-clipboard-reader"
    p.context.route(blank, lambda route: route.fulfill(content_type="text/html", body=""))
    reader = p.context.new_page()
    reader.goto(blank)
    copied = reader.evaluate("navigator.clipboard.readText()")
    reader.close()
    assert copied == _group_text(context), copied


@then("the read-only link and text for Facebook groups are not shown")
def step_copies_hidden(context):
    p = page(context, "he")
    expect(p.get_by_label("Poveznica na ovaj oglas")).to_be_hidden()
    expect(p.get_by_label("Tekst za Facebook grupe")).to_be_hidden()


@given("{who:Person}'s browser cannot copy to the clipboard")
def step_no_clipboard(context, who):
    # Older browsers, and pages not served over HTTPS, have no navigator.clipboard.
    person(context, who).browser_context.add_init_script(
        "Object.defineProperty(Navigator.prototype, 'clipboard', { get: () => undefined });"
    )


@when('{who:Person} moves into the field "{label:Q}"')
def step_focus_field(context, who, label):
    page(context, who).get_by_label(label).focus()
    context.focused_label = label


@then("the whole link in it is selected")
def step_link_selected(context):
    field = page(context, "he").get_by_label(context.focused_label)
    expect(field).to_be_visible()
    selected = field.evaluate(
        "el => el.value.length > 0"
        " && el.selectionStart === 0 && el.selectionEnd === el.value.length"
    )
    assert selected, "Focusing the link field does not select the whole link"
