"""Steps for the scenarios of layout.feature, languages.feature and
places.feature that measure whether the same kind of thing looks and stands
the same everywhere: in both languages, chosen or not, on every page
(bdd/support/layout.py)."""

import re

from behave import given, then, when
from support import layout
from support.scenario import page, person, post_as

TOLERANCE = 1
PHONES = (320, 360, 375, 390, 393, 412, 430)
DESKS = (768, 1280)
HEIGHT = {True: 780, False: 900}
# The spacing scale (site.css, --space-*).
SPACES = (8, 16, 24, 32, 48)
ACCENT = "rgb(91, 42, 165)"
# The two widths the feature names ("at 375 and 1280 px").
PHONE_WIDTH = 375
DESK_WIDTH = 1280
PHONE_AND_DESK = (PHONE_WIDTH, DESK_WIDTH)
# How many problems a failed check lists.
SHOWN_PROBLEMS = 10
SHOWN_CHECK_PROBLEMS = 12
# The fields of a control as layout.CONTROLS returns it.
CONTROL_GROUP = 0
CONTROL_LEFT = 1
CONTROL_TOP = 2
CONTROL_WIDTH = 3
CONTROL_LABEL = 5
CONTROL_BOX = slice(CONTROL_LEFT, CONTROL_LABEL)
# "within half a pixel"
HEADER_TOLERANCE_PX = 0.5
# How far the line under the map may be from a step of the spacing scale.
SCALE_TOLERANCE_PX = 0.5
# The room above a share group's steps (help text with 16 px above).
STEP_ROOM_PX = 16
# "no two rules closer than 24 px"
RULE_GAP_PX = 24
# The swept widths, each 10 px apart, as the features name them.
OWNER_PILL_WIDTHS = range(320, 451, 10)
CARD_DATE_WIDTHS = range(320, 431, 10)
FOOTER_WIDTHS = range(320, 481, 10)
TAP_WIDTHS = (320, 330)
# "they are three of one width on one row"
KIND_CHIPS = 3


def _url(context, page_name: str, language: str) -> str:
    # Only the pages of one report need a report.
    needs_report = "{" in layout.PAGES[page_name]
    path = layout.report_path(context) if needs_report else ""
    return layout.address(context.base_url, page_name, language, path)


def _sweep(context, page_name, widths, measure, who=None, script=None):
    """``measure(p)`` on ``page_name`` in both languages at each width, keyed
    by (language, width); with ``who``, in a browser holding their cookies."""
    state = person(context, who).browser_context.storage_state() if who else None
    found = {}
    for language in layout.LANGUAGES:
        for width in widths:
            small = layout.phone(width)
            with layout.screen(
                context.browser, width, HEIGHT[small], language, storage_state=state, script=script
            ) as p:
                layout.open_page(p, _url(context, page_name, language))
                found[(language, width)] = measure(p)
    return found


@given("{who:Person} has posted a spotted cat report without a photo")
def step_posted_without_photo(context, who):
    post_as(context, who, "spotted", "cat", photos=())


# Controls keep their row, column and size in both languages ----------------


@when(
    "{who:Person} measures the controls of {page_name} at phone and desk widths, in Croatian and "
    "in English"
)
def step_measure_controls(context, who, page_name):
    person(context, who)
    selector = layout.CONTROL_SETS[page_name]

    def measure(p):
        # The image page shows "Podijeli sliku" once its script has the picture.
        p.wait_for_load_state("networkidle")
        # The posting form keeps sex, size, age, collar and coat under "Dodaj više detalja".
        p.evaluate(layout.OPEN_FOLDS)
        return p.evaluate(layout.CONTROLS, selector)

    context.controls = _sweep(context, page_name, PHONES + DESKS, measure)


@then("each control has the same row, column and size in both languages")
def step_controls_still(context):
    wrong = []
    for (language, width), english in context.controls.items():
        if language != "English":
            continue
        croatian = context.controls[("Croatian", width)]
        if len(croatian) != len(english):
            wrong.append(
                f"{width} px: {len(croatian)} controls in Croatian, {len(english)} in English"
            )
            continue
        for here, there in zip(croatian, english, strict=True):
            if here[CONTROL_GROUP] != there[CONTROL_GROUP] or any(
                abs(a - b) > TOLERANCE
                for a, b in zip(here[CONTROL_BOX], there[CONTROL_BOX], strict=True)
            ):
                wrong.append(
                    f'{width} px: "{here[CONTROL_LABEL]}" is at {here[CONTROL_LEFT]:.1f},'
                    f"{here[CONTROL_TOP]:.1f} {here[CONTROL_WIDTH]:.1f} wide; "
                    f'"{there[CONTROL_LABEL]}" at {there[CONTROL_LEFT]:.1f},'
                    f"{there[CONTROL_TOP]:.1f} {there[CONTROL_WIDTH]:.1f} wide"
                )
    assert not wrong, f"{len(wrong)} controls move: " + "; ".join(wrong[:SHOWN_PROBLEMS])


# A chosen chip never changes size -------------------------------------------


@when(
    "{who:Person} chooses each chip of {page_name} in turn at 375 and 1280 px, in Croatian and in "
    "English"
)
def step_choose_chips(context, who, page_name):
    person(context, who)

    def measure(p):
        p.evaluate(layout.OPEN_FOLDS)
        return p.evaluate(layout.CHOOSING)

    context.choosing = _sweep(context, page_name, PHONE_AND_DESK, measure)


@then("no chip changes its size, its place or its weight")
def step_chips_still(context):
    wrong = [
        f"{lang}, {w} px: {item}" for (lang, w), items in context.choosing.items() for item in items
    ]
    assert not wrong, f"{len(wrong)} chips change when chosen: " + "; ".join(wrong[:SHOWN_PROBLEMS])


# The header is the same on every page ----------------------------------------

HEADER_PAGES = (
    "the home page",
    "the list of reports",
    "the map of reports",
    "the report page",
    "the about page",
    "the form for a lost pet",
)


@when(
    "{who:Person} measures the header on six pages at 375 and 1280 px, in Croatian and in English"
)
def step_measure_headers(context, who):
    person(context, who)
    context.headers = {
        name: _sweep(context, name, PHONE_AND_DESK, lambda p: p.evaluate(layout.HEADER_ITEMS))
        for name in HEADER_PAGES
    }


@then("every item of the header has the same place and size on every page, within half a pixel")
def step_headers_still(context):
    home = context.headers["the home page"]
    wrong = []
    for name, found in context.headers.items():
        for key, items in found.items():
            for number, (here, there) in enumerate(zip(home[key], items, strict=True), start=1):
                if any(abs(a - b) > HEADER_TOLERANCE_PX for a, b in zip(here, there, strict=True)):
                    wrong.append(
                        f"{key[0]}, {key[1]} px, {name}: item {number} is "
                        f"{[round(v, 1) for v in there]}, on the home page "
                        f"{[round(v, 1) for v in here]}"
                    )
    assert not wrong, f"{len(wrong)} header items move: " + "; ".join(wrong[:SHOWN_PROBLEMS])


# Pills of one line on an owner's pages ----------------------------------------


@when(
    "{who:Person} measures the pills of {page_name} at every width from 320 to 450 px, in "
    "Croatian and in English"
)
def step_measure_owner_pills(context, who, page_name):
    context.spilling = []
    found = _sweep(
        context, page_name, OWNER_PILL_WIDTHS, lambda p: p.evaluate(layout.PILLS), who=who
    )
    for (language, width), items in found.items():
        context.spilling += [f"{language}, {width} px: {item}" for item in items]


# Notices and tiles -------------------------------------------------------------


@when(
    "{who:Person} looks at the notices and tiles of {page_name} at 375 px, in Croatian and in "
    "English"
)
def step_measure_notices(context, who, page_name):
    owner = None if who in ("Marko", "a visitor") else who
    context.notices = _sweep(
        context,
        page_name,
        (PHONE_WIDTH,),
        lambda p: p.evaluate(layout.NOTICES_AND_TILES),
        who=owner,
    )


@then(
    "every notice is white with a thin line and a 4 px left rule, and every tile's heading is an "
    "h2 of 20/28"
)
def step_notices_contract(context):
    wrong = [f"{lang}: {item}" for (lang, _w), items in context.notices.items() for item in items]
    assert not wrong, "; ".join(wrong[:SHOWN_PROBLEMS])


# The share block -----------------------------------------------------------------


@when(
    "{who:Person} measures the share block of {page_name} at 375 and 1280 px, in Croatian and in "
    "English"
)
def step_measure_share(context, who, page_name):
    owner = None if who in ("Marko", "a visitor") else who

    def measure(p):
        p.wait_for_load_state("networkidle")
        p.evaluate(layout.OPEN_FOLDS)
        return p.evaluate(layout.SHARE_BLOCK)

    found = _sweep(
        context, page_name, PHONE_AND_DESK, measure, who=owner, script=layout.SHARE_SHEET
    )
    context.share_blocks = getattr(context, "share_blocks", {})
    context.share_blocks[page_name] = found


def _set_wrong(where: str, found: dict) -> list[str]:
    wrong = []
    if found["links"] != 1:
        wrong.append(f'{where}: "copy the link" {found["links"]} times')
    for starts in found["starts"]:
        lefts = [left for _label, left in starts if left is not None]
        if lefts and max(lefts) - min(lefts) > TOLERANCE:
            shown = ", ".join(f"{label} {left:.0f}" for label, left in starts)
            wrong.append(f"{where}: the rows' words start at {shown}")
    for gaps in found["gaps"]:
        if max(gaps) - min(gaps) > TOLERANCE:
            wrong.append(f"{where}: the rows are {[round(g) for g in gaps]} px apart")
    if found["sheet"] is None:
        wrong.append(f'{where}: no "Podijeli" button')
    elif found["pills"] is not None and abs(found["sheet"] - found["pills"]) > TOLERANCE:
        wrong.append(
            f'{where}: "Podijeli" is {found["sheet"]:.0f} wide, the app pills {found["pills"]:.0f}'
        )
    for size, above in found["steps"]:
        if size != "14px" or above < STEP_ROOM_PX:
            wrong.append(f"{where}: the group's steps are {size} with {above:.0f} px above them")
    return wrong


@then(
    "each set of it says each way once, in one order, its rows' words on one line and evenly "
    'spaced, its "Podijeli" as wide as the app pills, the group steps help text with room above, '
    "and no two rules closer than 24 px"
)
def step_share_block_one_system(context):
    wrong = []
    orders = {}
    for page_name, found in context.share_blocks.items():
        for (language, width), block in found.items():
            for number, one_set in enumerate(block["sets"], start=1):
                where = f"{page_name}, {language}, {width} px, set {number}"
                wrong += _set_wrong(where, one_set)
                orders.setdefault((language, number), []).append((page_name, one_set["rows"]))
            lines = block["lines"]
            close = [(a, b) for a, b in zip(lines, lines[1:], strict=False) if b - a < RULE_GAP_PX]
            if close:
                wrong.append(
                    f"{page_name}, {language}, {width} px: rules "
                    f"{[round(b - a) for a, b in close]} px apart"
                )
    for (language, number), rows in orders.items():
        first_page, first = rows[0]
        for other_page, other in rows[1:]:
            shared = [row for row in first if row in other]
            in_other = [row for row in other if row in first]
            if shared != in_other:
                wrong.append(
                    f"{language}, set {number}: {first_page} has {shared}, {other_page} has "
                    f"{in_other}"
                )
    assert not wrong, f"{len(wrong)} problems: " + "; ".join(sorted(set(wrong))[:SHOWN_PROBLEMS])


# Card dates ---------------------------------------------------------------------


@when(
    "{who:Person} reads the dates on the cards of the list at every phone width, in Croatian and "
    "in English"
)
def step_measure_card_dates(context, who):
    person(context, who)
    found = _sweep(
        context, "the list of reports", CARD_DATE_WIDTHS, lambda p: p.evaluate(layout.CARD_DATES)
    )
    context.card_dates = [
        f"{lang}, {w} px: {item}" for (lang, w), items in found.items() for item in items
    ]


@then("no line of a date starts or ends with a dot")
def step_no_dot_at_line_edge(context):
    found = context.card_dates
    assert not found, f"{len(found)} dates: " + "; ".join(found[:SHOWN_PROBLEMS])


# Under the map ------------------------------------------------------------------


@when(
    "{who:Person} measures the line under the map of the report page at 375 and 1280 px, in "
    "Croatian and in English"
)
def step_measure_under_map(context, who):
    person(context, who)
    context.under_map = _sweep(
        context, "the report page", PHONE_AND_DESK, lambda p: p.evaluate(layout.UNDER_MAP)
    )


@then("it starts a step of the spacing scale under the map")
def step_under_map_on_scale(context):
    wrong = [
        f"{lang}, {w} px: {gap:.1f} px"
        for (lang, w), gap in context.under_map.items()
        if not any(abs(gap - space) <= SCALE_TOLERANCE_PX for space in SPACES)
    ]
    assert not wrong, "The line under the map is " + "; ".join(wrong)


# Tap targets ------------------------------------------------------------------------

TAP_PLACES = {
    "the brand": "header .brand",
    "the contact address": "footer .footer-write a",
}


@when(
    "{who:Person} taps around the brand, the contact address and the report's place at 320 and "
    "330 px, in Croatian and in English"
)
def step_measure_taps(context, who):
    person(context, who)
    wanted = {**TAP_PLACES, "the report's place": "main a.detail-where"}
    found = _sweep(
        context, "the report page", TAP_WIDTHS, lambda p: p.evaluate(layout.TAP_TARGETS, wanted)
    )
    context.taps = [
        f"{lang}, {w} px: {item}" for (lang, w), items in found.items() for item in items
    ]


@then("each is reached 21 px from its middle in every direction")
def step_taps_reach(context):
    assert not context.taps, f"{len(context.taps)} misses: " + "; ".join(
        context.taps[:SHOWN_PROBLEMS]
    )


# Footer links of one line -------------------------------------------------------------


@when(
    "{who:Person} reads the footer's links at every width from 320 to 480 px, in Croatian and in "
    "English"
)
def step_measure_footer_lines(context, who):
    person(context, who)
    found = _sweep(
        context, "the home page", FOOTER_WIDTHS, lambda p: p.evaluate(layout.FOOTER_TWO_LINES)
    )
    context.footer_two_lines = [
        f"{lang}, {w} px: {item}" for (lang, w), items in found.items() for item in items
    ]


@then("every link's label is one line")
def step_footer_one_line(context):
    found = context.footer_two_lines
    assert not found, f"{len(found)} labels take two lines: " + "; ".join(found[:SHOWN_PROBLEMS])


# The h1 stands in one place -------------------------------------------------------------

H1_PAGES = {
    "the about page": "/o-nama/",
    "a page that does not exist": "/nema-ovakve-stranice/",
}


@when(
    "{who:Person} finds the h1 of the about page, a page that does not exist and the report page "
    "at 375 and 1280 px, in Croatian and in English"
)
def step_measure_h1(context, who):
    person(context, who)
    paths = {**H1_PAGES, "the report page": layout.report_path(context)}
    context.h1_tops = {}
    for language, (prefix, _locale) in layout.LANGUAGES.items():
        for width in PHONE_AND_DESK:
            small = layout.phone(width)
            with layout.screen(context.browser, width, HEIGHT[small], language) as p:
                for name, path in {"the list of reports": "/oglasi/", **paths}.items():
                    layout.open_any(p, context.base_url + prefix + path)
                    context.h1_tops[(language, width, name)] = p.evaluate(layout.HEADING_TOPS)


@then("each h1 starts where the list's does, and the report's date comes right after its title")
def step_h1_still(context):
    wrong = []
    for (language, width, name), tops in context.h1_tops.items():
        reference = context.h1_tops[(language, width, "the list of reports")]["h1"]
        if abs(tops["h1"] - reference) > TOLERANCE:
            wrong.append(
                f"{language}, {width} px, {name}: the h1 at {tops['h1']:.1f}, the list's at "
                f"{reference:.1f}"
            )
        if tops["nophoto"] is not None and tops["nophoto"] < tops["when"]:
            wrong.append(
                f"{language}, {width} px, {name}: the no-photo line stands between the title and "
                "the date"
            )
    assert not wrong, "; ".join(wrong)


# Hover --------------------------------------------------------------------------------------


@when(
    "{who:Person} points at a type chip of the list and at a colour chip of the form for a lost pet"
)
def step_hover_chips(context, who):
    p = page(context, who)
    context.hovered = {}
    for name, url, selector in (
        ("the type chip", f"{context.base_url}/oglasi/", "main .choices-type label >> nth=1"),
        (
            "the colour chip",
            f"{context.base_url}/prijava/nestao/",
            "main .choices-colours label >> nth=1",
        ),
    ):
        p.goto(url)
        chip = p.locator(selector)
        before = chip.evaluate("el => getComputedStyle(el).borderTopColor")
        chip.hover()
        after = chip.evaluate("el => getComputedStyle(el).borderTopColor")
        context.hovered[name] = (before, after)


@then("both chips draw their border in violet under the pointer")
def step_hover_violet(context):
    wrong = [
        f"{name}: {before} before, {after} under the pointer"
        for name, (before, after) in context.hovered.items()
        if after != ACCENT
    ]
    assert not wrong, "; ".join(wrong)


# The vets page's kinds and places -------------------------------------------------------------


@when(
    "{who:Person} measures the kind chips of the vets page at phone and desk widths, in Croatian "
    "and in English"
)
def step_measure_kind_chips(context, who):
    person(context, who)
    context.kind_chips = _sweep(
        context,
        "the vets page",
        PHONES + DESKS,
        lambda p: p.evaluate(layout.CONTROLS, "main .place-filters .choices-type label"),
    )


@then("they are three of one width on one row")
def step_kind_chips(context):
    wrong = []
    for (language, width), chips in context.kind_chips.items():
        where = f"{language}, {width} px"
        if len(chips) != KIND_CHIPS:
            wrong.append(f"{where}: {len(chips)} chips")
            continue
        widths = [chip[CONTROL_WIDTH] for chip in chips]
        tops = [chip[CONTROL_TOP] for chip in chips]
        if max(widths) - min(widths) > TOLERANCE or max(tops) - min(tops) > TOLERANCE:
            wrong.append(
                f"{where}: widths {[round(w, 1) for w in widths]}, tops {[round(t) for t in tops]}"
            )
    assert not wrong, "; ".join(wrong)


PLACE_EDGES = """async () => {
  await document.fonts.ready;
  const tile = document.querySelector('main .call-first').getBoundingClientRect().right;
  const places = [...document.querySelectorAll('main .place')];
  return [tile, ...places.map(el => el.getBoundingClientRect().right)];
}"""


@when("{who:Person} measures the right edges of {page_name} at 1280 px")
def step_measure_place_edges(context, who, page_name):
    person(context, who)
    context.place_edges = _sweep(
        context, page_name, (DESK_WIDTH,), lambda p: p.evaluate(PLACE_EDGES)
    )


@then("every place ends where the tile above them ends")
def step_place_edges(context):
    wrong = []
    for (language, _width), (tile, *places) in context.place_edges.items():
        wrong += [
            f"{language}: a place ends at {r:.1f}, the tile at {tile:.1f}"
            for r in places
            if abs(r - tile) > TOLERANCE
        ]
    assert not wrong, "; ".join(wrong)


# A page that does not exist -------------------------------------------------------------------


@when('{who:Person} opens the address "{path:Q}"')
def step_open_address(context, who, path):
    page(context, who).goto(context.base_url + path)


@then('the language switch leads to "{path:Q}"')
def step_switch_leads_to(context, path):
    switch = page(context, "he").locator("header .language-switch")
    href = switch.get_attribute("href")
    assert href == path, f"The switch leads to {href}, not {path}"


# Named checks over several pages ----------------------------------------------------------

# Pages the checks reach that are not in layout.PAGES.
CHECK_PAGES = {
    "a page that does not exist": "/nema-ovakve-stranice/",
    "the first-aid page": "/prva-pomoc/",
    "the guide page": "/sto-smije/",
    "the support page": "/podrzi/",
}


def _names(text: str) -> list[str]:
    """ "the report page, the manage page and the conversation" as three names."""
    return [name.strip() for name in re.split(r",| and (?=the |a )", text) if name.strip()]


def _check_paths(context, who, names: list[str]) -> dict[str, str]:
    paths = {}
    for name in names:
        if name == "the conversation":
            # The conversation the person has open, as the step before left it.
            paths[name] = page(context, who).url.removeprefix(context.base_url).split("#")[0]
        elif name in CHECK_PAGES:
            paths[name] = CHECK_PAGES[name]
        else:
            # Only the pages of one report need a report.
            needs_report = "{" in layout.PAGES[name]
            path = layout.report_path(context) if needs_report else ""
            paths[name] = layout.address("", name, "Croatian", path)
    return paths


@when('{who:Person} checks that "{check:Q}" on {pages} at {widths} px, in Croatian and in English')
def step_check_pages(context, who, check, pages, widths):
    script, argument = layout.CHECKS[check]
    owner = None if who in ("Marko", "a visitor") else who
    state = person(context, owner).browser_context.storage_state() if owner else None
    paths = _check_paths(context, who, _names(pages))
    context.check_failures = []
    for language, (prefix, _locale) in layout.LANGUAGES.items():
        for width in (int(w) for w in re.findall(r"\d+", widths)):
            small = layout.phone(width)
            with layout.screen(
                context.browser, width, HEIGHT[small], language, state, layout.SHARE_SHEET
            ) as p:
                for name, path in paths.items():
                    layout.open_any(p, context.base_url + prefix + path)
                    p.wait_for_load_state("networkidle")
                    p.evaluate(layout.OPEN_FOLDS)
                    context.check_failures += [
                        f"{name}, {language}, {width} px: {item}"
                        for item in p.evaluate(script, argument)
                    ]


@then("nothing breaks it")
def step_nothing_breaks(context):
    found = context.check_failures
    assert not found, f"{len(found)} problems: " + "; ".join(found[:SHOWN_CHECK_PROBLEMS])
