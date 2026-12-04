"""Steps for the list, its filters, the map and the report page."""

import re

from behave import given, then, when
from playwright.sync_api import expect
from support import ui
from support.places import PLACES
from support.scenario import page, person, split_list


@when("{who:Person} opens the list of reports")
def step_open_list(context, who):
    page(context, who).goto(context.base_url + "/oglasi/")


@when("{who:Person} opens the map")
def step_open_map(context, who):
    p = page(context, who)
    p.goto(context.base_url + "/oglasi/karta/")


@when('{who:Person} chooses "{option:Q}" for "{label:Q}"')
def step_select(context, who, option, label):
    ui.choose_filter(page(context, who), label, option)


@when('{who:Person} chooses "{opt1:Q}" for "{lbl1:Q}" and "{opt2:Q}" for "{lbl2:Q}"')
def step_select_two(context, who, opt1, lbl1, opt2, lbl2):
    p = page(context, who)
    ui.choose_filter(p, lbl1, opt1)
    ui.choose_filter(p, lbl2, opt2)


@then('the type filter is a row of choices "{choices:Q}"')
def step_type_chips(context, choices):
    group = page(context, "he").get_by_role("group", name="Vrsta oglasa", exact=True)
    expect(group).to_be_visible()
    labels = [t.strip() for t in group.locator("label").all_inner_texts()]
    assert labels == split_list(choices), f"The type filter offers {labels}"
    radios = group.get_by_role("radio")
    expect(radios).to_have_count(len(labels))
    tops = {round(box["y"]) for box in (r.bounding_box() for r in radios.all())}
    assert len(tops) == 1, "The type choices do not sit in one row"


@then('the filter "{label:Q}" is folded away under "{summary:Q}"')
def step_filter_folded(context, label, summary):
    p = page(context, "he")
    expect(p.get_by_label(label, exact=True)).to_be_hidden()
    expect(p.locator("summary", has_text=summary)).to_be_visible()


@then('{who:Person} sees the filter "{label:Q}"')
def step_sees_filter(context, who, label):
    expect(page(context, who).get_by_label(label, exact=True)).to_be_visible()


@given("{who:Person} uses a desk-sized browser window")
def step_desk_window(context, who):
    page(context, who).set_viewport_size({"width": 1280, "height": 800})


# The swatches' colours as the browser computes them, and the places' fills.
LEGEND = """() => [...document.querySelectorAll('.map-legend li')].map(li => [
  li.textContent.trim(),
  getComputedStyle(li.querySelector('.legend-swatch')).backgroundColor])"""
FILLS = """() => [...document.querySelectorAll('#reports-map path.leaflet-interactive')].map(p => {
  const probe = document.createElement('span'); probe.style.color = p.getAttribute('fill');
  document.body.appendChild(probe); const c = getComputedStyle(probe).color;
  probe.remove(); return c; })"""


@then('the map\'s legend names "{names:Q}", each in the colour of its places')
def step_legend(context, names):
    p = page(context, "he")
    legend = p.evaluate(LEGEND)
    assert [name for name, _ in legend] == split_list(names), f"The legend says {legend}"
    colours = [colour for _, colour in legend]
    assert len(set(colours)) == len(colours), f"Two legend entries share a colour: {legend}"
    fills = set(p.evaluate(FILLS))
    assert fills and fills <= set(colours), f"Places in {fills}, the legend shows {colours}"


def _shown(p) -> list[str]:
    return ui.card_titles(p)


@then("{who:Person} sees {n:N} reports: {titles}")
def step_sees_n(context, who, n, titles):
    shown = _shown(page(context, who))
    expected = split_list(titles)
    assert len(shown) == n and sorted(shown) == sorted(expected), (
        f"Expected {n} reports {expected}, the page shows {shown}"
    )


@then("{who:Person} sees only these reports: {titles}")
def step_sees_only(context, who, titles):
    p = page(context, who)
    p.wait_for_load_state("domcontentloaded")
    shown = _shown(p)
    expected = split_list(titles)
    assert sorted(shown) == sorted(expected), f"Expected only {expected}, the page shows {shown}"


@given("{who:Person} is standing in {place}")
def step_standing(context, who, place):
    someone = person(context, who)
    lat, lng = PLACES[place]
    someone.browser_context.set_geolocation({"latitude": lat, "longitude": lng})


@when('{who:Person} presses "{text:Q}" and allows his location')
def step_near_me(context, who, text):
    someone = person(context, who)
    someone.browser_context.grant_permissions(["geolocation"], origin=context.base_url)
    p = someone.page
    ui.open_filters(p)
    # The button asks for the location, then sends the filter form.
    ui.click_and_wait(p, p.get_by_role("button", name=text))


@when('{who:Person} opens "{summary:Q}" and taps the middle of the small map, the centre of Zagreb')
def step_tap_small_map(context, who, summary):
    p = page(context, who)
    ui.open_filters(p)
    p.get_by_text(summary).click()
    small_map = p.locator("#near-map")
    expect(small_map).to_be_visible()
    small_map.click()
    expect(p.locator('input[name="lat"]')).not_to_have_value("")


def _map_places(p):
    return p.locator("#reports-map path.leaflet-interactive")


@then("the map shows {n:N} places")
def step_map_places(context, n):
    p = page(context, "he")
    expect(_map_places(p)).to_have_count(n)


@when("{who:Person} taps a place on the map")
def step_tap_place(context, who):
    p = page(context, who)
    _map_places(p).first.click()


@then("a popup offers a link to that report")
def step_popup(context):
    p = page(context, "he")
    link = p.locator(".leaflet-popup-content a")
    expect(link).to_have_attribute("href", re.compile(r"^/oglas/[a-z0-9]+/$"))
    context.popup_href = link.get_attribute("href")


@when("{who:Person} follows the link in the popup")
def step_follow_popup(context, who):
    p = page(context, who)
    ui.click_and_wait(p, p.locator(".leaflet-popup-content a"))


@then("{who:Person} is on a report page")
def step_on_report(context, who):
    p = page(context, who)
    assert p.url.endswith(context.popup_href), f"Expected {context.popup_href}, got {p.url}"
    expect(p.locator(".report-detail")).to_be_visible()


@then('{who:Person} sees the badges "{badges:Q}"')
def step_badges(context, who, badges):
    shown = page(context, who).locator(".report-detail .badges .badge").all_inner_texts()
    assert [b.strip() for b in shown] == split_list(badges), f"The badges are {shown}"


@then('{who:Person} sees the heading "{text:Q}"')
def step_heading(context, who, text):
    expect(page(context, who).get_by_role("heading", level=1)).to_have_text(text)


@then("{who:Person} sees {n:N} photo")
@then("{who:Person} sees {n:N} photos")
def step_photos_count(context, who, n):
    expect(page(context, who).locator(".gallery img")).to_have_count(n)


@then("{who:Person} sees the approximate place drawn as a circle on a map")
def step_circle(context, who):
    p = page(context, who)
    expect(p.locator("#detail-map path.leaflet-interactive")).to_have_count(1)
    expect(p.locator("#detail-map .leaflet-marker-icon")).to_have_count(0)


@then("{who:Person} is offered the form to write to the person who posted it")
def step_offered_contact(context, who):
    p = page(context, who)
    expect(p.get_by_label("Tvoja poruka")).to_be_visible()
    expect(p.get_by_role("button", name="Pošalji poruku")).to_be_visible()


@then('{who:Person} sees the choices "{choices:Q}"')
def step_choices(context, who, choices):
    p = page(context, who)
    for choice in split_list(choices):
        expect(p.get_by_role("link", name=choice)).to_be_visible()


@then('the card of "{title:Q}" says "{text:Q}" instead of a photo')
def step_card_no_photo(context, title, text):
    p = page(context, "he")
    card = p.locator("article.card").filter(has=p.locator(".card-title", has_text=title))
    expect(card).to_have_count(1)
    expect(card.locator(".card-photo")).to_contain_text(text)
    expect(card.locator(".card-photo img")).to_have_count(0)
