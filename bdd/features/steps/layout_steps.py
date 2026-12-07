"""Steps for layout.feature: the public pages measured at every width and
in both languages (bdd/support/layout.py)."""

from behave import then, when
from support import layout
from support.scenario import person

# Measured at 900 px of height on a desk and 780 on a phone: tall enough for
# the parts compared, which sit near the top.
HEIGHT = {True: 780, False: 900}
TOLERANCE = 1
# How many problems a failed check lists.
SHOWN_PROBLEMS = 12
# "there are four" type chips: all, lost, found, spotted.
TYPE_CHIP_COUNT = 4
# The fields of a type chip or an app pill as layout.TYPE_CHIPS and
# layout.APP_PILLS return them: [left, top, width, ...].
BOX_LEFT = 0
BOX_TOP = 1
BOX_WIDTH = 2
# The widths the features name.
FORM_CHIP_WIDTHS = (320, 360, 375, 390, 412)
DATE_TIME_WIDTHS = (320, 375, 768)
APP_PILL_WIDTHS = range(320, 481, 10)
PHONE_AND_DESK = (375, 1280)
# "at least two columns" of colour chips, at most 16 px apart.
MIN_COLOUR_COLUMNS = 2
MAX_COLUMN_GAP_PX = 16
# WhatsApp, Viber and Facebook.
APP_PILL_COUNT = 3
# The English report page's share block has the Croatian set and an English one.
ENGLISH_PILL_SETS = 2


def _url(context, page_name: str, language: str) -> str:
    return layout.address(context.base_url, page_name, language, layout.report_path(context))


@when(
    "{who:Person} measures {page_name} at every width from 320 to 1440 px, "
    "in Croatian and in English"
)
def step_measure_everywhere(context, who, page_name):
    person(context, who)
    context.overflowing, context.spilling = [], []
    for language in layout.LANGUAGES:
        for width in layout.WIDTHS:
            small = layout.phone(width)
            with layout.screen(context.browser, width, HEIGHT[small], language) as p:
                layout.open_page(p, _url(context, page_name, language))
                p.evaluate(layout.OPEN_FOLDS)
                where = f"{language}, {width} px"
                found = p.evaluate(layout.OVERFLOW)
                context.overflowing += [f"{where}: {item}" for item in found["overflowing"]]
                context.spilling += [f"{where}: {item}" for item in p.evaluate(layout.PILLS)]


@then("nothing in its main part is wider than the screen")
def step_nothing_wider(context):
    found = context.overflowing
    assert not found, f"{len(found)} parts run past the screen: " + "; ".join(
        found[:SHOWN_PROBLEMS]
    )


@then("every pill on it is one line, exactly its height, with its content inside its border")
def step_pills_whole(context):
    found = context.spilling
    assert not found, f"{len(found)} pills wrap or spill: " + "; ".join(found[:SHOWN_PROBLEMS])


@when(
    "{who:Person} counts the type chips on {page_name} at every width from 320 to "
    "1440 px, in Croatian and in English"
)
def step_measure_chips(context, who, page_name):
    person(context, who)
    context.chips = {}
    for language in layout.LANGUAGES:
        for width in layout.WIDTHS:
            small = layout.phone(width)
            with layout.screen(context.browser, width, HEIGHT[small], language) as p:
                layout.open_page(p, _url(context, page_name, language))
                context.chips[(language, width)] = p.evaluate(layout.TYPE_CHIPS)


@then("there are four, side by side on one row, at the same place in both languages")
def step_chips_one_row(context):
    wrong = []
    for (language, width), chips in context.chips.items():
        where = f"{language}, {width} px"
        if len(chips) != TYPE_CHIP_COUNT:
            wrong.append(f"{where}: {len(chips)} chips")
            continue
        tops = {round(chip[BOX_TOP]) for chip in chips}
        if max(tops) - min(tops) > TOLERANCE:
            wrong.append(f"{where}: the chips' tops are {sorted(tops)}")
        if language == "English":
            croatian = context.chips[("Croatian", width)]
            for number, (here, there) in enumerate(zip(croatian, chips, strict=False), start=1):
                if (
                    abs(here[BOX_LEFT] - there[BOX_LEFT]) > TOLERANCE
                    or abs(here[BOX_WIDTH] - there[BOX_WIDTH]) > TOLERANCE
                ):
                    wrong.append(
                        f"{width} px: chip {number} is at {here[BOX_LEFT]:.1f}, "
                        f"{here[BOX_WIDTH]:.1f} wide in Croatian and at {there[BOX_LEFT]:.1f}, "
                        f"{there[BOX_WIDTH]:.1f} wide in English"
                    )
    assert not wrong, "; ".join(wrong)


@when(
    '{who:Person} opens the {language} report page of "{label:Q}" on a {width:N} by '
    "{height:N} phone"
)
def step_open_on_phone(context, who, language, label, width, height):
    person(context, who)
    path = layout.report_path(context, label)
    context.phone_screen = layout.screen(context.browser, width, height, language)
    p = context.phone_screen.__enter__()
    context.add_cleanup(context.phone_screen.__exit__, None, None, None)
    layout.open_page(p, context.base_url + layout.LANGUAGES[language][0] + path)
    context.phone_page = p
    context.phone_height = height


@then('the bottom of its "{label:Q}" button is inside the first screen')
def step_button_on_first_screen(context, label):
    p = context.phone_page
    p.evaluate("document.fonts.ready")
    button = p.locator("main").get_by_role("link", name=label, exact=True).first
    box = button.bounding_box()
    assert box is not None, f'"{label}" is not shown'
    bottom = box["y"] + box["height"]
    assert bottom <= context.phone_height, (
        f'The bottom of "{label}" is at {bottom:.0f} px, past the first screen '
        f"({context.phone_height} px)"
    )


def _measure_both(context, width: int, measure) -> dict:
    small = layout.phone(width)
    found = {}
    for language in layout.LANGUAGES:
        with layout.screen(context.browser, width, HEIGHT[small], language) as p:
            found[language] = measure(p, language)
    return found


@when("{who:Person} measures {page_name} in Croatian and in English at {width:N} px")
def step_measure_landmarks(context, who, page_name, width):
    person(context, who)

    def measure(p, language):
        layout.open_page(p, _url(context, page_name, language))
        return p.evaluate(layout.PLACES, layout.LANDMARKS[page_name])

    context.landmarks = _measure_both(context, width, measure)


@then("its main parts sit within 1 px of the same place in both")
def step_landmarks_still(context):
    croatian, english = context.landmarks["Croatian"], context.landmarks["English"]
    moved = []
    for name, here in croatian.items():
        there = english[name]
        assert here and there, f"{name} is missing: {here} in Croatian, {there} in English"
        for what, a, b in zip(("left edge", "top"), here, there, strict=True):
            if abs(a - b) > TOLERANCE:
                moved.append(f"{name}: {what} {a:.1f} in Croatian, {b:.1f} in English")
    assert not moved, "Moved between languages: " + "; ".join(moved)


def _measure_sweep(context, page_name: str, widths, script) -> dict:
    """``script``'s answer on ``page_name`` with every fold open, keyed by
    (language, width)."""
    found = {}
    for language in layout.LANGUAGES:
        for width in widths:
            small = layout.phone(width)
            with layout.screen(context.browser, width, HEIGHT[small], language) as p:
                layout.open_page(p, _url(context, page_name, language))
                p.evaluate(layout.OPEN_FOLDS)
                found[(language, width)] = p.evaluate(script)
    return found


def _columns(lefts: list[float]) -> list[float]:
    """The distinct left edges, within 1 px, left to right."""
    columns = []
    for left in sorted(lefts):
        if not columns or left - columns[-1] > TOLERANCE:
            columns.append(left)
    return columns


@when(
    "{who:Person} measures the chips of {page_name} at 320, 360, 375, 390 and 412 px, "
    "in Croatian and in English"
)
def step_measure_form_chips(context, who, page_name):
    person(context, who)
    context.form_chips = _measure_sweep(context, page_name, FORM_CHIP_WIDTHS, layout.FORM_CHIPS)


@then(
    "the colour chips stand in at least two columns of one width, each chip as wide as its column"
)
def step_colour_columns(context):
    wrong = []
    for (language, width), chips in context.form_chips.items():
        where = f"{language}, {width} px"
        colours = chips["colours"]
        if not colours:
            wrong.append(f"{where}: no colour chips")
            continue
        widths = [chip[1] for chip in colours]
        columns = _columns([chip[0] for chip in colours])
        if len(columns) < MIN_COLOUR_COLUMNS:
            wrong.append(f"{where}: {len(columns)} column")
        if max(widths) - min(widths) > TOLERANCE:
            wrong.append(f"{where}: the chips are {min(widths):.1f} to {max(widths):.1f} wide")
        gaps = {round(b - a - widths[0]) for a, b in zip(columns, columns[1:], strict=False)}
        if len(gaps) > 1 or any(gap < 0 or gap > MAX_COLUMN_GAP_PX for gap in gaps):
            wrong.append(f"{where}: the gaps between the columns are {sorted(gaps)} px")
    assert not wrong, "; ".join(wrong)


@then("the animal chips stand in the same columns, each as wide as one")
def step_animal_columns(context):
    wrong = []
    for (language, width), chips in context.form_chips.items():
        where = f"{language}, {width} px"
        if not chips["animal"] or not chips["colours"]:
            wrong.append(f"{where}: {len(chips['animal'])} animal chips")
            continue
        columns = _columns([chip[0] for chip in chips["colours"]])
        track = chips["colours"][0][1]
        for left, chip_width in chips["animal"]:
            if not any(abs(left - column) <= TOLERANCE for column in columns):
                wrong.append(f"{where}: an animal chip starts at {left:.1f}, columns at {columns}")
            if abs(chip_width - track) > TOLERANCE:
                wrong.append(f"{where}: an animal chip is {chip_width:.1f} wide, not {track:.1f}")
    assert not wrong, "; ".join(wrong)


@when(
    "{who:Person} measures the date and time fields of {page_name} at 320, 375 and 768 px, "
    "in Croatian and in English"
)
def step_measure_date_time(context, who, page_name):
    person(context, who)
    context.date_time = _measure_sweep(context, page_name, DATE_TIME_WIDTHS, layout.DATE_AND_TIME)


@then("at each width the two fields have the same top and the same height")
def step_date_time_level(context):
    wrong = []
    for (language, width), fields in context.date_time.items():
        (date_top, date_height), (time_top, time_height) = fields["date"], fields["time"]
        if abs(date_top - time_top) > TOLERANCE or abs(date_height - time_height) > TOLERANCE:
            wrong.append(
                f"{language}, {width} px: the date at {date_top:.1f}, {date_height:.1f} tall; "
                f"the time at {time_top:.1f}, {time_height:.1f} tall"
            )
    assert not wrong, "; ".join(wrong)


@when(
    "{who:Person} measures the app pills of the report page at every width from 320 to "
    "480 px, in Croatian and in English"
)
def step_measure_app_pills(context, who):
    person(context, who)
    context.app_pills = _measure_sweep(
        context, "the report page", APP_PILL_WIDTHS, layout.APP_PILLS
    )


def _pill_rows_wrong(where: str, row: dict) -> str | None:
    pills = row["pills"]
    if len(pills) != APP_PILL_COUNT:
        return f"{where}: {len(pills)} pills"
    tops = [pill[BOX_TOP] for pill in pills]
    widths = [pill[BOX_WIDTH] for pill in pills]
    one_row = max(tops) - min(tops) <= TOLERANCE and max(widths) - min(widths) <= TOLERANCE
    full = all(
        abs(pill[BOX_LEFT] - row["left"]) <= TOLERANCE
        and abs(pill[BOX_WIDTH] - row["width"]) <= TOLERANCE
        for pill in pills
    )
    one_column = full and len(_columns(tops)) == APP_PILL_COUNT
    if one_row or one_column:
        return None
    shown = ", ".join(f"{left:.0f},{top:.0f} {w:.0f} wide" for left, top, w in pills)
    return f"{where}: the pills are at {shown} in a set {row['width']:.0f} wide"


@then(
    "in every set they are all on one row in equal widths, or each on its own row at the "
    "set's full width"
)
def step_app_pills(context):
    wrong = []
    for (language, width), rows in context.app_pills.items():
        expected = ENGLISH_PILL_SETS if language == "English" else 1
        if len(rows) != expected:
            wrong.append(f"{language}, {width} px: {len(rows)} sets of pills, not {expected}")
        for number, row in enumerate(rows, start=1):
            found = _pill_rows_wrong(f"{language}, {width} px, set {number}", row)
            if found:
                wrong.append(found)
    assert not wrong, "; ".join(wrong)


@when(
    '{who:Person} measures the action row of the report page of "{label:Q}" in Croatian '
    "and in English at 375 and 1280 px"
)
def step_measure_action_row(context, who, label):
    person(context, who)
    path = layout.report_path(context, label)
    context.action_rows = {}
    for width in PHONE_AND_DESK:

        def measure(p, language):
            layout.open_page(p, context.base_url + layout.LANGUAGES[language][0] + path)
            return p.evaluate(layout.ACTION_ROW)

        context.action_rows[width] = _measure_both(context, width, measure)


@then("its {count:N} buttons have the same place and size in both languages")
def step_action_row_still(context, count):
    wrong = []
    for width, found in context.action_rows.items():
        croatian, english = found["Croatian"], found["English"]
        if len(croatian) != count or len(english) != count:
            wrong.append(f"{width} px: {len(croatian)} and {len(english)} buttons, not {count}")
            continue
        for number, (here, there) in enumerate(zip(croatian, english, strict=True), start=1):
            if any(abs(a - b) > TOLERANCE for a, b in zip(here, there, strict=True)):
                wrong.append(
                    f"{width} px: button {number} is {[round(v, 1) for v in here]} in Croatian "
                    f"and {[round(v, 1) for v in there]} in English"
                )
    assert not wrong, "; ".join(wrong)


FIRST_BOX_AND_FIELD = """async (box) => {
  await document.fonts.ready;
  const tick = [...document.querySelectorAll(box)].find(e => e.checkVisibility());
  const field = [...tick.form.querySelectorAll('input[type=email], input[type=text], textarea')]
    .find(e => e.checkVisibility() && !e.closest('.hp-field'));
  return {box: tick.getBoundingClientRect().left, field: field.getBoundingClientRect().left};
}"""


@when(
    "{who:Person} finds the first tick box of {page_name} in Croatian and in English "
    "at {width:N} px"
)
def step_measure_first_box(context, who, page_name, width):
    person(context, who)

    def measure(p, language):
        layout.open_page(p, _url(context, page_name, language))
        return p.evaluate(FIRST_BOX_AND_FIELD, layout.FIRST_BOX)

    context.first_box = _measure_both(context, width, measure)


@then("it sits at the fields' left edge, within 1 px, in both")
def step_first_box_lined_up(context):
    wrong = []
    for language, found in context.first_box.items():
        if abs(found["box"] - found["field"]) > TOLERANCE:
            wrong.append(
                f"{language}: the box at {found['box']:.1f}, the fields at {found['field']:.1f}"
            )
    croatian, english = context.first_box["Croatian"]["box"], context.first_box["English"]["box"]
    if abs(croatian - english) > TOLERANCE:
        wrong.append(f"the box at {croatian:.1f} in Croatian and {english:.1f} in English")
    assert not wrong, "; ".join(wrong)
