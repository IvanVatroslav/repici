"""Steps for the vets and shelters: the administration, the emergency page,
the page with the filters and the map."""

import re
from datetime import datetime, timedelta
from http import HTTPStatus

from behave import given, then, when
from playwright.sync_api import expect
from support import admin, curated, ui, web
from support.people import PHONE
from support.scenario import page, person, split_list

# How much of the page a failed check shows, and how many problems it lists.
SHOWN_TEXT_CHARS = 600
SHOWN_PROBLEMS = 8
SECONDS_PER_MINUTE = 60
# How far the page's "computed at" time may be from the time in Zagreb.
SNAPSHOT_TOLERANCE_MINUTES = 2
# The screen the action rows are measured on: the sweep's first width, tall
# enough for the rows.
ACTION_ROW_SCREEN = {"width": 320, "height": 800}
# "on a phone 375 and 320 px wide and 667 px tall"
SMALL_PHONE_WIDTHS = (375, 320)
SMALL_PHONE_HEIGHT = 667
# "every county's whole row, at least 48 px tall"
ROW_TARGET_MIN_PX = 48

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
    if "county" in row.headings:
        by_label = {label: code for code, label in curated.COUNTY_LABEL.items()}
        fields["county"] = by_label[row["county"]]
    if "away" in row.headings:
        # "4 km": that far due south of where the visitor's browser says he is.
        latitude, longitude = curated.south_of_here(float(row["away"].removesuffix(" km")))
        fields.update(latitude=latitude, longitude=longitude)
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
    # The first-aid pages hold it hidden until the vet tile shows a register place.
    seen = _register_credit(context).evaluate_all(
        "els => els.filter(el => el.checkVisibility()).length"
    )
    assert not seen, "The page credits the register"


@then("the page ends with the register's credit, outside the vet tile")
def step_credit_ends_page(context):
    p = page(context, "he")
    credit = _register_credit(context)
    expect(credit).to_be_visible()
    expect(credit).to_contain_text("Otvorenom dozvolom")
    expect(p.locator("main .aid-vet-first .places-credit")).to_have_count(0)
    last = p.locator("main > .wrap > *:visible").last
    expect(last.locator(".places-credit")).to_have_count(1)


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


def _county_link(p, county: str):
    return p.locator(".county-links").get_by_role("link", name=county, exact=True)


@when('{who:Person} picks the county "{county:Q}"')
def step_pick_county(context, who, county):
    p = page(context, who)
    ui.click_and_wait(p, _county_link(p, county))


@when('{who:Person} opens the emergency page and chooses "{county:Q}"')
def step_open_emergency_county(context, who, county):
    p = page(context, who)
    p.goto(context.base_url + curated.EMERGENCY_PATH)
    ui.click_and_wait(p, _county_link(p, county))


@then("the emergency page offers only these counties: {items}")
@then("the page offers only these counties: {items}")
def step_counties_offered(context, items):
    rows = page(context, "he").locator(".county-links li")
    shown = [" ".join(text.split()) for text in rows.all_inner_texts()]
    expected = [item.replace(" (", " ").removesuffix(")") for item in split_list(items)]
    assert shown == expected, f"The page offers the counties {shown}"


@then('the vets listed are headed "{name:Q}"')
def step_county_heading(context, name):
    expect(page(context, "he").locator("h2.county-title")).to_have_text(name)


@when("{who:Person} opens the page of vets and shelters")
def step_open_places(context, who):
    page(context, who).goto(context.base_url + curated.LIST_PATH)


@when('{who:Person} opens the page of vets and shelters and chooses "{county:Q}"')
def step_open_places_county(context, who, county):
    p = page(context, who)
    p.goto(context.base_url + curated.LIST_PATH)
    ui.click_and_wait(p, _county_link(p, county))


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


@then("the page does not say what time its state is from")
def step_no_snapshot_time(context):
    p = page(context, "he")
    expect(curated.cards(p).first).to_be_visible()
    text = ui.visible_text(p)
    assert "Otvoreno i zatvoreno računamo za" not in text, (
        "The page says what time its state is from"
    )


@then("the page says what time its state is from")
def step_snapshot_time(context):
    text = ui.visible_text(page(context, "he"))
    found = re.search(r"Otvoreno i zatvoreno računamo za (\d\d):(\d\d)", text)
    assert found, f"The page does not say what time its state is from: {text[:SHOWN_TEXT_CHARS]}"
    now = curated.zagreb_now()
    hour, minute = (int(group) for group in found.groups())
    shown = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    # A page loaded just before midnight may be read just after it.
    minutes = (
        min(abs((now - shown + timedelta(days=d)).total_seconds()) for d in (-1, 0, 1))
        / SECONDS_PER_MINUTE
    )
    assert minutes <= SNAPSHOT_TOLERANCE_MINUTES, (
        f"The page says {found[0]}, the time in Zagreb is {now:%H:%M}"
    )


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
    assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
    return [feature["properties"]["name"] for feature in response.json()["features"]]


@then("the map data of vets and shelters has only these places: {names}")
def step_map_data(context, names):
    shown = _map_data_names(context.base_url + curated.GEOJSON_PATH)
    assert sorted(shown) == sorted(split_list(names)), f"The map data has {shown}"


@then("the map data of vets and shelters, filtered the same way, has only these places: {names}")
def step_map_data_filtered(context, names):
    query = page(context, "he").url.partition("?")[-1]
    assert query, "The page's address carries no filters"
    shown = _map_data_names(f"{context.base_url}{curated.GEOJSON_PATH}?{query}")
    assert sorted(shown) == sorted(split_list(names)), f"The filtered map data has {shown}"


# --- Links to the emergency page --------------------------------------------------


def _emergency_links(scope):
    return scope.locator(f'a[href="{curated.EMERGENCY_PATH}"]')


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


@then('the header\'s last item links "{text:Q}" to the emergency page')
def step_header_last_item(context, text):
    last = page(context, "he").locator("header .nav > li").last.locator("a")
    expect(last).to_have_text(text)
    expect(last).to_be_visible()
    expect(last).to_have_attribute("href", re.compile(r"^(/en)?/hitno/$"))


@when('{who:Person} follows "{text:Q}" in the header')
def step_follow_in_header(context, who, text):
    p = page(context, who)
    ui.click_and_wait(p, p.locator("header").get_by_role("link", name=text, exact=True))


@then("the page's main part links to the emergency page only from that line")
def step_main_only_hero_line(context):
    p = page(context, "he")
    expect(_emergency_links(p.locator("main"))).to_have_count(1)
    expect(_emergency_links(p.locator(".hero .entry-choices + p"))).to_have_count(1)


@then("the footer has no link to the emergency page")
def step_footer_no_link(context):
    expect(_emergency_links(page(context, "he").locator("footer"))).to_have_count(0)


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
        assert response.status == HTTPStatus.NOT_FOUND, (
            f"{path} answered {response.status}, not 404"
        )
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
        assert on.status == HTTPStatus.OK, f"{path} answered {on.status} where the pages are on"
        off = web.get(_off_url(context) + path)
        assert off.status == HTTPStatus.NOT_FOUND, (
            f"{path} answered {off.status} where the pages are off"
        )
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


# --- The nearest vets (js/nearest-vets.js) ----------------------------------------

NEAREST = "main .nearest"


def _browser_in_zagreb(context, who):
    someone = person(context, who)
    page(context, who)  # his browser, if he has none yet
    latitude, longitude = curated.HERE
    someone.browser_context.set_geolocation({"latitude": latitude, "longitude": longitude})
    return someone


@given("{who:Person}'s browser knows he is in the centre of Zagreb and lets the site know")
def step_location_allowed(context, who):
    someone = _browser_in_zagreb(context, who)
    someone.browser_context.grant_permissions(["geolocation"], origin=context.base_url)


@given(
    "{who:Person}'s browser knows he is in the centre of Zagreb, but he does not let the site know"
)
def step_location_refused(context, who):
    someone = _browser_in_zagreb(context, who)
    someone.browser_context.clear_permissions()


@when('{who:Person} presses "{text:Q}" on the page')
def step_press_on_page(context, who, text):
    main = page(context, who).locator("main")
    # A button, or the first-aid tile's link that the script turns into one.
    button = main.get_by_role("button", name=text, exact=True)
    button.or_(main.get_by_role("link", name=text, exact=True)).first.click()


@then("the nearest vets are, in this order: {names}")
def step_nearest_order(context, names):
    shown = page(context, "he").locator(f"{NEAREST} ul.places > li.place .place-name")
    expect(shown).to_have_text(split_list(names))


@then("the nearest vets come under the headings {titles}")
def step_nearest_titles(context, titles):
    titles = re.findall(r'"([^"]*)"', titles)
    expect(page(context, "he").locator(f"{NEAREST} .nearest-title")).to_have_text(titles)


@then('the page\'s one filled button is "{label:Q}"')
def step_one_filled(context, label):
    p = page(context, "he")
    # Wait for the label first: the script may still be changing the page.
    expect(p.locator("main .button-primary", has_text=label).first).to_be_visible()
    shown = p.locator("main .button-primary").evaluate_all(
        "els => els.filter(el => el.checkVisibility()).map(el => el.textContent.trim())"
    )
    assert shown == [label], f"The page's filled buttons are {shown}"


@then('the page says, where the button was, "{text:Q}"')
def step_said_instead(context, text):
    p = page(context, "he")
    expect(p.locator(f"{NEAREST} .nearest-denied")).to_be_visible()
    expect(p.locator(f"{NEAREST} .nearest-denied")).to_contain_text(text)
    expect(p.locator(f"{NEAREST} .nearest-find")).to_be_hidden()


@then('the page says, where the button was, "{text:Q}" with no link in it')
def step_said_instead_plainly(context, text):
    step_said_instead(context, text)
    denied = page(context, "he").locator(f"{NEAREST} .nearest-denied")
    expect(denied).to_have_text(text)
    expect(denied.locator("a")).to_have_count(0)


# --- The first-aid tile's compact places ------------------------------------------

TILE = "main .aid-vet-first"


@then("each place in the vet tile shows only its name, its distance and one call button")
def step_tile_compact(context):
    p = page(context, "he")
    places = p.locator(f"{TILE} ul.places > li.place")
    expect(places.first).to_be_visible()
    parts = places.evaluate_all(
        "lis => lis.map(li => [...li.children].map("
        "c => c.className + ':' + c.querySelectorAll('a').length))"
    )
    for shown in parts:
        compact = ["place-name:0", "place-distance:0", "place-actions place-actions-compact:1"]
        assert shown == compact, f"A place in the tile shows {shown}"
    expect(p.locator(f"{TILE} .chip")).to_have_count(0)
    expect(p.locator(f"{TILE} .place-address")).to_have_count(0)
    expect(p.locator(TILE).get_by_role("link", name="Upute")).to_have_count(0)
    filled = p.locator(f"{TILE} .place .button-primary")
    expect(filled).to_have_count(1)
    expect(places.first.locator(".button-primary")).to_have_count(1)


@then('the vet tile says once, under its places, "{text:Q}"')
def step_tile_shared_line(context, text):
    p = page(context, "he")
    shared = p.locator(
        f"{TILE} .nearest-list > ul.places + p, {TILE} .nearest-list > ul.places + p + p"
    )
    expect(shared.filter(has_text=text)).to_have_count(1)
    inside = p.locator(f"{TILE} ul.places").inner_text()
    assert text not in inside, f"A place in the tile repeats {text!r}"


@then("the page offers no button to find the nearest vets")
def step_no_find_button(context):
    p = page(context, "he")
    expect(p.locator(NEAREST)).to_have_count(1)
    expect(p.locator(f"{NEAREST} .nearest-find")).to_be_hidden()
    filled = p.locator("main .button-primary").evaluate_all(
        "els => els.filter(el => el.checkVisibility()).length"
    )
    assert not filled, "A filled button shows without JavaScript"


@then('the focus is on the place "{name:Q}"')
def step_focus_on_place(context, name):
    focused = page(context, "he").evaluate("document.activeElement.textContent.trim()")
    assert focused == name, f"The focus is on {focused!r}"


@when('{who:Person} opens the emergency page for the county "{code:Q}"')
def step_open_county_address(context, who, code):
    page(context, who).goto(f"{context.base_url}{curated.EMERGENCY_PATH}?zupanija={code}")


@then('{who:Person} sees no link "{text:Q}"')
def step_no_link_named(context, who, text):
    expect(page(context, who).locator("main").get_by_role("link", name=text)).to_have_count(0)


@then('{who:Person} sees no button "{text:Q}"')
def step_no_button_named(context, who, text):
    expect(page(context, who).locator("main").get_by_role("button", name=text)).to_have_count(0)


@then("{who:Person} sees no places")
def step_no_places(context, who):
    expect(curated.cards(page(context, who))).to_have_count(0)


# --- Where the visitor is stays in his browser ------------------------------------

# How the position of curated.HERE could be written, with a dot or a comma.
HERE_WRITTEN = ("45.813", "45,813", "15.977", "15,977")


@when("{who:Person} opens the emergency page and the nearest vets are shown")
def step_open_and_locate(context, who):
    p = page(context, who)
    context.requests_made = []
    p.on("request", lambda request: context.requests_made.append(request))
    p.goto(context.base_url + curated.EMERGENCY_PATH)
    expect(curated.cards(p).first).to_be_visible()
    person(context, who).wait_until_settled()


@then("no request his browser made carries where he is")
def step_no_request_carries(context):
    assert context.requests_made, "The browser made no request at all"
    for request in context.requests_made:
        sent = " ".join([request.url, request.post_data or "", *request.all_headers().values()])
        found = [text for text in HERE_WRITTEN if text in sent]
        assert not found, f"A request carries {found}: {request.method} {request.url}"


@then("his position is in no cookie, no storage and nowhere in the page")
def step_position_kept_nowhere(context):
    someone = person(context, "he")
    p = someone.page
    kept = {
        "cookies": " ".join(f"{c['name']}={c['value']}" for c in someone.browser_context.cookies()),
        "the page's cookies": p.evaluate("document.cookie"),
        "storage": p.evaluate("JSON.stringify([{...localStorage}, {...sessionStorage}])"),
        "the page": p.evaluate("document.documentElement.outerHTML"),
        "the address": p.url,
    }
    for where, text in kept.items():
        found = [written for written in HERE_WRITTEN if written in text]
        assert not found, f"{where} holds {found}"
    assert p.url == context.base_url + curated.EMERGENCY_PATH, f"The address is now {p.url}"


@then('the vet tile links "{text:Q}" to the emergency page')
def step_tile_links(context, text):
    tile = page(context, "he").locator("main .aid-vet-first")
    link = tile.get_by_role("link", name=text, exact=True)
    expect(link).to_be_visible()
    expect(link).to_have_attribute("href", curated.EMERGENCY_PATH)


# --- The places' action row ------------------------------------------------------

# One row from 23rem (site.css, .place-actions): the longest call of the
# register's places plus "Upute" in its 7rem track, plus 12 px.
ACTIONS_ONE_ROW_FROM = 368
ACTION_ROW_WIDTHS = [*range(320, 481, 10), 359, 367, 368, 375, 412, 768, 1280]
ACTION_ROWS = """async () => {
  await document.fonts.ready;
  return [...document.querySelectorAll('main .place-actions')].map(row =>
    [...row.querySelectorAll('.button')].map(b => {
      const ROUNDING_PX = 0.5;
      const r = b.getBoundingClientRect();
      const first = row.querySelector('.button').getBoundingClientRect();
      return {left: r.left, top: r.top, width: r.width, bottom: r.bottom,
              below: r.top - first.top, fits: b.scrollWidth <= b.clientWidth + ROUNDING_PX};
    }));
}"""


@when(
    "{who:Person} measures the action rows of the emergency page for Grad Zagreb at every "
    "width from 320 to 480 px and at 768 and 1280 px, in Croatian and in English"
)
def step_measure_action_rows(context, who):
    someone = person(context, who)
    p = context.cast.new_browser(someone, viewport=ACTION_ROW_SCREEN, phone=True)
    context.action_rows = {}
    for width in ACTION_ROW_WIDTHS:
        p.set_viewport_size({"width": width, "height": ACTION_ROW_SCREEN["height"]})
        for prefix in ("", "/en"):
            p.goto(f"{context.base_url}{prefix}{curated.EMERGENCY_PATH}?zupanija=grad-zagreb")
            context.action_rows[(width, "en" if prefix else "hr")] = p.evaluate(ACTION_ROWS)


def _action_row_wrongs(width: int, language: str, row: list[dict]) -> list[str]:
    call, directions = row
    one_row = abs(call["top"] - directions["top"]) < 1
    wrong = []
    if one_row != (width >= ACTIONS_ONE_ROW_FROM):
        wrong.append(f"{width} {language}: {'one row' if one_row else 'two rows'}")
    if not one_row and directions["top"] < call["bottom"]:
        wrong.append(f"{width} {language}: the buttons overlap")
    if not (call["fits"] and directions["fits"]):
        wrong.append(f"{width} {language}: a label does not fit its button")
    return wrong


@then(
    'each place\'s call and "Upute" share one row from 368 px and stand one under the other '
    "below it, every label fits its button, and nothing in the row moves between the languages"
)
def step_action_rows(context):
    wrong = []
    for (width, language), rows in context.action_rows.items():
        assert rows, f"No place's actions at {width} px in {language}"
        for row in rows:
            wrong += _action_row_wrongs(width, language, row)
        if language != "hr":
            continue
        for here, there in zip(rows, context.action_rows[(width, "en")], strict=True):
            for a, b in zip(here, there, strict=True):
                # The row's own top may move with the lines above it.
                if any(abs(a[k] - b[k]) > 1 for k in ("left", "below", "width")):
                    wrong.append(f"{width}: a button moves between the languages")
    assert not wrong, "; ".join(sorted(set(wrong))[:SHOWN_PROBLEMS])


# --- Round 2 of Hitno: the first screen, the page's order, targets, focus --------

FIRST_SCREEN = """() => {
  const b = [...document.querySelectorAll('main .nearest-results .button-primary')]
    .find(el => el.checkVisibility());
  return b ? b.getBoundingClientRect().bottom : null;
}"""


@then(
    "on a phone 375 and 320 px wide and 667 px tall, in Croatian and in English, "
    "the filled call button ends inside the first screen"
)
def step_call_in_first_screen(context):
    p = page(context, "he")
    wrong = []
    for width in SMALL_PHONE_WIDTHS:
        p.set_viewport_size({"width": width, "height": SMALL_PHONE_HEIGHT})
        for prefix in ("", "/en"):
            p.goto(f"{context.base_url}{prefix}{curated.EMERGENCY_PATH}")
            expect(p.locator("main .nearest-results .button-primary")).to_be_visible()
            p.evaluate("document.fonts.ready")
            bottom = p.evaluate(FIRST_SCREEN)
            if bottom > SMALL_PHONE_HEIGHT:
                wrong.append(f"{width} px {prefix or 'hr'}: the button ends at {bottom:.0f} px")
    p.set_viewport_size(PHONE)
    assert not wrong, "; ".join(wrong)


EMERGENCY_PARTS = {
    "the nearest vets": "main .nearest",
    "the call-first tile": "main .call-first",
    "the counties": "main #zupanije",
    "the county's places": "main .county-places",
    "the as-of line": "main .places-snapshot",
    "the register's credit": "main .places-credit",
}


@then("the emergency page's parts are, in this order: {names}")
def step_emergency_parts_order(context, names):
    p = page(context, "he")
    for name in split_list(names):
        expect(p.locator(EMERGENCY_PARTS[name])).to_have_count(1)
    in_order = p.evaluate(
        "sels => sels.every((s, i) => i === 0 || "
        "document.querySelector(sels[i - 1]).compareDocumentPosition(document.querySelector(s)) "
        "& Node.DOCUMENT_POSITION_FOLLOWING)",
        [EMERGENCY_PARTS[name] for name in split_list(names)],
    )
    assert in_order, f"The page's parts are not in the order {names}"


@then("the focus is on that sentence, which is read out as a status")
def step_focus_on_denied(context):
    p = page(context, "he")
    denied = p.locator(f"{NEAREST} .nearest-denied")
    expect(denied).to_be_focused()
    expect(denied).to_have_attribute("role", "status")


ROW_TARGETS = """() => [...document.querySelectorAll('main .county-links li')].map(li => {
  // Points this far inside the row's corners must all be its link.
  const INSET_PX = 2;
  li.scrollIntoView({block: 'center'});
  const r = li.getBoundingClientRect();
  const a = li.querySelector('a');
  const hit = (x, y) => a.contains(document.elementFromPoint(x, y));
  return {name: a.textContent, height: r.height,
          whole: hit(r.right - INSET_PX, r.top + INSET_PX)
                 && hit(r.right - INSET_PX, r.bottom - INSET_PX)
                 && hit(r.left + INSET_PX, r.bottom - INSET_PX)};
})"""


@then("every county's whole row, at least 48 px tall, is its link")
def step_county_rows_are_links(context):
    rows = page(context, "he").evaluate(ROW_TARGETS)
    assert rows, "The page offers no counties"
    wrong = [r["name"] for r in rows if r["height"] < ROW_TARGET_MIN_PX or not r["whole"]]
    assert not wrong, f"These counties' rows are not wholly their links: {wrong}"


@then("the filled squares are drawn above the outlined ones")
def step_open_squares_above(context):
    p = page(context, "he")
    layers = [
        (square.evaluate(IS_FILLED), int(square.evaluate("el => el.style.zIndex || 0")))
        for square in p.locator(SQUARES).all()
    ]
    lowest_open = min(z for filled, z in layers if filled)
    highest_other = max(z for filled, z in layers if not filled)
    assert lowest_open > highest_other, f"Filled or not, the squares' layers are {layers}"


@then('the footer says "{text:Q}"')
def step_footer_says(context, text):
    expect(page(context, "he").locator("footer .footer-about p + p")).to_have_text(text)
