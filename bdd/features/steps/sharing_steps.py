"""Steps for the printable poster and the sharing links on a report page."""

import re
from urllib.parse import parse_qs, urlparse

import segno
from behave import then
from playwright.sync_api import expect
from support import web
from support.scenario import page, report

META = re.compile(r'<meta\s+property="og:(\w+)"\s+content="([^"]*)"')


def _poster_url(context) -> str:
    return f"{report(context).url}plakat/"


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


@then("the share preview's photo can be downloaded")
def step_preview_photo(context):
    image = _preview(context).get("image", "")
    assert image.startswith("http"), f"The preview photo needs a full address, got {image!r}"
    response = web.get(image)
    assert response.status == 200 and response.content_type.startswith("image/"), (
        f"{image} answered {response.status} {response.content_type}"
    )
