"""Steps for the vets and shelters: the administration, the emergency page,
the page with the filters and the map."""

import re
from datetime import datetime, timedelta

from behave import given, then, when
from playwright.sync_api import expect
from support import admin, curated, ui, web
from support.people import PHONE
from support.scenario import page, person, split_list

# --- Staff ------------------------------------------------------------------------


def _moderator_page(context):
    """The moderator's browser, signed in to the administration."""
    p = page(context, "the moderator")
    if not getattr(context, "moderator_signed_in", False):
        admin.sign_in(p, context.base_url, context.cfg.admin_user, context.cfg.admin_password)
        context.moderator_signed_in = True
    return p


def _remember(context, place: curated.Place) -> curated.Place:
    context.places = {**getattr(context, "places", {}), place.name: place}
    return place


def _next_index(context) -> int:
    return len(getattr(context, "places", {})) + 1


def _days_ago(text: str) -> int:
    return 0 if text == "today" else int(text.split()[0])


def _from_row(context, row) -> curated.Place:
    fields = {}
    if "kind" in row.headings:
        fields["kind"] = row["kind"]
    if "hours" in row.headings:
        fields["hours"] = row["hours"]
    if "checked" in row.headings:
        fields["checked_days_ago"] = _days_ago(row["checked"])
    if "published" in row.headings:
        fields["is_published"] = row["published"] == "yes"
    if "address" in row.headings:
        fields["address"] = row["address"]
    if "note" in row.headings:
        fields["hours_note"] = row["note"]
    return curated.numbered(_next_index(context), row["name"], **fields)


@given("the moderator has added these places:")
def step_places_added(context):
    p = _moderator_page(context)
    for row in context.table:
        place = _from_row(context, row)
        curated.add(p, context.base_url, place)
        _remember(context, place)


@when('he adds the vet "{name:Q}", open round the clock, in the administration')
def step_add_vet(context, name):
    context.moderator_signed_in = True  # the step before this one signed in
    place = curated.numbered(_next_index(context), name)
    curated.add(page(context, "the moderator"), context.base_url, place)
    _remember(context, place)


@when('he tries to add the vet "{name:Q}" with the phone number "{phone:Q}"')
def step_add_bad_phone(context, name, phone):
    p = page(context, "the moderator")
    curated.fill_form(p, context.base_url, curated.numbered(1, name, phone=phone))
    curated.save(p)


@when('he tries to add the vet "{name:Q}" with hours from "{opens:Q}" to "{closes:Q}"')
def step_add_bad_hours(context, name, opens, closes):
    p = page(context, "the moderator")
    curated.fill_form(p, context.base_url, curated.numbered(1, name, hours="none"))
    p.locator('[name="hours-0-weekday"]').select_option(value="0")
    p.locator('[name="hours-0-opens"]').fill(opens)
    p.locator('[name="hours-0-closes"]').fill(closes)
    curated.save(p)


@when('he tries to add the vet "{name:Q}" checked tomorrow')
def step_add_future_check(context, name):
    p = page(context, "the moderator")
    curated.fill_form(p, context.base_url, curated.numbered(1, name, checked_days_ago=-1))
    curated.save(p)


@when("the moderator opens the list of places in the administration")
def step_admin_places(context):
    _moderator_page(context).goto(context.base_url + curated.ADMIN_LIST_PATH)


def _admin_row(context, name: str):
    row = page(context, "the moderator").locator("#result_list tbody tr").filter(has_text=name)
    expect(row).to_have_count(1)
    return row


@then('the administration\'s list of places has "{name:Q}"')
def step_admin_has(context, name):
    page(context, "the moderator").goto(context.base_url + curated.ADMIN_LIST_PATH)
    _admin_row(context, name)


@then('the row of "{name:Q}" says "{text:Q}"')
def step_admin_row_says(context, name, text):
    expect(_admin_row(context, name)).to_contain_text(text)


@then('the row of "{first:Q}" comes before the row of "{second:Q}"')
def step_admin_row_order(context, first, second):
    rows = page(context, "the moderator").locator("#result_list tbody tr").all_inner_texts()
    order = [next(i for i, text in enumerate(rows) if name in text) for name in (first, second)]
    assert order[0] < order[1], f"The rows are in this order: {rows}"


# --- Drafts loaded from a file (load_places) --------------------------------------


@given("these draft places are loaded from a file:")
def step_drafts_loaded(context):
    drafts = []
    for row in context.table:
        has_point = "point" not in row.headings or row["point"] == "yes"
        place = curated.draft(_next_index(context), row["name"], has_point=has_point)
        drafts.append(_remember(context, place))
    context.draft_file = drafts
    curated.load_drafts(context.cfg.manage, drafts)


def _load(context, places: list[curated.Place]) -> None:
    for place in places:
        _remember(context, place)
    context.draft_file = [*getattr(context, "draft_file", []), *places]
    curated.load_drafts(context.cfg.manage, places)


@given("these register places are loaded from a file:")
def step_register_drafts_loaded(context):
    # As convert_vet_registers writes them (places/data/register-drafts.json).
    places = []
    for row in context.table:
        has_point = "point" not in row.headings or row["point"] == "yes"
        by_label = {label: code for code, label in curated.COUNTY_LABEL.items()}
        county = by_label[row["county"]] if "county" in row.headings else ""
        index = _next_index(context) + len(places)
        place = curated.register_draft(index, row["name"], has_point=has_point, county=county)
        places.append(place)
    _load(context, places)


@given(
    'the draft place "{name:Q}", read on its website and also found in the register,'
    " is loaded from a file"
)
def step_draft_also_in_register(context, name):
    _load(context, [curated.also_in_register(curated.draft(_next_index(context), name))])


@when('the same file is loaded again with one more draft "{name:Q}"')
def step_drafts_loaded_again(context, name):
    extra = _remember(context, curated.draft(_next_index(context), name))
    context.draft_file = [*context.draft_file, extra]
    curated.load_drafts(context.cfg.manage, context.draft_file)


@when('the moderator opens "{name:Q}" in the administration')
def step_open_in_admin(context, name):
    curated.open_in_admin(_moderator_page(context), context.base_url, name)


@when('the moderator changes the address of "{name:Q}" to "{address:Q}"')
def step_change_address(context, name, address):
    p = _moderator_page(context)
    curated.open_in_admin(p, context.base_url, name)
    curated.fill(p, "Adresa", address)
    curated.save(p)
    expect(p.locator(".messagelist .success")).to_contain_text(name)


@when('the moderator publishes "{name:Q}" without a phone call')
def step_publish_unchecked(context, name):
    p = _moderator_page(context)
    curated.open_in_admin(p, context.base_url, name)
    curated.tick_published(p)
    curated.save(p)


@when('the moderator publishes "{name:Q}" with today\'s phone check by "{who:Q}"')
def step_publish_checked(context, name, who):
    p = _moderator_page(context)
    curated.open_in_admin(p, context.base_url, name)
    curated.fill_phone_check(p, who)
    context.places[name].checked_by = who
    curated.save(p)


@when('he enters the point of "{name:Q}" and saves')
def step_enter_point(context, name):
    p = page(context, "the moderator")
    curated.fill_point(p, context.places[name])
    curated.save(p)


@then('the administration has saved "{name:Q}" as published')
def step_saved_published(context, name):
    p = page(context, "the moderator")
    try:
        expect(p.locator(".messagelist .success")).to_contain_text(name)
    except AssertionError as exc:
        errors = p.locator(".errornote, .errorlist").all_inner_texts()
        raise AssertionError(f"{name!r} was not saved: {errors}") from exc
    context.places[name].is_published = True


@given('the moderator has published "{name:Q}" with today\'s phone check by "{who:Q}"')
def step_has_published(context, name, who):
    step_publish_checked(context, name, who)
    step_saved_published(context, name)


@given('the moderator has published "{name:Q}" without a phone call')
def step_has_published_unchecked(context, name):
    step_publish_unchecked(context, name)
    step_saved_published(context, name)


@then("no place says it was checked by phone")
def step_none_phoned(context):
    text = ui.visible_text(page(context, "he"))
    assert "Provjereno telefonom" not in text, "A place nobody phoned says it was checked by phone"


@then("no place says it was read on its own website")
def step_none_from_website(context):
    text = ui.visible_text(page(context, "he"))
    assert "Prema njihovoj stranici" not in text, "A register place claims its website was read"


@then("no place says it comes from the register")
def step_none_from_register(context):
    text = ui.visible_text(page(context, "he"))
    assert "Prema Upisniku" not in text, "A place read on its website claims the register"


def _register_credit(context):
    return page(context, "he").locator(".places-credit")


@then("the page credits the register, with a link to its dataset")
def step_credits_register(context):
    credit = _register_credit(context)
    expect(credit).to_have_count(1)
    expect(credit).to_contain_text("Ministarstva poljoprivrede, šumarstva i ribarstva")
    expect(credit).to_contain_text("Otvorenom dozvolom")
    expect(credit).to_contain_text("Nazivi i adrese prikazani su kako ih je upisnik zapisao.")
    # How old the data is: the files' own versions and the day of the download.
    expect(credit).to_contain_text(
        "Datoteke upisnika nose datume 25. 2. 2026. i 26. 2. 2026., a preuzete su 6. 12. 2026."
    )
    link = credit.get_by_role("link", name="Veterinarstvo", exact=True)
    expect(link).to_have_attribute("href", curated.REGISTER_DATASET_URL)


@then("the page does not credit the register")
def step_no_register_credit(context):
    expect(page(context, "he").locator("main")).to_have_count(1)
    expect(_register_credit(context)).to_have_count(0)


@when('the moderator runs "{action:Q}" on every place in the administration\'s list')
def step_action_on_every_place(context, action):
    p = _moderator_page(context)
    p.goto(context.base_url + curated.ADMIN_LIST_PATH)
    admin.run_action_on_all(p, action)


@then('the administration says "{text:Q}"')
def step_admin_says(context, text):
    messages = page(context, "the moderator").locator(".messagelist li")
    expect(messages.filter(has_text=text)).to_have_count(1)


@when('the moderator filters the places in the administration by "{title:Q}": "{choice:Q}"')
def step_filter_places(context, title, choice):
    p = _moderator_page(context)
    p.goto(context.base_url + curated.ADMIN_LIST_PATH)
    flt = p.locator(f'#changelist-filter details[data-filter-title="{title}"]')
    ui.click_and_wait(p, flt.get_by_role("link", name=choice, exact=True))


@then("the administration lists only these places: {names}")
def step_admin_lists_only(context, names):
    p = page(context, "the moderator")
    expect(p.locator("#changelist-filter")).to_have_count(1)
    links = p.locator("#result_list tbody tr th a").all_inner_texts()
    shown = sorted(text.strip() for text in links)
    assert shown == sorted(split_list(names)), f"The administration lists {shown}"


# Split, inside Croatia and far from Zagreb, and Vienna, outside it.
SPLIT = (43.508, 16.44)
VIENNA = (48.2082, 16.3738)


@when('he tries to add the vet "{name:Q}", published with neither a phone check nor sources')
def step_add_unchecked(context, name):
    p = page(context, "the moderator")
    place = curated.numbered(1, name, checked_days_ago=None, checked_by="")
    curated.fill_form(p, context.base_url, place)
    curated.save(p)


@when('he tries to add the vet "{name:Q}" with the day of a call but not who called')
def step_add_half_check(context, name):
    p = page(context, "the moderator")
    place = curated.numbered(1, name, checked_by="", is_published=False)
    curated.fill_form(p, context.base_url, place)
    curated.save(p)


@when('he adds the vet "{name:Q}" in Split, open round the clock, in the administration')
def step_add_split(context, name):
    context.moderator_signed_in = True  # the step before this one signed in
    place = curated.numbered(
        _next_index(context),
        name,
        latitude=SPLIT[0],
        longitude=SPLIT[1],
        county="splitsko-dalmatinska",
    )
    curated.add(page(context, "the moderator"), context.base_url, place)
    _remember(context, place)


@when('he tries to add the vet "{name:Q}" in Vienna')
def step_add_vienna(context, name):
    p = page(context, "the moderator")
    place = curated.numbered(1, name, latitude=VIENNA[0], longitude=VIENNA[1])
    curated.fill_form(p, context.base_url, place)
    curated.save(p)


@then('he is told "{text:Q}" at the field "{label:Q}"')
def step_told_at_field(context, text, label):
    shown = curated.field_error(page(context, "the moderator"), label)
    assert text in shown, f"The field {label!r} says {shown!r}, not {text!r}"


@then("the administration's list of places has exactly these places: {names}")
def step_admin_has_exactly(context, names):
    p = _moderator_page(context)
    p.goto(context.base_url + curated.ADMIN_LIST_PATH)
    links = p.locator("#result_list tbody tr th a").all_inner_texts()
    shown = sorted(text.strip() for text in links)
    assert shown == sorted(split_list(names)), f"The administration lists {shown}"


@then('the administration has "{address:Q}" as the address of "{name:Q}"')
def step_admin_address(context, address, name):
    p = _moderator_page(context)
    curated.open_in_admin(p, context.base_url, name)
    shown = curated.field_value(p, "Adresa")
    assert shown == address, f"The address of {name!r} is {shown!r}"


def _assert_new_tab_without_referrer(link) -> None:
    expect(link).to_have_attribute("target", "_blank")
    rel = set((link.get_attribute("rel") or "").split())
    assert {"noopener", "noreferrer"} <= rel, f"The link's rel is {rel}"


@then('the page links each source of "{name:Q}", to open in a new tab without a referrer')
def step_admin_source_links(context, name):
    p = page(context, "the moderator")
    for source in context.places[name].sources:
        link = p.get_by_role("link", name=source, exact=True)
        expect(link).to_have_attribute("href", source)
        _assert_new_tab_without_referrer(link)


@then('the page shows the day the sources of "{name:Q}" were read and what they say')
def step_admin_source_note(context, name):
    text = ui.visible_text(page(context, "the moderator"))
    # Django's Croatian date format for the day curated.SOURCES_READ_ON.
    for expected in ("30. studenoga 2026.", context.places[name].source_note):
        assert expected in text, f"The page does not show {expected!r}"


@then('the page links the point of "{name:Q}" on OpenStreetMap, to open in a new tab')
def step_admin_point_link(context, name):
    place = context.places[name]
    lat, lng = f"{place.latitude:.6f}", f"{place.longitude:.6f}"
    link = page(context, "the moderator").get_by_role(
        "link", name="Otvori spremljenu točku na openstreetmap.org", exact=True
    )
    expect(link).to_have_attribute(
        "href", f"https://www.openstreetmap.org/?mlat={lat}&mlon={lng}#map=18/{lat}/{lng}"
    )
    _assert_new_tab_without_referrer(link)


# --- Opening the pages ------------------------------------------------------------


@given("{who:Person}'s browser has JavaScript switched off")
def step_no_javascript(context, who):
    someone = person(context, who)
    context.cast.new_browser(someone, viewport=PHONE, javascript=False)


@when("{who:Person} opens the emergency page")
def step_open_emergency(context, who):
    page(context, who).goto(context.base_url + curated.EMERGENCY_PATH)


@when("{who:Person} opens the page of vets and shelters")
def step_open_places(context, who):
    page(context, who).goto(context.base_url + curated.LIST_PATH)


# --- What a place shows -----------------------------------------------------------


def _card(context, name: str):
    return curated.card(page(context, "he"), name)


@then("{who:Person} sees only these places: {names}")
def step_only_places(context, who, names):
    shown = curated.names(page(context, who))
    assert sorted(shown) == sorted(split_list(names)), f"The page lists the places {shown}"


@then("the places are in this order: {names}")
def step_places_order(context, names):
    shown = curated.names(page(context, "he"))
    assert shown == split_list(names), f"The page lists the places in this order: {shown}"


@then('the place "{name:Q}" shows "{text:Q}"')
def step_place_shows(context, name, text):
    expect(_card(context, name)).to_contain_text(text)


@then('the place "{name:Q}" says it is open now, until the time its hours end')
def step_place_open_until(context, name):
    closes = context.places[name].entered_hours[1]
    expect(_card(context, name).locator(".place-state")).to_have_text(
        f"Prema našim podacima: otvoreno sada (do {closes})"
    )


@then("no place says it is open")
def step_none_open(context):
    text = ui.visible_text(page(context, "he")).lower()
    assert "otvoreno sada" not in text, "A place is shown as open"


@then("no place says it is closed")
def step_none_closed(context):
    # The places themselves: the page's own line "Otvoreno i zatvoreno
    # računamo za ..." names both words for every page.
    places = curated.cards(page(context, "he"))
    expect(places.first).to_be_visible()
    texts = [text.lower() for text in places.all_inner_texts()]
    assert not any("zatvoreno" in text for text in texts), f"A place is shown as closed: {texts}"


@then('the place "{name:Q}" is marked "{chip:Q}"')
def step_place_marked(context, name, chip):
    expect(_card(context, name).locator(".chip", has_text=chip)).to_have_count(1)


@then('the place "{name:Q}" is not marked "{chip:Q}"')
def step_place_not_marked(context, name, chip):
    card = _card(context, name)
    expect(card.locator(".chip", has_text=chip)).to_have_count(0)
    assert chip not in card.inner_text(), f"The place {name!r} still says {chip!r}"


def _croatian_date(moment: datetime) -> str:
    return f"{moment.day}. {moment.month}. {moment.year}."


@then('the place "{name:Q}" says it was checked by phone {days:N} days ago')
def step_place_checked(context, name, days):
    day = curated.zagreb_now() - timedelta(days=days)
    expect(_card(context, name)).to_contain_text(f"Provjereno telefonom: {_croatian_date(day)}")


@then("the page says what time its state is from")
def step_snapshot_time(context):
    text = ui.visible_text(page(context, "he"))
    found = re.search(r"Otvoreno i zatvoreno računamo za (\d\d):(\d\d)", text)
    assert found, f"The page does not say what time its state is from: {text[:600]}"
    now = curated.zagreb_now()
    shown = now.replace(hour=int(found[1]), minute=int(found[2]), second=0, microsecond=0)
    # A page loaded just before midnight may be read just after it.
    minutes = min(abs((now - shown + timedelta(days=d)).total_seconds()) for d in (-1, 0, 1)) / 60
    assert minutes <= 2, f"The page says {found[0]}, the time in Zagreb is {now:%H:%M}"


@then('the place "{name:Q}" has the button "{label:Q}" that dials "{href:Q}"')
def step_call_button(context, name, label, href):
    button = _card(context, name).get_by_role("link", name=label, exact=True)
    expect(button).to_have_attribute("href", href)
    expect(button).to_be_visible()


@then('the place "{name:Q}" has the link "{label:Q}" to Google\'s directions for its coordinates')
def step_directions(context, name, label):
    place = context.places[name]
    link = _card(context, name).get_by_role("link", name=label, exact=True)
    expect(link).to_have_attribute(
        "href",
        f"https://www.google.com/maps/dir/?api=1&destination={place.latitude},{place.longitude}",
    )
    assert "noopener" in (link.get_attribute("rel") or ""), "The link lacks rel=noopener"


@then("his browser has asked no other site for anything")
def step_no_outside(context):
    asked = person(context, "he").outside_requests
    assert not asked, f"The browser asked other sites for: {asked}"


# --- The map ----------------------------------------------------------------------

SQUARES = "#places-map .place-pin"
# How round a mark is, as the browser draws it: "50%" is a circle.
ROUNDNESS = "el => getComputedStyle(el).borderTopLeftRadius"
# Whether a mark is filled with the colour of its border.
IS_FILLED = """el => { const s = getComputedStyle(el);
  return s.backgroundColor === s.borderTopColor; }"""


@then("the map of places shows {n:N} square")
@then("the map of places shows {n:N} squares")
def step_squares(context, n):
    expect(page(context, "he").locator(SQUARES)).to_have_count(n)


@then("{filled:N} square is filled and {outlined:N} is only outlined")
def step_filled_squares(context, filled, outlined):
    p = page(context, "he")
    states = [square.evaluate(IS_FILLED) for square in p.locator(SQUARES).all()]
    assert (states.count(True), states.count(False)) == (filled, outlined), (
        f"Filled or not, the squares are: {states}"
    )
    for square in p.locator(SQUARES).all():
        assert square.evaluate(ROUNDNESS) != "50%", "A place is drawn round, like a report"


@then('the legend of the map of places names "{names:Q}" with square marks like the places')
def step_places_legend(context, names):
    p = page(context, "he")
    items = p.locator("#places-map-block .map-legend li")
    labels = [text.strip() for text in items.all_inner_texts()]
    assert labels == split_list(names), f"The legend says {labels}"
    marks = items.locator(".legend-swatch")
    roundness = {mark.evaluate(ROUNDNESS) for mark in marks.all()}
    squares = {square.evaluate(ROUNDNESS) for square in p.locator(SQUARES).all()}
    assert roundness == squares and "50%" not in roundness, (
        f"The legend's marks have corners {roundness}, the places {squares}"
    )
    filled = [mark.evaluate(IS_FILLED) for mark in marks.all()]
    assert filled == [True, False], f"Filled or not, the legend's marks are: {filled}"


@when("{who:Person} taps the filled square")
def step_tap_filled(context, who):
    page(context, who).locator("#places-map .place-pin-open").first.click()


@then('a popup names "{name:Q}" with a link that dials "{href:Q}"')
def step_place_popup(context, name, href):
    popup = page(context, "he").locator(".leaflet-popup-content")
    expect(popup).to_contain_text(name)
    expect(popup.locator('a[href^="tel:"]')).to_have_attribute("href", href)
    expect(popup.get_by_role("link", name="Upute")).to_have_attribute(
        "href", re.compile(r"^https://www\.google\.com/maps/dir/\?api=1&destination=")
    )


@then("the places of reports are round, with round marks in the legend")
def step_reports_round(context):
    p = page(context, "he")
    # Reports are drawn as round dots, never with the places' squares.
    expect(p.locator("#reports-map .map-dot")).not_to_have_count(0)
    expect(p.locator(".place-pin")).to_have_count(0)
    marks = p.locator(".map-legend .legend-swatch").all()
    roundness = {mark.evaluate(ROUNDNESS) for mark in marks}
    assert roundness == {"50%"}, f"The reports legend's marks have corners {roundness}"


@then('he sees no map, and is told "{text:Q}"')
def step_no_map(context, text):
    p = page(context, "he")
    expect(p.locator("#places-map")).to_be_hidden()
    assert text in ui.visible_text(p), f"The page does not say {text!r}"


def _map_data_names(url: str) -> list[str]:
    response = web.get(url)
    assert response.status == 200, f"{url} answered {response.status}"
    return [feature["properties"]["name"] for feature in response.json()["features"]]


@then("the map data of vets and shelters has only these places: {names}")
def step_map_data(context, names):
    shown = _map_data_names(context.base_url + curated.GEOJSON_PATH)
    assert sorted(shown) == sorted(split_list(names)), f"The map data has {shown}"


@then("the map data of vets and shelters, filtered the same way, has only these places: {names}")
def step_map_data_filtered(context, names):
    query = page(context, "he").url.partition("?")[2]
    assert query, "The page's address carries no filters"
    shown = _map_data_names(f"{context.base_url}{curated.GEOJSON_PATH}?{query}")
    assert sorted(shown) == sorted(split_list(names)), f"The filtered map data has {shown}"


# --- Links to the emergency page --------------------------------------------------


def _emergency_links(scope):
    return scope.locator(f'a[href="{curated.EMERGENCY_PATH}"]')


@then('the page\'s main part links "{text:Q}" to the emergency page')
def step_main_links(context, text):
    link = _emergency_links(page(context, "he").locator("main")).filter(has_text=text)
    expect(link).to_have_count(1)
    expect(link).to_be_visible()


@then(
    'the line right under the three buttons says "{question:Q}" '
    'and links "{text:Q}" to the emergency page'
)
def step_hero_line_links(context, question, text):
    p = page(context, "he")
    line = p.locator(".hero .entry-choices + p")
    # The first-aid link may follow (firstaid.feature); the emergency one comes first.
    expect(line).to_have_text(re.compile(rf"^{re.escape(question)} {re.escape(text)}( · .+)?$"))
    expect(_emergency_links(line).filter(has_text=text)).to_have_count(1)


@then('the footer links "{text:Q}" to the emergency page')
def step_footer_links(context, text):
    link = _emergency_links(page(context, "he").locator("footer")).filter(has_text=text)
    expect(link).to_have_count(1)


@then("the header has no link to the emergency page")
def step_header_no_link(context):
    expect(_emergency_links(page(context, "he").locator("header"))).to_have_count(0)


@then('the box "{title:Q}" links "{text:Q}" to the emergency page')
def step_box_links(context, title, text):
    p = page(context, "she")
    box = p.locator("section.next-step").filter(has=p.get_by_role("heading", name=title))
    expect(box).to_have_count(1)
    link = _emergency_links(box).filter(has_text=text)
    expect(link.first).to_be_visible()
    ui.click_and_wait(p, link.first)
    expect(p.get_by_role("heading", level=1)).to_have_text(curated.EMERGENCY_TITLE)


@then("the emergency page, the page of vets and shelters and their map data do not exist")
def step_pages_missing(context):
    for path in (curated.EMERGENCY_PATH, curated.LIST_PATH, curated.GEOJSON_PATH):
        response = web.get(context.base_url + path)
        assert response.status == 404, f"{path} answered {response.status}, not 404"
    sitemap = web.get(context.base_url + "/sitemap.xml").text
    assert curated.EMERGENCY_PATH not in sitemap, "The sitemap still lists the emergency page"


# --- The instance where the pages are switched off (bdd/run.py) -------------------


def _off_url(context) -> str:
    off = context.cfg.short_expiry_url
    assert off, "This needs the second app instance (BDD_SHORT_EXPIRY_URL)"
    return off


@then(
    "the emergency page, the page of vets and shelters and their map data do not exist "
    "where they are switched off"
)
def step_pages_off(context):
    for path in (curated.EMERGENCY_PATH, curated.LIST_PATH, curated.GEOJSON_PATH):
        on = web.get(context.base_url + path)
        assert on.status == 200, f"{path} answered {on.status} where the pages are on"
        off = web.get(_off_url(context) + path)
        assert off.status == 404, f"{path} answered {off.status} where the pages are off"
        for place in context.places.values():
            assert place.name not in off.text, f"{path} names {place.name} though switched off"


@when("{who:Person} opens the home page where the pages are switched off")
def step_home_off(context, who):
    page(context, who).goto(_off_url(context) + "/")


@when("{who:Person} opens her report page where the pages are switched off")
@when("{who:Person} opens his report page where the pages are switched off")
def step_report_off(context, who):
    someone = person(context, who)
    own = context.reports_by_poster[someone.name]
    someone.page.goto(f"{_off_url(context)}/oglas/{own.public_id}/")


@then("{who:Person} sees no link to the emergency page")
def step_no_link(context, who):
    p = page(context, who)
    expect(_emergency_links(p)).to_have_count(0)
    text = ui.visible_text(p)
    for words in (curated.EMERGENCY_TITLE, curated.LIST_TITLE):
        assert words not in text, f"{p.url} still says {words!r}"
