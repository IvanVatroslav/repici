"""Steps for firstaid_layout.feature: the shape of the first-aid and guide pages.

Each "opens" step loads the pages in fresh browsers of the given size and
keeps what MEASURE found; the "then" steps judge those numbers. Phones are
emulated as Playwright does for a real phone (mobile viewport, touch, twice
the pixels), so a page that would make the phone zoom out shows as wider
than its screen.
"""

import json
from collections.abc import Callable, Sequence
from http import HTTPStatus

from behave import then, when
from support import admin, first_aid
from support.config import ARTIFACTS
from support.connections import SHARED_ADDRESS, header

LAYOUT_FILE = ARTIFACTS / "first-aid-layout.json"
DESK = {"width": 1280, "height": 900}
PHONE_HEIGHT = 812
# The phone of the design review of 6 December 2026, where staff saw the band
# push the search off the first screen.
STAFF_PHONE = {"width": 375, "height": 800}
# The phone widths the features name.
EVERY_PHONE_WIDTH = (320, 360, 375, 390, 412, 430)
NARROW_PHONE_WIDTH = 320
PHONE_WIDTH = 375
# A real phone has twice the pixels of its viewport.
PHONE_PIXEL_RATIO = 2
# How many bad rows a failed check lists.
SHOWN_PROBLEMS = 5
LANGUAGES = {"hr": "", "en": "/en"}
SEARCHES = {
    "hr": {"found": "pas pojeo cokoladu", "nothing": "nogomet", "guide-found": "cokolada"},
    "en": {"found": "dog ate chocolate", "nothing": "football", "guide-found": "chocolate"},
}
# Within this many pixels two edges count as the same.
SAME = 1.0
# A title with no empty room under it: its height is one line.
ONE_LINE = 1

MEASURE = """() => {
  // A box may end this far past the screen's edge: rounding, not overflow.
  const EDGE_TOLERANCE_PX = 0.5;
  const box = el => { const r = el.getBoundingClientRect();
    return {left: r.left, right: r.right, top: r.top + window.scrollY,
            bottom: r.bottom + window.scrollY, width: r.width, height: r.height}; };
  const one = s => { const el = document.querySelector(s); return el ? box(el) : null; };
  const lines = s => { const el = document.querySelector(s); if (!el) return null;
    const height = el.getBoundingClientRect().height;
    return Math.round(height / parseFloat(getComputedStyle(el).lineHeight)); };
  const name = el => el.tagName.toLowerCase() + (el.className && typeof el.className === 'string'
    ? '.' + el.className.trim().split(/\\s+/).join('.') : '');
  const textLines = el => { const s = getComputedStyle(el);
    const inside = ['paddingTop', 'paddingBottom', 'borderTopWidth', 'borderBottomWidth']
      .reduce((height, side) => height - parseFloat(s[side]), el.getBoundingClientRect().height);
    return Math.round(inside / parseFloat(s.lineHeight)); };
  const width = document.documentElement.clientWidth;
  const past = [...document.querySelectorAll('body *')]
    .filter(el => el.getClientRects().length
      && el.getBoundingClientRect().right > width + EDGE_TOLERANCE_PX);
  return {
    clientWidth: width,
    scrollWidth: document.documentElement.scrollWidth,
    pastEdge: past.filter(el => !el.closest('header')).map(name),
    pastEdgeInHeader: past.filter(el => el.closest('header')).map(name),
    // A prevention entry's row has no chip: chip and chipLines are null.
    rows: [...document.querySelectorAll('.aid-row')].map(row => {
      const chip = row.querySelector('.aid-urgency, .aid-verdict');
      return {row: box(row), name: box(row.querySelector('.aid-row-name')),
              animal: box(row.querySelector('.aid-animal')),
              chip: chip ? box(chip) : null, chipLines: chip ? textLines(chip) : null}; }),
    column: {tile: one('.aid-vet-first'), search: one('.aid-search'), rows: one('.aid-rows'),
             closing: one('.aid-not-treatment')},
    staffBand: one('.status-band-staff'),
    controls: {field: one('#aid-q'), button: one('.aid-search-row .button'),
               vetButton: one('.aid-vet-first .button')},
    lines: {heading: lines('main h1'), tile: lines('.aid-vet-first h2 + p'),
            rules: lines('.aid-rules')},
  };
}"""


def _open(context, url: str, viewport: dict, phone: bool, prepare: Callable | None = None) -> dict:
    """Measure one page; "prepare" runs in the fresh browser before it opens the page."""
    browser = context.cast.browser.new_context(
        viewport=viewport,
        locale="hr-HR",
        timezone_id="Europe/Zagreb",
        is_mobile=phone,
        has_touch=phone,
        device_scale_factor=PHONE_PIXEL_RATIO if phone else 1,
    )
    try:
        browser.set_extra_http_headers(header(SHARED_ADDRESS))
        page = browser.new_page()
        if prepare:
            prepare(page)
        response = page.goto(url)
        assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
        page.evaluate("document.fonts.ready")
        return page.evaluate(MEASURE)
    finally:
        browser.close()


def _measure(context, pages: list[tuple[str, str]], viewports: list[tuple[dict, bool]]) -> None:
    """Measure each (label, language) page at each (viewport, phone) size."""
    context.measured = []
    for viewport, phone in viewports:
        for label, language in pages:
            url = context.base_url + LANGUAGES[language] + _path(label, language)
            found = _open(context, url, viewport, phone)
            context.measured.append(
                {
                    "page": label,
                    "language": language,
                    "width": viewport["width"],
                    "phone": phone,
                    **found,
                }
            )
    _record(context)


def _path(label: str, language: str) -> str:
    if label == "entry":
        return first_aid.entry_path("cokolada")
    if label in ("found", "nothing"):
        return f"{first_aid.LIST_PATH}?q={SEARCHES[language][label]}"
    if label == "guide":
        return first_aid.GUIDE_PATH
    if label == "guide-found":
        return f"{first_aid.GUIDE_PATH}?q={SEARCHES[language][label]}"
    if label == "guide-entry":
        return first_aid.guide_path("probna-cokolada")
    return first_aid.LIST_PATH


def _record(context) -> None:
    """Keep the numbers for people to read, one key per scenario."""
    LAYOUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    kept = json.loads(LAYOUT_FILE.read_text(encoding="utf-8")) if LAYOUT_FILE.exists() else {}
    summary = [
        {key: value for key, value in found.items() if key != "rows"}
        | {"widestRow": max((r["row"]["right"] for r in found["rows"]), default=None)}
        for found in context.measured
    ]
    kept.setdefault(context.scenario.name, []).extend(summary)
    LAYOUT_FILE.write_text(json.dumps(kept, indent=1, ensure_ascii=False), encoding="utf-8")


def _phones(widths: Sequence[int], height: int = PHONE_HEIGHT) -> list[tuple[dict, bool]]:
    return [({"width": width, "height": height}, True) for width in widths]


def _both(label: str) -> list[tuple[str, str]]:
    return [(label, "hr"), (label, "en")]


# --- Opening ------------------------------------------------------------------------


@when(
    "a phone visitor opens the first-aid list, a search that finds entries, a search that "
    "finds nothing and an entry, in Croatian and in English, on screens 320, 360, 375, 390, "
    "412 and 430 px wide"
)
def step_open_every_phone(context):
    pages = [pair for label in ("list", "found", "nothing", "entry") for pair in _both(label)]
    _measure(context, pages, _phones(EVERY_PHONE_WIDTH))


@when(
    "a phone visitor opens the first-aid list in Croatian and in English "
    "on screens 320 and 375 px wide"
)
def step_open_phones(context):
    _measure(context, _both("list"), _phones([NARROW_PHONE_WIDTH, PHONE_WIDTH]))


@when("a desk visitor opens the first-aid list in Croatian and in English")
def step_open_desk(context):
    _measure(context, _both("list"), [(DESK, False)])


@when(
    'a desk visitor searches the first-aid list for "pas pojeo cokoladu" in Croatian and for '
    '"dog ate chocolate" in English'
)
def step_search_desk(context):
    _measure(context, _both("found"), [(DESK, False)])


@when(
    "a phone visitor opens the first-aid list in Croatian and in English on a screen 375 by 812 px"
)
def step_open_first_screen(context):
    _measure(context, _both("list"), _phones([PHONE_WIDTH], PHONE_HEIGHT))


@when(
    "a visitor opens the first-aid list in Croatian and in English on a phone 375 px wide "
    "and on a desk 1280 px wide"
)
def step_open_phone_and_desk(context):
    _measure(context, _both("list"), _phones([PHONE_WIDTH]) + [(DESK, False)])


@when("the moderator, signed in, opens the first-aid list on a phone 375 by 800 px")
def step_open_staff_phone(context):
    def sign_in(p):
        admin.sign_in(p, context.base_url, context.cfg.admin_user, context.cfg.admin_password)

    found = _open(context, context.base_url + first_aid.LIST_PATH, STAFF_PHONE, True, sign_in)
    width = STAFF_PHONE["width"]
    context.measured = [{"page": "list (staff)", "language": "hr", "width": width, **found}]
    context.screen_height = STAFF_PHONE["height"]
    _record(context)


@when(
    "a phone visitor opens the guide list, a search on it and a guide entry, in Croatian and "
    "in English, on screens 320, 360, 375, 390, 412 and 430 px wide"
)
def step_open_guide_every_phone(context):
    pages = [pair for label in ("guide", "guide-found", "guide-entry") for pair in _both(label)]
    _measure(context, pages, _phones(EVERY_PHONE_WIDTH))


@when(
    "a phone visitor opens the guide list in Croatian and in English on screens 320 and 375 px wide"
)
def step_open_guide_phones(context):
    _measure(context, _both("guide"), _phones([NARROW_PHONE_WIDTH, PHONE_WIDTH]))


@when("a desk visitor opens the guide list in Croatian and in English")
def step_open_guide_desk(context):
    _measure(context, _both("guide"), [(DESK, False)])


@when(
    'a visitor searches the guide list for "cokolada" in Croatian and for "chocolate" in '
    "English, on a phone 320 px wide and on a desk"
)
def step_search_guide_sizes(context):
    _measure(context, _both("guide-found"), _phones([NARROW_PHONE_WIDTH]) + [(DESK, False)])


@when(
    "a visitor opens the guide list in Croatian and in English on phones 320 and 375 px wide "
    "and on a desk 1280 px wide"
)
def step_open_guide_sizes(context):
    _measure(context, _both("guide"), _phones([NARROW_PHONE_WIDTH, PHONE_WIDTH]) + [(DESK, False)])


# --- Judging ------------------------------------------------------------------------


def _where(found: dict) -> str:
    return f"{found['page']} ({found['language']}, {found['width']} px)"


@then("no part of any of those pages below the header reaches past the screen's right edge")
def step_nothing_past_edge(context):
    # The header is checked by languages.feature and is being fixed for 361 to
    # 430 px by another change; what it does is recorded, not judged, here.
    problems = [
        f"{_where(found)}: {found['pastEdge']} (page {found['scrollWidth']} px, screen "
        f"{found['clientWidth']} px)"
        for found in context.measured
        if found["pastEdge"]
        or (found["scrollWidth"] > found["clientWidth"] and not found["pastEdgeInHeader"])
    ]
    assert not problems, "Wider than the screen:\n" + "\n".join(problems)


def _rows(context) -> list[tuple[dict, dict]]:
    """The measured rows that have a chip (a prevention entry's row has none)."""
    found_rows = [
        (found, row) for found in context.measured for row in found["rows"] if row["chip"]
    ]
    assert found_rows, "No rows with a chip were measured"
    return found_rows


@then(
    "every row shows its name on its own line and the animal and the chip together on the "
    "line under it"
)
def step_phone_rows(context):
    bad = [
        f"{_where(found)}: {row}"
        for found, row in _rows(context)
        if row["animal"]["top"] < row["name"]["bottom"] - SAME
        or abs(_middle(row["animal"]) - _middle(row["chip"])) > SAME
        or row["chip"]["left"] < row["animal"]["right"]
    ]
    assert not bad, f"{len(bad)} rows are not name, then animal and chip:\n" + "\n".join(
        bad[:SHOWN_PROBLEMS]
    )


def _middle(box: dict) -> float:
    return (box["top"] + box["bottom"]) / 2


@then("every row shows its name at the left and the animal and the chip in columns at the right")
def step_desk_rows(context):
    bad = [
        f"{_where(found)}: {row}"
        for found, row in _rows(context)
        if row["name"]["right"] > row["animal"]["left"]
        or row["animal"]["right"] > row["chip"]["left"]
        or abs(row["chip"]["right"] - row["row"]["right"]) > SAME
        or abs(_middle(row["animal"]) - _middle(row["chip"])) > SAME
    ]
    assert not bad, f"{len(bad)} rows are not name, animal, chip:\n" + "\n".join(
        bad[:SHOWN_PROBLEMS]
    )


def _chip_places(found: dict) -> set[tuple[int, int]]:
    """(left, width) of each chip on one measured page."""
    return {
        (round(r["chip"]["left"]), round(r["chip"]["width"])) for r in found["rows"] if r["chip"]
    }


@then("the chips line up under each other")
def step_chips_line_up(context):
    for found in context.measured:
        edges = _chip_places(found)
        animals = {round(r["animal"]["left"]) for r in found["rows"]}
        assert len(edges) == 1, f"{_where(found)}: chips at (left, width) {sorted(edges)}"
        assert len(animals) == 1, f"{_where(found)}: animals start at {sorted(animals)}"


@then("the animals and the chips stand in the same place in both languages")
def step_chips_same_in_both_languages(context):
    places = {}
    for found in context.measured:
        chips = _chip_places(found)
        animals = {round(r["animal"]["left"]) for r in found["rows"]}
        places.setdefault(found["width"], {})[found["language"]] = (chips, animals)
    moved = [
        f"{width} px: {by_language}"
        for width, by_language in places.items()
        if len({repr(place) for place in by_language.values()}) > 1
    ]
    assert not moved, "The columns move between languages:\n" + "\n".join(moved)


@then("every chip is one line")
def step_chip_one_line(context):
    bad = [
        f"{_where(found)}: {row['chipLines']} lines"
        for found, row in _rows(context)
        if row["chipLines"] != 1
    ]
    assert not bad, "Chips on more than one line:\n" + "\n".join(bad)


@then("the vet tile, the search, the rows and the closing line share the same left and right edges")
def step_one_column(context):
    for found in context.measured:
        parts = {name: box for name, box in found["column"].items() if box}
        assert {"tile", "search", "rows", "closing"} <= parts.keys(), f"{_where(found)}: {parts}"
        lefts = {name: round(box["left"]) for name, box in parts.items()}
        rights = {name: round(box["right"]) for name, box in parts.items()}
        assert len(set(lefts.values())) == 1, f"{_where(found)}: left edges {lefts}"
        assert len(set(rights.values())) == 1, f"{_where(found)}: right edges {rights}"


@then(
    "the vet tile ends above the search field, and the whole field and its button are on the "
    "first screen"
)
def step_first_screen(context):
    for found in context.measured:
        controls = found["controls"]
        tile = found["column"]["tile"]
        assert tile["bottom"] <= controls["field"]["top"], f"{_where(found)}: {tile} {controls}"
        lowest = max(controls["field"]["bottom"], controls["button"]["bottom"])
        assert lowest <= PHONE_HEIGHT, f"{_where(found)}: the search ends at {lowest} px"


@then("the page has the staff band, and the search field starts on the first screen")
def step_staff_first_screen(context):
    for found in context.measured:
        band, field = found["staffBand"], found["controls"]["field"]
        assert band, f"{_where(found)}: no staff band"
        assert field["top"] < context.screen_height, (
            f"{_where(found)}: the search field starts at {field['top']} px, the staff band "
            f"is {band['height']} px tall"
        )


def _pairs(context):
    """(Croatian, English) measurements of the same page at the same size."""
    by_size = {}
    for found in context.measured:
        by_size.setdefault((found["page"], found["width"]), {})[found["language"]] = found
    return [(sizes["hr"], sizes["en"]) for sizes in by_size.values()]


CONTROLS = {
    "field": "the search field",
    "button": "the Search button",
    "vetButton": "the vet's button",
}


@then(
    'the search field, the "Search" button and the vet tile\'s button have the same left edge '
    "in both languages"
)
def step_same_left(context):
    for croatian, english in _pairs(context):
        for key, label in CONTROLS.items():
            hr_left = croatian["controls"][key]["left"]
            en_left = english["controls"][key]["left"]
            assert abs(hr_left - en_left) <= SAME, (
                f"{label} at {croatian['width']} px: {hr_left} in Croatian, {en_left} in English"
            )


@then("the Croatian title is one line high at every width")
def step_croatian_title_one_line(context):
    croatian = [found for found in context.measured if found["language"] == "hr"]
    assert croatian, "No page was measured in Croatian"
    tall = [f"{found['width']} px: {found['lines']['heading']} lines" for found in croatian]
    assert all(found["lines"]["heading"] == ONE_LINE for found in croatian), (
        "The Croatian title is not one line high: " + ", ".join(tall)
    )


@then("the search field has the same top in both languages")
def step_same_top(context):
    _assert_same_top(_pairs(context))


@then("on the desk the search field has the same top in both languages")
def step_same_top_on_desk(context):
    _assert_same_top([pair for pair in _pairs(context) if pair[0]["width"] == DESK["width"]])


def _assert_same_top(pairs):
    assert pairs, "No page was measured in both languages"
    for croatian, english in pairs:
        hr_top = croatian["controls"]["field"]["top"]
        en_top = english["controls"]["field"]["top"]
        assert abs(hr_top - en_top) <= SAME, (
            f"The search field at {croatian['width']} px: top {hr_top} in Croatian, "
            f"{en_top} in English (lines {croatian['lines']} and {english['lines']})"
        )
