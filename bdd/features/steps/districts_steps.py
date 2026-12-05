"""Steps for the city district a report names when its area is shown."""

import re
from urllib.parse import unquote

from behave import given, then, when
from playwright.sync_api import expect
from support import ui, web
from support.places import (
    DISTRICT_OF_ITS_PUBLIC_PLACE,
    DISTRICT_OF_THAT_PIN,
    PIN_NORTH_OF_THE_RAILWAY,
    ZAGREB_DISTRICTS,
)
from support.scenario import page, person, remember_report, report, share_image_url, visitor

PREVIEW_TITLE = re.compile(r'<meta\s+property="og:title"\s+content="([^"]*)"')
MAP_DATA = "/oglasi/karta.geojson?scope=all"

# --- Posting with or without a typed area ----------------------------------------


def _post(context, who, kind, species, **fields):
    someone = person(context, who)
    posted = ui.post_report(
        someone.page,
        context.photo_dir,
        context.base_url,
        kind=kind,
        species=species,
        poster=someone.name,
        email=someone.email,
        **fields,
    )
    return remember_report(context, posted)


@given(
    '{who:Person} has posted a {kind:Kind} {species:Species} report named "{name:Q}" at {place} '
    "without naming the area"
)
@when(
    '{who:Person} posts a {kind:Kind} {species:Species} report named "{name:Q}" at {place} '
    "without naming the area"
)
def step_posted_named_without_area(context, who, kind, species, name, place):
    _post(context, who, kind, species, name=name, place=place, area="")


@given(
    "{who:Person} has posted a {kind:Kind} {species:Species} report at {place} "
    "without naming the area"
)
def step_posted_without_area(context, who, kind, species, place):
    _post(context, who, kind, species, place=place, area="")


@given(
    '{who:Person} has posted a lost cat report named "{name:Q}" at {place}, '
    'naming the area "{typed:Q}"'
)
def step_posted_with_area(context, who, name, place, typed):
    _post(context, who, "lost", "cat", name=name, place=place, area=typed)


@when(
    'Ana posts a lost cat report named "{name:Q}" with its pin north of the railway '
    "and no typed area"
)
def step_posted_across_the_railway(context, name):
    _post(context, "Ana", "lost", "cat", name=name, exact=PIN_NORTH_OF_THE_RAILWAY, area="")


# --- Where the area is shown ------------------------------------------------------


def _report_page(context):
    """The report page as an anonymous visitor's browser shows it."""
    p = visitor(context).page
    p.goto(report(context).url)
    return p


@then('the place under the report\'s name is "{place:Q}"')
def step_place_under_name(context, place):
    expect(_report_page(context).locator(".detail-where")).to_have_text(place)


@then("no place is named under the report's name")
def step_no_place_under_name(context):
    p = _report_page(context)
    expect(p.locator(".detail-when")).to_be_visible()
    expect(p.locator(".detail-where")).to_have_count(0)


@then("the page names none of Zagreb's districts")
def step_no_district(context):
    source = web.get(report(context).url).text
    named = [district for district in ZAGREB_DISTRICTS if district in source]
    assert not named, f"A report outside Zagreb names {named}"


@then('the card of "{title:Q}" names the place "{place:Q}"')
def step_card_place(context, title, place):
    p = page(context, "he")
    card = p.locator("article.card").filter(has=p.locator(".card-title", has_text=title))
    expect(card).to_have_count(1)
    expect(card.locator(".card-meta")).to_contain_text(place)


@then('the popup names the place "{place:Q}"')
def step_popup_place(context, place):
    expect(page(context, "he").locator(".leaflet-popup-content")).to_contain_text(place)


@then('the poster names the place "{place:Q}"')
def step_poster_place(context, place):
    expect(page(context, "he").locator(".poster-where")).to_contain_text(f", {place}")


@then('the link preview\'s title is "{text:Q}"')
def step_preview_title(context, text):
    found = PREVIEW_TITLE.search(web.get(report(context).url).text)
    assert found and found.group(1) == text, (
        f"The link preview's title is {found.group(1) if found else None!r}"
    )


@then('the browser tab is titled "{text:Q}"')
def step_tab_title(context, text):
    title = page(context, "he").title()
    assert title.startswith(text), f"The browser tab is titled {title!r}"


@then("the report's share image is no longer the one downloaded before")
def step_share_image_changed(context):
    before = context.share_image
    after = web.get(share_image_url(context))
    assert after.status == 200, f"The share image answered {after.status}"
    assert after.headers.get("etag") != before.headers.get("etag"), (
        "The share image kept its ETag after the district changed"
    )
    assert after.body != before.body, "The share image was not drawn again"


# --- Privacy: the public place's district, never the pin's -------------------------


@then(
    "the district of the exact pin appears nowhere on that report: not on its page, card, "
    "poster or contact page, not in the map data and not in the sharing texts"
)
def step_pin_district_nowhere(context):
    posted = report(context)
    texts = {
        "the report page": web.get(posted.url).text,
        "the poster": web.get(f"{posted.url}plakat/").text,
        "the contact page": web.get(f"{posted.url}kontakt/").text,
    }
    features = web.get(context.base_url + MAP_DATA).json()["features"]
    texts["the map data"] = str(
        [f["properties"] for f in features if f["properties"]["id"] == posted.public_id]
    )
    p = visitor(context).page
    p.goto(context.base_url + "/oglasi/")
    card = p.locator("article.card").filter(has=p.locator(f'a[href$="/oglas/{posted.public_id}/"]'))
    expect(card).to_have_count(1)
    texts["the card"] = card.inner_text()
    p.goto(posted.url)
    texts["the WhatsApp link"] = unquote(
        p.get_by_role("link", name="Podijeli na WhatsAppu").get_attribute("href")
    )
    texts["the text for a Facebook group"] = p.locator("#share-group").input_value()
    texts["the Instagram caption"] = p.locator("#share-caption").input_value()
    for where, text in texts.items():
        assert DISTRICT_OF_ITS_PUBLIC_PLACE in text, (
            f"{where} should name {DISTRICT_OF_ITS_PUBLIC_PLACE}: {text[:300]!r}"
        )
    found = [where for where, text in texts.items() if DISTRICT_OF_THAT_PIN in text]
    assert not found, f"{DISTRICT_OF_THAT_PIN}, the district of the exact pin, is on: {found}"
