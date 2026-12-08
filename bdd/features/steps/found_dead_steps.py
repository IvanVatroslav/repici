"""Steps for reports of an animal found or seen no longer alive (found_dead.feature)."""

import io
import re
import secrets
from http import HTTPStatus

from behave import given, then, when
from PIL import Image
from playwright.sync_api import expect
from support import photos, ui, web
from support.scenario import page, person, post_as, report, visitor

# Random bytes that make a photo's file name unique.
UNIQUE_NAME_BYTES = 4
# Pictures are compared at this size: enough to count their colours.
SAMPLE_SIZE = (120, 120)
# A picture that shares no photo has at most this share of the photo's colour.
PHOTO_SHARE_MAX = 0.02

# The grey of the chip (--muted in site.css), as the browser reports it.
GREY = "rgb(92, 90, 102)"
PICTURES = ("slika.jpg", "prica.jpg", "pregled.jpg")


def _teal_photo() -> str:
    """A photo of a colour the site never draws, so it can be told on any picture."""
    return f"teal-{secrets.token_hex(UNIQUE_NAME_BYTES)}.jpg"


def _teal_share(data: bytes) -> float:
    """The part of a picture's pixels that are the teal of the test photo."""
    img = Image.open(io.BytesIO(data)).convert("RGB").resize(SAMPLE_SIZE)
    pixels = list(img.getdata())
    teal = photos.COLOURS["teal"]
    return sum(photos.close_to(px, teal) for px in pixels) / len(pixels)


# --- Posting ---------------------------------------------------------------------------


@when("{who:Person} posts that a {species:Species} was found dead in {place}, without a photo")
def step_post_found_dead(context, who, species, place):
    post_as(context, who, "found", species, place=place, photos=(), dead=True)


@when("{who:Person} posts that a {species:Species} was found dead in {place}, with a photo")
def step_post_found_dead_photo(context, who, species, place):
    post_as(context, who, "found", species, place=place, photos=(_teal_photo(),), dead=True)


@when("{who:Person} posts that a {species:Species} was seen dead in {place}")
def step_post_seen_dead(context, who, species, place):
    post_as(context, who, "spotted", species, place=place, photos=(), dead=True)


@given("{who:Person} uses a browser {how}")
def step_browser(context, who, how):
    """ "with JavaScript" or "without JavaScript": the form has to work both ways."""
    assert how in ("with JavaScript", "without JavaScript"), how
    context.cast.new_browser(person(context, who), javascript=how == "with JavaScript")


@when("{who:Person} fills in a complete found report without a photo")
def step_found_no_photo(context, who):
    someone = person(context, who)
    ui.fill_complete_form(
        someone.page,
        context.photo_dir,
        kind="found",
        description=ui.DEFAULT_DESCRIPTION[("found", "cat")],
        photos=(),
        email=someone.email,
    )


def _field_order(p) -> list[str]:
    """The names of the form's fields, top to bottom, up to the "add more details" fold."""
    return p.locator("form.report-form").evaluate(
        """form => {
            const fold = form.querySelector('details.more-details');
            return [...form.elements]
              .filter(el => el.name && !(fold && fold.contains(el)))
              .map(el => el.name);
        }"""
    )


@then('the tick comes after the animal and its colours, before "Dodaj više detalja"')
def step_tick_after_colours(context):
    p = page(context, "she")
    names = _field_order(p)
    assert "is_dead" in names, f"The tick is not above the fold: {names}"
    last_identity = max(names.index(n) for n in ("species", "colours") if n in names)
    assert names.index("is_dead") > last_identity, f"The tick comes too early: {names}"
    assert names.index("is_dead") < names.index("email"), f"The tick comes too late: {names}"


@then("the edit page has the tick after the colours and before the description")
def step_edit_tick_order(context):
    p = page(context, "she")
    p.goto(report(context).manage_url)
    ui.click_and_wait(p, p.get_by_role("link", name="Uredi podatke"))
    names = p.locator("form:has([name=is_dead])").evaluate(
        "form => [...form.elements].filter(el => el.name).map(el => el.name)"
    )
    dead = names.index("is_dead")
    assert dead > max(i for i, n in enumerate(names) if n == "colours"), names
    assert dead < names.index("description"), names


@then('the form has no "{label:Q}" tick')
def step_no_tick(context, label):
    expect(page(context, "she").get_by_label(label, exact=True)).to_have_count(0)


@when('{who:Person} unticks "{label:Q}" on the edit page')
def step_untick_on_edit(context, who, label):
    p = page(context, who)
    p.goto(report(context).manage_url)
    ui.click_and_wait(p, p.get_by_role("link", name="Uredi podatke"))
    ui.set_consent(p, label, False)
    ui.save_edit(p)


# --- The report page -------------------------------------------------------------------


@then('the photo heading reads "{text:Q}" and is {marked} required')
def step_photo_heading(context, text, marked):
    heading = page(context, "she").locator(".photo-drop > label:not(.photo-pick)")
    # The star, when shown, follows the words with no space.
    expect(heading).to_have_text(re.compile(rf"^{re.escape(text)}\*?$"), use_inner_text=True)
    star = heading.locator(".req")
    if marked == "marked":
        expect(star).to_be_visible()
    else:
        expect(star).to_be_hidden()


@then('the report is titled "{title:Q}"')
def step_titled(context, title):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.get_by_role("heading", level=1)).to_have_text(title)


@then('the English report page is titled "{title:Q}"')
def step_english_titled(context, title):
    p = person(context, "she").page
    expect(p.get_by_role("heading", level=1)).to_have_text(title)


@then('the report page keeps its photo folded under "{summary:Q}", warning first "{line:Q}"')
def step_folded(context, summary, line):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.locator("#photo-fold > summary")).to_have_text(summary, use_inner_text=True)
    expect(p.locator("#photo-fold")).not_to_have_attribute("open", "")
    expect(p.locator(".gallery img")).to_have_count(1)
    expect(p.locator(".gallery img")).to_be_hidden()
    # Readable before the press, right above the fold.
    warning = p.get_by_text(line, exact=True)
    expect(warning).to_be_visible()
    assert warning.evaluate("el => el.nextElementSibling.id") == "photo-fold"


@when('a visitor opens "{summary:Q}"')
def step_open_fold(context, summary):
    visitor(context).page.locator("summary", has_text=summary).click()


@then('the photo is shown, and the fold offers "{summary:Q}"')
def step_photo_shown(context, summary):
    p = visitor(context).page
    expect(p.locator("#photo-fold > summary")).to_have_text(summary, use_inner_text=True)
    img = p.locator(".gallery img")
    expect(img).to_be_visible()
    img.evaluate("img => img.decode()")
    assert img.evaluate("img => img.naturalWidth") > 0, "The photo did not load"


@then("the report page shows its photo unfolded")
def step_unfolded(context):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.locator("#photo-fold")).to_have_count(0)
    expect(p.locator(".gallery img")).to_be_visible()


# --- Off the report page ---------------------------------------------------------------


def _card(p, posted):
    return p.locator(f'.card:has(a.card-link[href$="/oglas/{posted.public_id}/"])')


@then('its card on the home page and in the list shows no photo and a grey "{chip:Q}" chip')
def step_cards(context, chip):
    posted = report(context)
    p = visitor(context).page
    for address in ("/", "/oglasi/"):
        p.goto(context.base_url + address)
        card = _card(p, posted)
        expect(card).to_have_count(1)
        expect(card.locator("img")).to_have_count(0)
        expect(card.locator(".kind")).to_have_text(chip)
        expect(card.locator(".kind")).to_have_css("background-color", GREY)
        expect(card.locator(".kind-found")).to_have_count(0)


@then("the map gives its place no photo")
def step_map(context):
    posted = report(context)
    data = web.get(f"{context.base_url}/oglasi/karta.geojson").json()
    features = [f for f in data["features"] if f["properties"]["id"] == posted.public_id]
    assert len(features) == 1, f"The map data has {len(features)} places for the report"
    assert features[0]["properties"]["thumb"] is None, features[0]["properties"]


@then("none of its pictures carries the photo, the link preview's included")
def step_pictures(context):
    posted = report(context)
    p = visitor(context).page
    p.goto(posted.url)
    preview = p.locator('meta[property="og:image"]').get_attribute("content")
    assert re.search(rf"/oglas/{posted.public_id}/pregled\.jpg\?v=", preview), preview
    for address in [posted.url + name for name in PICTURES] + [preview]:
        response = web.get(address)
        assert response.status == HTTPStatus.OK, f"{address} answered {response.status}"
        share = _teal_share(response.body)
        assert share < PHOTO_SHARE_MAX, (
            f"{address} carries the photo ({share:.0%} of it is its colour)"
        )


@then("the report offers no poster, and its poster address answers 404")
def step_no_poster(context):
    posted = report(context)
    p = visitor(context).page
    p.goto(posted.url)
    expect(p.locator('a[href$="/plakat/"]')).to_have_count(0)
    response = web.get(posted.url + "plakat/")
    assert response.status == HTTPStatus.NOT_FOUND, f"The poster address answered {response.status}"


@then("the report offers its poster again")
def step_poster_again(context):
    posted = report(context)
    response = web.get(posted.url + "plakat/")
    assert response.status == HTTPStatus.OK, f"The poster address answered {response.status}"


@then("the photo's address appears nowhere but inside the report page's fold")
def step_photo_address(context):
    posted = report(context)
    assert posted.photo_urls, "The scenario saw no photo address after posting"
    paths = {url.removeprefix(context.base_url) for url in posted.photo_urls}
    p = visitor(context).page

    def outside_fold(address: str) -> str:
        p.goto(address)
        return p.evaluate(
            "() => { const c = document.documentElement.cloneNode(true);"
            " c.querySelector('#photo-fold').remove(); return c.outerHTML; }"
        )

    seen = {
        "the report page outside its fold": outside_fold(posted.url),
        "the English report page outside its fold": outside_fold(
            f"{context.base_url}/en/oglas/{posted.public_id}/"
        ),
        "the home page": web.get(context.base_url + "/").text,
        "the list": web.get(context.base_url + "/oglasi/").text,
        "the map data": web.get(context.base_url + "/oglasi/karta.geojson").text,
        "the share image page": web.get(posted.url + "slika/").text,
    }
    leaks = {where: [x for x in paths if x in text] for where, text in seen.items()}
    leaks = {where: found for where, found in leaks.items() if found}
    assert not leaks, f"The photo's address appears outside the fold: {leaks}"


# --- Emails and endings ----------------------------------------------------------------


@then('the email\'s subject says "{text:Q}" without capitals or an exclamation')
def step_subject(context, text):
    subject = context.last_email.subject
    assert text in subject, f"The subject {subject!r} does not say {text!r}"
    assert "!" not in subject and text.upper() not in subject, subject


@then('the email does not say "{text:Q}"')
def step_email_not(context, text):
    assert text not in context.last_email.text, (
        f"The email should not say {text!r}; it says:\n{context.last_email.text}"
    )


@then('the report page of "{label:Q}" says quietly "{text:Q}"')
def step_quiet_band(context, label, text):
    p = visitor(context).page
    p.goto(report(context, label).url)
    band = p.locator(".status-band")
    expect(band).to_contain_text(text)
    # The green band is the celebration of a pet back home.
    expect(band).not_to_have_class(re.compile(r"status-band-good"))
    assert "!" not in band.inner_text(), band.inner_text()
    # Nor the green of the "home" status chip.
    expect(p.locator(".badge-status")).not_to_have_css("background-color", "rgb(224, 241, 231)")
    expect(p.locator("main")).not_to_contain_text("kod kuće")
    description = p.locator('meta[property="og:description"]').get_attribute("content")
    assert "!" not in description, description
