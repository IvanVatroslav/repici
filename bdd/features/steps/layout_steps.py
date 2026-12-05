"""Steps for layout.feature: the public pages measured at every width and
in both languages (bdd/support/layout.py)."""

from behave import then, when
from support import layout
from support.scenario import person, report

# Measured at 900 px of height on a desk and 780 on a phone: tall enough for
# the parts compared, which sit near the top.
HEIGHT = {True: 780, False: 900}
TOLERANCE = 1


def _report_path(context) -> str:
    return report(context).url.removeprefix(context.base_url)


def _url(context, page_name: str, language: str) -> str:
    return layout.address(context.base_url, page_name, language, _report_path(context))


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
    assert not found, f"{len(found)} parts run past the screen: " + "; ".join(found[:12])


@then("every pill on it is one line, exactly its height, with its content inside its border")
def step_pills_whole(context):
    found = context.spilling
    assert not found, f"{len(found)} pills wrap or spill: " + "; ".join(found[:12])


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
        if len(chips) != 4:
            wrong.append(f"{where}: {len(chips)} chips")
            continue
        tops = {round(chip[1]) for chip in chips}
        if max(tops) - min(tops) > TOLERANCE:
            wrong.append(f"{where}: the chips' tops are {sorted(tops)}")
        if language == "English":
            croatian = context.chips[("Croatian", width)]
            for number, (here, there) in enumerate(zip(croatian, chips, strict=False), start=1):
                if abs(here[0] - there[0]) > TOLERANCE or abs(here[2] - there[2]) > TOLERANCE:
                    wrong.append(
                        f"{width} px: chip {number} is at {here[0]:.1f}, {here[2]:.1f} wide in "
                        f"Croatian and at {there[0]:.1f}, {there[2]:.1f} wide in English"
                    )
    assert not wrong, "; ".join(wrong)


@when(
    '{who:Person} opens the {language} report page of "{label:Q}" on a {width:N} by '
    "{height:N} phone"
)
def step_open_on_phone(context, who, language, label, width, height):
    person(context, who)
    path = report(context, label).url.removeprefix(context.base_url)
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
