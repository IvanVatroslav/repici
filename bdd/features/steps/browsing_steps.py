"""Steps for the list, its filters, the map and the report page."""

import re

from behave import given, then, when
from playwright.sync_api import expect
from support import ui
from support.places import PLACES
from support.scenario import page, person, split_list

DESK_WINDOW = {"width": 1280, "height": 800}
# How far apart the middles of the list's switch and its count may be.
SWITCH_ALIGN_TOLERANCE_PX = 8
# A map dot narrower than this is too small to see and tap.
DOT_MIN_PX = 28
# On a desk the contact form starts under the photos, within this, and the
# heading starts level with the photos, within this.
CONTACT_GAP_MAX_PX = 250
HEADING_GAP_MAX_PX = 60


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
    # Centres, not tops: a chosen chip's thicker border moves its radio by a pixel.
    middles = {
        round(box["y"] + box["height"] / 2) for box in (r.bounding_box() for r in radios.all())
    }
    assert len(middles) == 1, "The type choices do not sit in one row"


@then('the filter "{label:Q}" is folded away under "{summary:Q}"')
def step_filter_folded(context, label, summary):
    p = page(context, "he")
    expect(p.get_by_label(label, exact=True)).to_be_hidden()
    expect(p.locator("summary", has_text=summary)).to_be_visible()


@then('{who:Person} sees the filter "{label:Q}"')
def step_sees_filter(context, who, label):
    expect(page(context, who).get_by_label(label, exact=True)).to_be_visible()


@then("the filters stand in a column left of the first report, side by side with it")
def step_filters_beside(context):
    p = page(context, "he")
    filters = p.locator("#filters").bounding_box()
    first = p.locator(".card").first.bounding_box()
    assert filters["x"] + filters["width"] <= first["x"], f"Filters {filters}, first report {first}"
    overlap = (
        filters["y"] < first["y"] + first["height"]
        and first["y"] < filters["y"] + filters["height"]
    )
    assert overlap, f"The filters {filters} and the first report {first} do not share a row"


@then('the four choices fit on one row and "{count:Q}" shares a row with "{switch:Q}"')
def step_chips_one_row(context, count, switch):
    p = page(context, "he")
    boxes = [chip.bounding_box() for chip in p.locator(".choices-type label").all()]
    middles = {round(box["y"] + box["height"] / 2) for box in boxes}
    assert len(middles) == 1, f"The type choices wrap onto {len(middles)} rows"
    width = p.evaluate("innerWidth")
    right = max(box["x"] + box["width"] for box in boxes)
    assert right <= width, f"The last choice ends at {right}px, past the {width}px screen"
    link = p.get_by_text(switch, exact=True).bounding_box()
    told = p.get_by_text(count, exact=True).bounding_box()
    assert (
        abs(link["y"] + link["height"] / 2 - (told["y"] + told["height"] / 2))
        < SWITCH_ALIGN_TOLERANCE_PX
    ), f"{switch!r} at {link}, {count!r} at {told}"


@when('{who:Person} taps the choice "{option:Q}"')
def step_tap_choice(context, who, option):
    p = page(context, who)
    # No "Primijeni": a tap on a type shows the result.
    with p.expect_navigation(wait_until="domcontentloaded"):
        p.get_by_text(option, exact=True).click()


@then('the chosen choice "{option:Q}" is tinted, not filled')
def step_choice_tinted(context, option):
    label = page(context, "he").locator(".choices-type label", has_text=option)
    expect(label).to_have_css("background-color", ui.TINT)
    expect(label).to_have_css("border-top-color", ACCENT)
    # The same weight as the other chips, so the chosen one does not grow.
    expect(label).to_have_css("font-weight", "600")


@given("{who:Person} uses a desk-sized browser window")
def step_desk_window(context, who):
    page(context, who).set_viewport_size(DESK_WINDOW)


# Each legend entry and each place: its words, its colour and its letter as the browser draws them.
LEGEND = """() => [...document.querySelectorAll('.map-legend li')].map(li => {
  const swatch = li.querySelector('.legend-swatch');
  return [li.textContent.replace(swatch.textContent, '').trim(),
          getComputedStyle(swatch).backgroundColor, swatch.textContent.trim()]; })"""
PLACES_DRAWN = """() => [...document.querySelectorAll('#reports-map .map-dot')].map(dot => {
  const mark = dot.querySelector('span');
  return [dot.getAttribute('title'), getComputedStyle(mark).backgroundColor,
          mark.textContent.trim(), mark.getBoundingClientRect().width]; })"""
# How the headline of a place of each legend entry begins ("Nestala mačka", "Pronađen pas").
HEADLINE_STARTS = {"Nestali": "Nesta", "Pronađeni": "Pronađen", "Viđeni": "Viđen"}


@then('the map\'s legend names "{names:Q}", each in the colour and letter of its places')
def step_legend(context, names):
    p = page(context, "he")
    legend = p.evaluate(LEGEND)
    assert [name for name, _, _ in legend] == split_list(names), f"The legend says {legend}"
    letters = [letter for _, _, letter in legend]
    assert all(letters) and len(set(letters)) == len(letters), (
        f"Each type needs its own letter, not only its own colour: {legend}"
    )
    places = p.evaluate(PLACES_DRAWN)
    for name, colour, letter in legend:
        of_type = [place for place in places if place[0].startswith(HEADLINE_STARTS[name])]
        assert of_type, f"No place of the type {name!r} on the map: {places}"
        for title, place_colour, place_letter, width in of_type:
            assert (place_colour, place_letter) == (colour, letter), (
                f"{title!r} is drawn {place_colour} {place_letter!r}, the legend says {name!r} is "
                f"{colour} {letter!r}"
            )
            assert width >= DOT_MIN_PX, f"{title!r} is a {width}px dot, too small to see and tap"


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
    ui.reveal(p, p.get_by_role("button", name=text, include_hidden=True))
    # The button asks for the location, then sends the filter form.
    ui.click_and_wait(p, p.get_by_role("button", name=text))


@when('{who:Person} opens "{summary:Q}" and taps the middle of the small map, the centre of Zagreb')
def step_tap_small_map(context, who, summary):
    p = page(context, who)
    ui.reveal(p, p.get_by_text(summary)).click()
    small_map = p.locator("#near-map")
    expect(small_map).to_be_visible()
    small_map.click()
    expect(p.locator('input[name="lat"]')).not_to_have_value("")


def _map_places(p):
    return p.locator("#reports-map .map-dot")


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


@when("{who:Person} opens a place on the map with the keyboard")
def step_open_place_keyboard(context, who):
    p = page(context, who)
    dot = _map_places(p).first
    dot.evaluate("el => { el.dataset.bddOpened = 'yes'; }")
    dot.focus()
    p.keyboard.press("Enter")


@then("the keyboard focus is on the link in the popup")
def step_focus_in_popup(context):
    expect(page(context, "he").locator(".leaflet-popup-content a")).to_be_focused()


@then("the popup is closed and the keyboard focus is back on that place")
def step_popup_closed(context):
    p = page(context, "he")
    expect(p.locator(".leaflet-popup")).to_have_count(0)
    expect(p.locator("#reports-map [data-bdd-opened]")).to_be_focused()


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


HEADING_COLOUR = "rgb(35, 19, 92)"
ACCENT = "rgb(91, 42, 165)"


@then("{who:Person} sees no badges")
def step_no_badges(context, who):
    shown = page(context, who).locator(".report-detail .badges .badge").all_inner_texts()
    assert not shown, f"The heading already says it all, yet the badges are {shown}"


@then("the report page says how long ago first, in the colour of headings")
def step_when_relative(context):
    when = page(context, "he").locator(".detail-when time")
    expect(when).to_have_text(re.compile(r"^prije \d+\s\w+\s+\d+\. \d+\. u \d\d:\d\d\s*$"))
    colour = when.evaluate("el => getComputedStyle(el).color")
    assert colour == HEADING_COLOUR, f"When it happened is in {colour}, not the heading colour"


@then('the place "{place:Q}" under the heading is a link to the map on the page')
def step_place_link(context, place):
    p = page(context, "he")
    link = p.locator(".detail-head").get_by_role("link", name=place)
    expect(link).to_be_visible()
    colour = link.evaluate("el => getComputedStyle(el).color")
    assert colour == HEADING_COLOUR, f"The place is drawn in {colour}, not the heading colour"
    link.click()
    expect(p.locator("#detail-map")).to_be_in_viewport()


@then("the latest reports on the home page are, in this order: {titles}")
def step_home_order(context, titles):
    shown = ui.card_titles(page(context, "Marko"))
    assert shown == split_list(titles), f"The home page shows {shown}"


REPORT_PARTS = {
    "the photos": ".gallery",
    "the heading": "h1",
    "what to do": ".next-step",
    "the facts": ".facts",
    "the description": ".description",
    "the map": "#detail-map",
    "the contact form": "#contact",
    "sharing": "section.spread",
    "the flag link": ".flag-link",
}


@then("from top to bottom the report page shows {parts}")
def step_report_order(context, parts):
    p = page(context, "he")
    names = [n.strip() for n in parts.replace(" and ", ", ").split(",")]
    tops = [p.locator(REPORT_PARTS[name]).bounding_box()["y"] for name in names]
    pairs = zip(names, names[1:], tops, tops[1:], strict=False)
    wrong = [f"{a} is below {b}" for a, b, y1, y2 in pairs if y1 > y2]
    assert not wrong, f"Out of order: {wrong}"


@then("the photo fills the width of the phone and is not a link to the bare file")
def step_photo_strip(context):
    p = page(context, "he")
    width = p.viewport_size["width"]
    box = p.locator(".gallery img").first.bounding_box()
    assert abs(box["width"] - width) <= 1, f"The photo is {box['width']} px wide, the phone {width}"
    expect(p.locator(".gallery a")).to_have_count(0)


@then("the whole photo is shown, not cropped to its frame")
def step_photo_whole(context):
    expect(page(context, "he").locator(".gallery img").first).to_have_css("object-fit", "contain")


@then(
    "the photos and, under them, the contact form are left of the heading, the facts, "
    "the map and sharing"
)
def step_desk_columns(context):
    p = page(context, "he")
    box = {part: p.locator(selector).bounding_box() for part, selector in REPORT_PARTS.items()}
    left = [box["the photos"], box["the contact form"]]
    right = [box[n] for n in ("the heading", "the facts", "the map", "sharing")]
    edge = max(b["x"] + b["width"] for b in left)
    assert all(b["x"] >= edge for b in right), f"The right column overlaps the left: {box}"
    photos_end = box["the photos"]["y"] + box["the photos"]["height"]
    gap = box["the contact form"]["y"] - photos_end
    assert 0 <= gap < CONTACT_GAP_MAX_PX, f"The contact form starts {gap:.0f} px below the photos"
    top_gap = abs(box["the heading"]["y"] - box["the photos"]["y"])
    assert top_gap < HEADING_GAP_MAX_PX, "The heading is not at the top"
