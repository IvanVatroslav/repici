"""Steps for english_sharing.feature: the share block, the poster, the
images and the link preview of a report's English page (docs/DECISIONS.md,
D4 and D6). The report is posted in Croatian; its English page is its
address under /en/."""

import re
from http import HTTPStatus
from urllib.parse import parse_qs, urlparse

from behave import given, then, when
from playwright.sync_api import expect
from support import photos, web
from support.scenario import PRINTED_CODE_LENGTH, page, post_as, report

META = re.compile(r'<meta\s+property="og:([\w:]+)"\s+content="([^"]*)"')
IMAGES = {
    "share": ("slika.jpg", (1080, 1350)),
    "story": ("prica.jpg", (1080, 1920)),
    "preview": ("pregled.jpg", (1200, 630)),
}
# The animal a step names: (species, sex).
ANIMALS = {"tomcat": ("cat", "male"), "female cat": ("cat", "female"), "dog": ("dog", "")}
PRONOUNS = {"he", "him", "his", "she", "her", "hers"}


def _english(url: str, base: str) -> str:
    return url.replace(base, base + "/en", 1)


def _english_url(context) -> str:
    return _english(report(context).url, context.base_url)


def _code(context) -> str:
    return report(context).public_id[:PRINTED_CODE_LENGTH].upper()


def _path(url: str) -> str:
    return urlparse(url).path


def _block(context, who):
    return page(context, who).locator("section.spread")


def _english_set(context, who):
    return _block(context, who).locator("details.spread-english")


@given("{who:Person} has posted a {kind:Kind} report about a {animal}")
def step_posted_about(context, who, kind, animal):
    species, sex = ANIMALS[animal]
    post_as(context, who, kind, species, sex=sex)


@when("{who:Person} opens the English report page")
def step_open_english_report(context, who):
    page(context, who).goto(_english_url(context))


@when("{who:Person} opens the English manage page of her report")
def step_open_english_manage(context, who):
    page(context, who).goto(_english(report(context).manage_url, context.base_url))


@when("{who:Person} opens the English poster page")
def step_open_english_poster(context, who):
    page(context, who).goto(f"{_english_url(context)}plakat/")


@then('the share block says "{heading:Q}" before its first set')
def step_first_set_heading(context, heading):
    block = _block(context, "he")
    expect(block.locator("h3.spread-language")).to_have_text(heading)
    order = block.evaluate(
        """block => {
            const after = (a, b) =>
                !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
            const heading = block.querySelector('h3.spread-language');
            const local = block.querySelector('#share-message');
            const english = block.querySelector('details.spread-english');
            return after(heading, local) && after(local, english);
        }"""
    )
    assert order, "The Croatian set does not come between its heading and the English set"


@then(
    'the first set\'s text for a message is in Croatian, labelled "{label:Q}", '
    "and ends with the report's short address"
)
def step_local_message(context, label):
    p = page(context, "he")
    short = f"{context.base_url}/{_code(context)}"
    field = p.get_by_label(label, exact=True)
    expect(field).to_have_attribute("lang", "hr")
    text = field.input_value()
    assert text.startswith("NESTALA MAČKA") and text.endswith(" " + short), text
    assert p.locator("#share-link").input_value() == short


@then("the first set's pictures and poster are the Croatian ones, labelled as Croatian")
def step_local_pictures(context):
    block = _block(context, "he")
    croatian = _path(report(context).url)
    for name, path in (
        ("Picture for a post (in Croatian)", f"{croatian}slika/"),
        ("Print a poster (in Croatian)", f"{croatian}plakat/"),
    ):
        expect(block.get_by_role("link", name=name, exact=True)).to_have_attribute("href", path)


@then('the English set is folded under "{summary:Q}"')
def step_english_folded(context, summary):
    english = _english_set(context, "he")
    expect(english.locator(":scope > summary")).to_have_text(summary)
    expect(english).not_to_have_attribute("open", "")
    expect(english.locator("#share-en-message")).to_be_hidden()


@then(
    'the English set\'s text for a message begins "{text:Q}" and ends with the '
    "report's short address under /en/"
)
def step_english_message(context, text):
    english = _english_set(context, "he")
    short = f"{context.base_url}/en/{_code(context)}"
    message = english.locator("#share-en-message").input_value()
    assert message.startswith(text) and message.endswith(" " + short), message
    assert english.locator("#share-en-link").input_value() == short
    whatsapp = english.locator(".spread-whatsapp").get_attribute("href")
    assert parse_qs(urlparse(whatsapp).query)["text"] == [message], whatsapp


@then("the English set's pictures and poster are the English ones")
def step_english_pictures(context):
    english = _english_set(context, "he")
    path = _path(_english_url(context))
    links = (("Picture for a post", f"{path}slika/"), ("Print a poster", f"{path}plakat/"))
    for name, href in links:
        expect(english.get_by_role("link", name=name, exact=True)).to_have_attribute("href", href)


@when('{who:Person} presses the English set\'s "Share" once the picture is ready')
def step_press_english_share(context, who):
    english = page(context, who).locator("details.spread-english")
    english.scroll_into_view_if_needed()
    expect(english).to_have_attribute("data-picture", re.compile("ready|missing"))
    english.get_by_role("button", name="Share", exact=True).click()


@then(
    "{who:Person}'s share sheet got the English share image and a text that ends "
    "with the report's short address under /en/"
)
def step_english_shared(context, who):
    shares = page(context, who).evaluate("window.bddShares")
    assert len(shares) == 1, shares
    image = web.get(f"{_english_url(context)}slika.jpg")
    files = [(f["name"], f["size"]) for f in shares[0]["files"]]
    assert files == [("lost-cat-mrkva-tresnjevka.jpg", len(image.body))], files
    short = f"{context.base_url}/en/{_code(context)}"
    assert shares[0]["text"].endswith(" " + short), shares[0]["text"]


@then("the Croatian set's WhatsApp link on {who:Person}'s page sends a text beginning \"{text:Q}\"")
def step_local_update_whatsapp(context, who, text):
    block = page(context, who).locator("#share-update")
    href = block.locator(".spread-whatsapp").first.get_attribute("href")
    sent = parse_qs(urlparse(href).query)["text"][0]
    short = f"{context.base_url}/{_code(context)}"
    assert sent.startswith(text) and sent.endswith(" " + short), sent
    field = block.get_by_label("Text for the places you shared in (in Croatian)")
    expect(field).to_have_value(sent)


@then(
    "the English set's update text begins \"{text:Q}\" and ends with the report's "
    "short address under /en/"
)
def step_english_update(context, text):
    english = page(context, "she").locator("#share-update details.spread-english")
    short = f"{context.base_url}/en/{_code(context)}"
    update = english.locator("#update-en-message").input_value()
    assert update.startswith(text) and update.endswith(" " + short), update


@then('the poster\'s date reads like "{example:Q}"')
def step_poster_date(context, example):
    where = page(context, "he").locator(".poster-where").inner_text()
    months = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
    assert re.search(rf": \d{{1,2}} (?:{months}) \d{{4}}\b", where), (
        f"The poster's date reads {where!r}, not like {example!r}"
    )


@then(
    "the English share, story and preview images are pictures at addresses "
    "other than the Croatian ones"
)
def step_english_images(context):
    for kind, (name, size) in IMAGES.items():
        english = f"{_english_url(context)}{name}"
        croatian = f"{report(context).url}{name}"
        drawn = web.get(english)
        assert drawn.status == HTTPStatus.OK and drawn.content_type == "image/jpeg", (
            english,
            drawn.status,
        )
        info = photos.describe(drawn.body)
        assert info["size"] == size, f"The English {kind} image is {info['size']}"
        local = web.get(croatian)
        assert drawn.body != local.body, f"The English {kind} image is the Croatian one"
        assert drawn.headers.get("etag") != local.headers.get("etag"), f"One ETag for {kind}"


@when("a link-preview robot reads the English report page")
def step_robot_english(context):
    source = web.get(_english_url(context), headers={"User-Agent": "facebookexternalhit/1.1"})
    assert source.status == HTTPStatus.OK, source.status
    context.preview = dict(META.findall(source.text))


@then("the preview points to the English report page and its English picture")
def step_preview_english(context):
    preview = context.preview
    assert preview.get("url") == _english_url(context), preview
    picture = preview.get("image", "").replace("&amp;", "&")
    assert picture.startswith(f"{_english_url(context)}pregled.jpg?v="), preview
    assert web.get(picture).status == HTTPStatus.OK, picture


@then('no English text in the share block says "he", "him", "she" or "her"')
def step_no_pronouns(context):
    english = _english_set(context, "he")
    texts = english.locator("textarea").evaluate_all("fields => fields.map(f => f.value)")
    assert texts, "The English set has no texts"
    for text in texts:
        words = {w.strip(".,:;?!()").lower() for w in text.split()}
        assert not words & PRONOUNS, f"{text!r} says {sorted(words & PRONOUNS)}"


@then("neither does the English poster, where the report has one")
def step_poster_no_pronouns(context):
    p = page(context, "he")
    poster = f"{_english_url(context)}plakat/"
    p.goto(poster)
    if not p.locator(".poster").count():
        return  # a sighting has no poster: its address leads back to the report
    words = {w.strip(".,:;?!()").lower() for w in p.locator(".poster").inner_text().split()}
    assert not words & PRONOUNS, f"The poster says {sorted(words & PRONOUNS)}"
