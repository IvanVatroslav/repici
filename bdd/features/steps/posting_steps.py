"""Steps for filling in and publishing the posting form."""

import re
from datetime import datetime
from http import HTTPStatus

from behave import given, then, when
from playwright.sync_api import expect
from support import geo, photos, ui, web
from support.places import PLACES
from support.scenario import page, person, remember_report, report, split_list, visitor

# "a little above and to the right of the pin"
TAP_OFFSET_PX = 120
# The form's date and time were drawn moments ago; a slow machine and a
# minute's edge fit in this.
FORM_TIME_TOLERANCE_S = 5 * 60


@given("{who:Person} opens the form for a {kind:Kind} report")
@when("{who:Person} opens the form for a {kind:Kind} report")
def step_open_form(context, who, kind):
    ui.open_form(page(context, who), context.base_url, kind)
    context.form_kind = kind


@given("{who:Person} has filled in a complete {kind:Kind} report")
def step_filled_complete(context, who, kind):
    someone = person(context, who)
    ui.open_form(someone.page, context.base_url, kind)
    context.form_kind = kind
    ui.fill_complete_form(
        someone.page,
        context.photo_dir,
        kind=kind,
        description=ui.DEFAULT_DESCRIPTION[(kind, "cat")],
        name="Mrkva",
        email=someone.email,
    )


@when("{who:Person} fills in a complete spotted report without a photo")
def step_filled_no_photo(context, who):
    someone = person(context, who)
    ui.fill_complete_form(
        someone.page,
        context.photo_dir,
        kind="spotted",
        description=ui.DEFAULT_DESCRIPTION[("spotted", "cat")],
        photos=(),
        email=someone.email,
    )


@when("{who:Person} completes the rest of the form")
def step_complete_rest(context, who):
    someone = person(context, who)
    p = someone.page
    kind = context.form_kind
    ui.set_when(p, "yesterday evening")
    ui.choose(p, "Mačka")
    ui.choose(p, "Riđa / narančasta")
    ui.fill(p, ui.DESCRIPTION_LABEL[kind], ui.DEFAULT_DESCRIPTION[(kind, "cat")])
    ui.fill(p, "Tvoja e-mail adresa", someone.email)
    ui.set_consent(p, ui.PUBLISH_CONSENT, True)
    ui.set_consent(p, ui.CONTACT_CONSENT, True)


@when('{who:Person} adds the photo "{name:Q}"')
@when('{who:Person} adds the photo "{name:Q}" again')
def step_add_photo(context, who, name):
    ui.add_photos(page(context, who), context.photo_dir, [name])
    context.form_photos = [name]


@when('{who:Person} adds the photos "{names:Q}"')
def step_add_photos(context, who, names):
    listed = split_list(names)
    ui.add_photos(page(context, who), context.photo_dir, listed)
    context.form_photos = listed


@when("{who:Person} enters the coordinates of {place}")
def step_coordinates(context, who, place):
    ui.set_coordinates(page(context, who), *PLACES[place])


@when("{who:Person} sets the time to {when_phrase}")
def step_time(context, who, when_phrase):
    ui.set_when(page(context, who), when_phrase)


@when('{who:Person} chooses "{label:Q}"')
def step_choose(context, who, label):
    ui.choose(page(context, who), label)


@when('{who:Person} fills in "{label:Q}" with "{value:Q}"')
def step_fill(context, who, label, value):
    ui.fill(page(context, who), label, value)


@when("{who:Person} enters her email address")
@when("{who:Person} enters his email address")
def step_email(context, who):
    someone = person(context, who)
    ui.fill(someone.page, "Tvoja e-mail adresa", someone.email)


@when("{who:Person} agrees that the report is published")
def step_consent_publish(context, who):
    ui.set_consent(page(context, who), ui.PUBLISH_CONSENT, True)


@when("{who:Person} agrees to be contacted through the site")
def step_consent_contact(context, who):
    ui.set_consent(page(context, who), ui.CONTACT_CONSENT, True)


@given("{who:Person} does not agree to be contacted through the site")
@when("{who:Person} does not agree to be contacted through the site")
def step_no_consent_contact(context, who):
    ui.set_consent(page(context, who), ui.CONTACT_CONSENT, False)


@when("{who:Person} publishes the report")
def step_publish(context, who):
    p = page(context, who)
    lat, lng = ui.coordinates(p)
    ui.publish(p)
    match = ui.REPORT_URL.search(p.url)
    if match:
        someone = person(context, who)
        remember_report(
            context,
            ui.Report(
                public_id=match.group(1),
                base_url=context.base_url,
                kind=getattr(context, "form_kind", "lost"),
                species="cat",
                poster=someone.name,
                email=someone.email,
                exact=(lat, lng) if lat is not None else None,
            ),
        )


@when('a bot fills in the hidden field "{label:Q}"')
def step_bot(context, label):
    p = page(context, "she")
    # The field is moved off screen for people; a bot fills in every field.
    field = p.locator(f'label:text-is("{label}") + input')
    field.fill("http://spam.example")


@then('{who:Person} sees the public page of her report marked "{badge:Q}"')
def step_sees_public(context, who, badge):
    p = page(context, who)
    public_id = ui.published_report_id(p)
    assert context.report is not None and context.report.public_id == public_id
    # A chip when the heading is the animal's name, otherwise the heading says it.
    badges = p.locator(".report-detail .badges .badge").all_inner_texts()
    # Right after posting the title is the h2 under "Oglas je objavljen".
    heading = p.locator(".detail-head").get_by_role("heading").first.inner_text()
    assert badge in badges or heading.startswith(badge + " "), (
        f"Expected the report to be marked {badge!r}; its heading is {heading!r}, "
        f"its badges: {badges}"
    )


@then('the report page starts with its title "{title:Q}" and says "{text:Q}" under it')
def step_starts_with_title(context, title, text):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.get_by_role("heading", level=1)).to_have_text(title)
    expect(p.locator(".detail-head")).to_contain_text(text)
    first = p.locator(".report-detail > *").first
    assert first.evaluate("el => el.contains(document.querySelector('h1'))"), (
        "Something stands above the title of a report without a photo"
    )


@then("the report is not published")
def step_not_published(context):
    p = page(context, "she")
    assert not ui.REPORT_URL.search(p.url), f"The report was published: {p.url}"
    expect(p.get_by_role("button", name="Objavi oglas")).to_be_visible()
    expect(p.locator(".errors-box")).to_be_visible()


@then('the form says "{text:Q}"')
def step_form_says(context, text):
    p = page(context, "she")
    errors = p.locator(".errors").all_inner_texts()
    assert any(text in e for e in errors), (
        f"Expected the form to show the error {text!r}; it shows: {errors}"
    )


@then('the field "{label:Q}" says "{text:Q}"')
def step_field_says(context, label, text):
    """The error sits on the field it is about, not only in the summary at the top."""
    p = page(context, "she")
    field = p.locator(".field", has=p.get_by_label(label, exact=True))
    expect(field.locator(".errors")).to_contain_text(text)


@then('the form explains "{text:Q}"')
def step_form_explains(context, text):
    p = page(context, "she")
    expect(p.locator("form.report-form, main").first).to_contain_text(text)


@then('the form warns "{text:Q}" before it is sent')
def step_form_warns(context, text):
    expect(page(context, "she").locator("#photo-count")).to_have_text(text)


def _field(p, label: str):
    """A single input by its label, or a group of choices by its legend.

    Labels are matched by their start ("Datum" finds "Datum kad je zadnji put viđen").
    """
    pattern = re.compile(r"^\s*" + re.escape(label))
    return p.get_by_label(pattern).or_(p.get_by_role("group", name=pattern))


@then("{who:Person} sees the fields {labels}")
def step_sees_fields(context, who, labels):
    p = page(context, who)
    hidden = [lbl for lbl in split_list(labels) if not _field(p, lbl).first.is_visible()]
    assert not hidden, f"These fields should be visible: {hidden}"


@then("{who:Person} does not see the fields {labels}")
def step_not_sees_fields(context, who, labels):
    p = page(context, who)
    shown = [lbl for lbl in split_list(labels) if _field(p, lbl).first.is_visible()]
    assert not shown, f"These fields should be folded away: {shown}"


@when('{who:Person} opens "{summary:Q}"')
def step_open_details(context, who, summary):
    p = page(context, who)
    p.locator("summary", has_text=summary).click()


@then("every required mark is on the same line as the end of its label")
def step_req_inline(context):
    p = page(context, "she")
    # Compare where each "*" is drawn with the last line of the text before it.
    stray = p.evaluate(
        """() => [...document.querySelectorAll('.req')].filter(el => {
            const host = el.parentElement;
            const range = document.createRange();
            range.setStart(host, 0);
            range.setEndBefore(el);
            const rects = [...range.getClientRects()].filter(r => r.width > 0);
            if (!rects.length) return true;
            const last = rects[rects.length - 1];
            const star = el.getBoundingClientRect();
            return Math.abs(star.top - last.top) > last.height / 2;
        }).map(el => el.parentElement.innerText.trim())"""
    )
    assert not stray, f"The required mark is on its own line for: {stray}"


def _marked_labels(p) -> list[str]:
    return [
        t.strip() for t in p.locator(".has-error > label, .has-error > legend").all_inner_texts()
    ]


@then("the form marks these fields as missing: {labels}")
def step_marked_missing(context, labels):
    marked = _marked_labels(page(context, "she"))
    missing = [lbl for lbl in split_list(labels) if not any(m.startswith(lbl) for m in marked)]
    assert not missing, f"These fields should be marked as missing: {missing}; marked: {marked}"


@then("the form does not mark these fields as missing: {labels}")
def step_not_marked(context, labels):
    marked = _marked_labels(page(context, "she"))
    wrong = [lbl for lbl in split_list(labels) if any(m.startswith(lbl) for m in marked)]
    assert not wrong, f"These optional fields are wrongly marked as missing: {wrong}"


@then('a visitor of the report page is told "{text:Q}"')
def step_visitor_told(context, text):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.locator("#contact")).to_contain_text(text)


@then('the report page no longer asks "{question:Q}"')
def step_not_asked(context, question):
    p = visitor(context).page
    expect(p.locator("#contact")).to_be_visible()
    expect(p.get_by_text(question, exact=True)).to_have_count(0)


@then("the report page offers no contact form")
def step_no_contact_form(context):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.get_by_role("button", name="Pošalji poruku")).to_have_count(0)
    expect(p.get_by_label("Tvoja poruka")).to_have_count(0)


def _served_photo(context, which: str) -> bytes:
    p = visitor(context).page
    p.goto(report(context).url)
    first = p.locator(".gallery img").first
    url = first.get_attribute("src") if which == "photo" else ui.thumbnail_url(first)
    response = web.get(context.base_url + url if url.startswith("/") else url)
    assert response.status == HTTPStatus.OK, (
        f"The {which} at {url} is not served ({response.status})"
    )
    return response.body


@then("the photo a visitor downloads is a JPEG that looks {colour}")
def step_photo_jpeg(context, colour):
    _check_served(context, "photo", colour)


@then("its thumbnail is a JPEG that looks {colour}")
def step_thumb_jpeg(context, colour):
    _check_served(context, "thumbnail", colour)


def _check_served(context, which, colour):
    data = _served_photo(context, which)
    info = photos.describe(data)
    assert info["format"] == "JPEG", f"The served {which} is {info['format']}, not a JPEG"
    avg = photos.average_colour(data)
    assert photos.close_to(avg, photos.COLOURS[colour]), (
        f"The served {which} should look {colour}; its average colour is {avg}"
    )


@then("the pin is placed at {place}")
def step_pin_at(context, place):
    p = page(context, "she")
    lat, lng = PLACES[place]
    expect(p.get_by_label("Geografska širina")).to_have_value(re.compile(rf"^{lat:.4f}"))
    expect(p.get_by_label("Geografska dužina")).to_have_value(re.compile(rf"^{lng:.4f}"))
    expect(p.locator("#picker-map .leaflet-marker-icon")).to_have_count(1)
    context.photo_pin = (lat, lng)


@when("{who:Person} taps the map a little above and to the right of the pin")
def step_tap_map(context, who):
    p = page(context, who)
    marker = p.locator("#picker-map .leaflet-marker-icon").bounding_box()
    box = p.locator("#picker-map").bounding_box()
    x = marker["x"] + marker["width"] / 2 - box["x"] + TAP_OFFSET_PX
    y = marker["y"] + marker["height"] - box["y"] - TAP_OFFSET_PX
    p.locator("#picker-map").click(position={"x": x, "y": y})


@then("the pin has moved away from the photo's location")
def step_pin_moved(context):
    p = page(context, "she")
    lat0, lng0 = context.photo_pin
    expect(p.get_by_label("Geografska širina")).not_to_have_value(re.compile(rf"^{lat0:.5f}"))
    lat, lng = ui.coordinates(p)
    assert lat > lat0 and lng > lng0, (
        f"The pin should have moved north-east of {context.photo_pin}, it is at {(lat, lng)}"
    )
    context.moved_pin = (lat, lng)


@then("the map data places the report within {meters:N} m of where she moved the pin")
def step_near_moved(context, meters):
    point = geo.public_point(context.base_url, report(context).public_id)
    d = geo.distance_m(point, context.moved_pin)
    assert d <= meters, f"The public point is {d:.0f} m from the moved pin (limit {meters} m)"


PIN = "#picker-map .leaflet-marker-icon"
# How long the pin may take to settle on a tap while the map zooms in: this
# many checks, this far apart, until its tip is this close to the tap.
PIN_SETTLE_CHECKS = 20
PIN_SETTLE_WAIT_MS = 100
PIN_TIP_TOLERANCE_PX = 3


@when("{who:Person} taps the middle of the map")
def step_tap_middle(context, who):
    p = page(context, who)
    box = p.locator("#picker-map").bounding_box()
    p.locator("#picker-map").click(position={"x": box["width"] / 2, "y": box["height"] / 2})
    context.tapped_at = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)


@then("a pin she can see stands with its tip where she tapped")
def step_pin_visible(context):
    p = page(context, "she")
    pin = p.locator(PIN)
    expect(pin).to_be_visible()
    # The pin's picture must load: a broken image keeps its box but shows nothing.
    picture = pin.evaluate(
        "el => el.src || getComputedStyle(el).backgroundImage.replace(/^url\\(\"?|\"?\\)$/g, '')"
    )
    assert picture.startswith("http"), f"The pin has no picture (it shows {picture!r})"
    response = p.request.get(picture)
    assert response.ok and response.headers["content-type"].startswith("image/"), (
        f"The pin's picture {picture} answers {response.status} "
        f"{response.headers.get('content-type')}"
    )
    # The map may still be zooming in around the tap; the tip ends on it.
    x, y = context.tapped_at

    def tip_off() -> float:
        b = pin.bounding_box()
        return max(abs(b["x"] + b["width"] / 2 - x), abs(b["y"] + b["height"] - y))

    for _ in range(PIN_SETTLE_CHECKS):
        if tip_off() <= PIN_TIP_TOLERANCE_PX:
            break
        p.wait_for_timeout(PIN_SETTLE_WAIT_MS)
    assert tip_off() <= PIN_TIP_TOLERANCE_PX, (
        f"The pin's tip is {tip_off():.0f} px from where she tapped"
    )
    context.pin_after_tap = ui.coordinates(p)


@when("{who:Person} taps the map {pixels:N} px to the right of the pin")
def step_tap_right(context, who, pixels):
    p = page(context, who)
    pin = p.locator(PIN).bounding_box()
    box = p.locator("#picker-map").bounding_box()
    x = pin["x"] + pin["width"] / 2 - box["x"] + pixels
    y = pin["y"] + pin["height"] - box["y"]
    p.locator("#picker-map").click(position={"x": x, "y": y})


@then("the pin has moved less than {meters:N} m")
def step_pin_moved_less(context, meters):
    p = page(context, "she")
    before = context.pin_after_tap
    expect(p.get_by_label("Geografska dužina")).not_to_have_value(str(before[1]))
    d = geo.distance_m(before, ui.coordinates(p))
    assert 0 < d < meters, (
        f"After zooming in, a tap 100 px away should move the pin less than {meters} m; "
        f"it moved {d:.0f} m (the map did not zoom in to the street)"
    )


@then('right above the map it says "{text:Q}"')
def step_error_above_map(context, text):
    p = page(context, "she")
    above = p.locator("#picker-map").evaluate("el => el.previousElementSibling.innerText")
    assert text in above, f"Right above the map it says {above!r}, not {text!r}"


@then("the map is outlined in the colour of errors")
def step_map_outlined(context):
    p = page(context, "she")
    outline, colour = p.locator("#picker-map").evaluate(
        "el => [getComputedStyle(el).outlineStyle, getComputedStyle(el).outlineColor]"
    )
    assert outline == "solid" and colour == "rgb(168, 40, 28)", (
        f"The map's outline is {outline} {colour}, not solid in the error red"
    )


@then("the place map is at most {pixels:N} px tall, so a thumb can scroll past it")
def step_map_short(context, pixels):
    box = page(context, "she").locator("#picker-map").bounding_box()
    assert box["height"] <= pixels, f"The place map is {box['height']} px tall"


# What the button that sent a form said, recorded on the page that sent it
# the moment the form's own handler changes the button (not after a timer,
# which the next page discards if it arrives first), and read after the next
# page has loaded (the same tab keeps its sessionStorage).
WATCH_BUTTON = """() => window.addEventListener('submit', event => {
  const button = event.submitter || event.target.querySelector('button[type=submit]');
  new MutationObserver(() => sessionStorage.setItem('bdd-sent-button',
    JSON.stringify({disabled: button.disabled, text: button.textContent.trim()})))
    .observe(button, {attributes: true, childList: true, characterData: true, subtree: true});
})"""


@when("{who:Person} keeps an eye on the button that sends the form")
def step_watch_button(context, who):
    p = page(context, who)
    p.evaluate(WATCH_BUTTON)
    p.add_init_script(f"({WATCH_BUTTON})()")  # and on the pages opened after this one


@then('while the form was sent its button said "{text:Q}" and could not be pressed again')
def step_button_was_busy(context, text):
    state = page(context, "she").evaluate(
        "() => JSON.parse(sessionStorage.getItem('bdd-sent-button'))"
    )
    assert state == {"disabled": True, "text": text}, f"The button was {state}"


def _is_open(context, summary: str) -> bool:
    p = page(context, "she")
    return p.locator("details", has=p.locator("summary", has_text=summary)).evaluate("d => d.open")


@then('"{summary:Q}" is folded')
def step_details_folded(context, summary):
    assert not _is_open(context, summary), f'"{summary}" should be folded'


@then('"{summary:Q}" is open')
def step_details_open(context, summary):
    assert _is_open(context, summary), f'"{summary}" should be open'


# --- The form's own help: prefilled values, the list of errors ---------------


@then("the date and time on the form are now, in Zagreb")
def step_form_now(context):
    p = page(context, "she")
    now = datetime.now(ui.ZAGREB)
    date = ui.reveal(p, p.get_by_label("Datum", exact=False).first).input_value()
    time = p.get_by_label("Vrijeme", exact=False).first.input_value()
    shown = datetime.fromisoformat(f"{date}T{time}").replace(tzinfo=ui.ZAGREB)
    # The form was drawn moments ago; allow for a slow machine and a minute edge.
    assert abs((now - shown).total_seconds()) < FORM_TIME_TOLERANCE_S, (
        f"The form says {date} {time}; it is {now:%Y-%m-%d %H:%M} in Zagreb"
    )


@when("{who:Person} clears the time")
def step_clear_time(context, who):
    p = page(context, who)
    p.get_by_label("Vrijeme", exact=False).first.fill("")


def _error_list(p):
    return p.locator("[data-error-summary]")


@then("the list of errors at the top has the focus")
def step_errors_focused(context):
    p = page(context, "she")
    summary = _error_list(p)
    expect(summary).to_be_focused()
    box = summary.bounding_box()
    assert box is not None and box["y"] < p.viewport_size["height"], (
        f"The list of errors is not on the first screen: {box}"
    )


@then("the list of errors at the top reads:")
def step_errors_read(context):
    p = page(context, "she")
    shown = [t.strip() for t in _error_list(p).locator("li").all_inner_texts()]
    expected = [row["error"] for row in context.table]
    assert shown == expected, f"The list of errors reads {shown}"


@when('{who:Person} follows the error "{text:Q}"')
def step_follow_error(context, who, text):
    p = page(context, who)
    _error_list(p).get_by_role("link", name=text).click()


@then('the field "{label:Q}" has the focus')
def step_field_focused(context, label):
    p = page(context, "she")
    expect(p.get_by_label(label, exact=False).first).to_be_focused()


@when('{who:Person} ticks "{label:Q}"')
def step_tick(context, who, label):
    p = page(context, who)
    ui.reveal(p, p.get_by_label(label)).check()
