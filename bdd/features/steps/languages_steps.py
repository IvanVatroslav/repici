"""Steps for languages.feature: the /en/ twins, the switch, alternates, the
admin's language and the sitemap."""

import re
from http import HTTPStatus

from behave import then, when
from playwright.sync_api import expect
from support import web
from support.scenario import PRINTED_CODE_LENGTH, page, person, report, visitor

PREFERS = {"English": "en-GB,en;q=0.9", "Croatian": "hr-HR,hr;q=0.9,en;q=0.5"}
LANG_CODES = {"English": "en", "Croatian": "hr"}
NOINDEX = "noindex"
# Every screen of these steps is this tall; they measure only the header.
SCREEN_HEIGHT = 800
# How far past the margin the switch may end: rounding, not overflow.
EDGE_TOLERANCE_PX = 0.5
# The places of "Karta" and "Hitno" in ITEMS.
MAP_ITEM = 2
URGENT_ITEM = 3
# How much a failed sweep lists.
SHOWN_MOVES = 4
SHOWN_PROBLEMS_PER_WIDTH = 3


def _english(url: str, base: str) -> str:
    return url.replace(base, base + "/en", 1)


def _page_url(context, language: str, label: str) -> str:
    croatian = report(context, label).url
    return _english(croatian, context.base_url) if language == "English" else croatian


def _html_lang(html: str) -> str:
    found = re.search(r'<html[^>]*\blang="([^"]*)"', html)
    assert found, "The page has no <html lang>"
    return found.group(1)


def _language_links(html: str) -> list[str]:
    """The page's links that name the language they lead to: the switch, and
    before the owner's decision of 5 December 2026 the suggestion line and
    the footer's link too."""
    return re.findall(r"<a\b[^>]*\bhreflang=[^>]*>.*?</a>", html, flags=re.S)


# Where the header's parts sit; they share one line when their boxes overlap
# vertically, and the page does not scroll sideways.
HEADER_LINE = """() => {
  const box = s => document.querySelector(s).getBoundingClientRect();
  const parts = [box('header .brand'), box('header nav'), box('header .language-switch')];
  const top = Math.max(...parts.map(r => r.top));
  const bottom = Math.min(...parts.map(r => r.bottom));
  return {sharesLine: top < bottom, scrollWidth: document.documentElement.scrollWidth,
          width: window.innerWidth, header: document.querySelector('header').offsetHeight,
          right: Math.max(...parts.map(r => r.right))};
}"""


@then('the page is in English and its navigation reads "{a:Q}", "{b:Q}" and "{c:Q}"')
def step_page_in_english(context, a, b, c):
    p = visitor(context).page
    expect(p.locator("html")).to_have_attribute("lang", "en")
    nav = p.get_by_role("navigation", name="Main navigation")
    for text in (a, b, c):
        expect(nav.get_by_role("link", name=text, exact=True)).to_be_visible()


@then('its header offers the Croatian home page as "{code:Q}", named "{name:Q}"')
def step_header_offers_croatian(context, code, name):
    link = visitor(context).page.locator("header").get_by_role("link", name=name, exact=True)
    expect(link).to_have_text(code)
    expect(link).to_have_attribute("href", "/")
    expect(link).to_have_attribute("lang", "hr")
    expect(link).to_have_attribute("hreflang", "hr")


@when('{who:Person} opens the {language} report page of "{label:Q}" on a screen {width:N} px wide')
def step_open_at_width(context, who, language, label, width):
    p = page(context, who)
    p.set_viewport_size({"width": width, "height": SCREEN_HEIGHT})
    p.goto(_page_url(context, language, label))


@then('the page has one link to the other language, "{code:Q}" in the header, named "{name:Q}"')
def step_one_language_link(context, code, name):
    p = page(context, "he")
    expect(p.locator("a[hreflang]")).to_have_count(1)
    link = p.locator("header a[hreflang]")
    expect(link).to_be_visible()
    expect(link).to_have_text(code)
    expect(link).to_have_attribute("hreflang", code.lower())
    expect(link).to_have_attribute("lang", code.lower())
    expect(p.get_by_role("link", name=name, exact=True)).to_have_count(1)


# Widths the sweep visits: every 10 px of a phone, the common phones, then
# a tablet and desks. The phone widths run in a browser that behaves as a
# phone, whose viewport grows to fit content wider than the screen.
PHONE_WIDTHS = sorted(
    {*range(320, 481, 10), 339, 359, 375, 384, 390, 393, 399, 412, 414, 428, 430, 479}
)
DESK_WIDTHS = [600, 768, 1024, 1280]
SWEPT_PAGES = {
    "the home page": "/",
    "the list of reports": "/oglasi/",
    "the map": "/oglasi/karta/",
}
EMERGENCY_PAGE = {"the emergency page": "/hitno/"}
HEADER_HEIGHT_MAX = 66
# Where the reading column (44rem plus the margins) gets narrower than the
# content, so its h1 leaves the brand's edge.
READING_COLUMN_FROM = 768
TAP_HEIGHT_MIN = 44
BRAND_GAP_MIN = 16
LABEL_GAP_MIN = 14
# Below this width the brand may be its mark alone (site.css).
NAME_SHOWN_FROM = 360
# With "Hitno" (last), "Karta" is in the header from this width (site.css);
# without it, at every width.
MAP_ITEM_FROM = 768
ITEMS = {
    "Croatian": ["Objavi oglas", "Oglasi", "Karta", "Hitno"],
    "English": ["Post a report", "Reports", "Map", "Urgent"],
}
FIRST_ITEM = {"Croatian": "Objavi oglas", "English": "Post a report"}

# The chrome's measures. The header's parts keep their whole box. In the
# footer, whose words may differ in width, every text line and link keeps
# its left edge and top, and the footer its height. The rest is what the
# header must be at any width.
CHROME = """async () => {
  // The same half pixel of rounding as EDGE_TOLERANCE_PX.
  const EDGE_TOLERANCE_PX = 0.5;
  await document.fonts.ready;
  const whole = s => [...document.querySelectorAll(s)].map(el => {
    const b = el.getBoundingClientRect();
    return {"left edge": b.left, "top": b.top, "width": b.width, "height": b.height}; });
  const footer = document.querySelector('footer').getBoundingClientRect();
  const placed = s => [...document.querySelectorAll(s)].map(el => {
    const b = el.getBoundingClientRect();
    return {"left edge": b.left - footer.left, "top": b.top - footer.top}; });
  const box = s => document.querySelector(s).getBoundingClientRect();
  const textOf = node => {
    const range = document.createRange();
    range.selectNodeContents(node);
    return range.getBoundingClientRect(); };
  const textBox = s => textOf(document.querySelector(s).firstChild);
  const unclipped = el =>
    el.getBoundingClientRect().width > 1 && getComputedStyle(el).clipPath === 'none';
  const shown = a => {
    const seen = [...a.querySelectorAll('.nav-full, .nav-short')].find(unclipped);
    return seen ? seen.firstChild : a.firstChild; };
  const parts = [box('header .brand'), box('header nav'), box('header .language-switch')];
  // "Karta" is not drawn below 48rem: only the items a visitor sees count.
  const items = [...document.querySelectorAll('header .nav a')]
    .filter(a => a.getClientRects().length);
  const targets = [...items, document.querySelector('header .language-switch')];
  const inner = document.querySelector('.header-inner');
  const margin = parseFloat(getComputedStyle(inner).paddingRight);
  const name = document.querySelector('header .brand-name');
  const nameShown = unclipped(name)
    && name.getBoundingClientRect().right <= box('header .brand').right + EDGE_TOLERANCE_PX;
  const words = items.map(a => textOf(shown(a)));
  words.push(textBox('header .language-switch'));
  const brandEnd = nameShown ? textOf(name.firstChild).right : box('header .brand-mark').right;
  const address = document.querySelector('footer a[href^="mailto:"]');
  const addressLine = parseFloat(getComputedStyle(address).lineHeight);
  return {
    places: {"the brand": whole('header .brand'), "a navigation item": whole('header .nav a'),
             "the language switch": whole('header .language-switch'),
             "the footer": [{"height": footer.height}],
             "a footer line or link": placed('footer p, footer li, footer a')},
    documentWidth: document.documentElement.scrollWidth,
    margin,
    switchRight: box('header .language-switch').right,
    brandLeft: box('header .brand').left,
    headingLeft: box('main h1').left,
    // A page in the centred reading column (the emergency page) starts its
    // h1 at the column's edge on a desk, not at the brand's.
    readingColumn: !!document.querySelector('main h1').closest('.wrap-reading'),
    switchTextRight: textBox('header .language-switch').right,
    contentRight: inner.getBoundingClientRect().right - margin,
    nameShown,
    gapAfterBrand: words[0].left - brandEnd,
    labelGaps: words.slice(1).map((w, i) => w.left - words[i].right),
    oneLine: Math.max(...parts.map(r => r.top)) < Math.min(...parts.map(r => r.bottom)),
    headerHeight: document.querySelector('header').offsetHeight,
    lowestTarget: Math.min(...targets.map(a => a.getBoundingClientRect().height)),
    addressLines: Math.round(address.getBoundingClientRect().height / addressLine),
  };
}"""


def _item_names(p) -> list[str]:
    """The header's visible items, by the names a screen reader hears."""
    links = p.get_by_role("navigation", name=re.compile("^(Glavna navigacija|Main navigation)$"))
    return links.get_by_role("link").evaluate_all(
        "links => links.map(a => a.getAttribute('aria-label') || "
        "(a.querySelector('.nav-full') || a).firstChild.textContent.trim())"
    )


def _misfits(found: dict, width: int) -> list[str]:
    """What is wrong with the header at this width, in words."""
    wrong = []
    if found["documentWidth"] > width:
        wrong.append(f"the page is {found['documentWidth']} px wide")
    if found["switchRight"] > width - found["margin"] + EDGE_TOLERANCE_PX:
        wrong.append(f"the switch ends at {found['switchRight']:.1f}, past the margin")
    if not found["oneLine"] or found["headerHeight"] > HEADER_HEIGHT_MAX:
        wrong.append(f"the header is not one line ({found['headerHeight']} px)")
    if found["lowestTarget"] < TAP_HEIGHT_MIN:
        wrong.append(f"a tap target is {found['lowestTarget']:.1f} px tall")
    lined_up = not found["readingColumn"] or found["documentWidth"] < READING_COLUMN_FROM
    if lined_up and abs(found["brandLeft"] - found["headingLeft"]) > 1:
        wrong.append(
            f"the brand starts at {found['brandLeft']:.1f}, the h1 at {found['headingLeft']:.1f}"
        )
    if abs(found["switchTextRight"] - found["contentRight"]) > 1:
        wrong.append(
            f"the switch's code ends at {found['switchTextRight']:.1f}, "
            f"the content at {found['contentRight']:.1f}"
        )
    if width >= NAME_SHOWN_FROM and not found["nameShown"]:
        wrong.append("the site's name is not seen")
    if found["gapAfterBrand"] < BRAND_GAP_MIN:
        wrong.append(f"the first item starts {found['gapAfterBrand']:.1f} px after the brand")
    gaps = found["labelGaps"]
    if min(gaps) < LABEL_GAP_MIN or max(gaps) > 2 * min(gaps):
        listed = ", ".join(f"{g:.1f}" for g in gaps)
        wrong.append(f"the gaps between the header's words are {listed}")
    # The suite's CONTACT_EMAIL has 24 characters (bdd/run.py): never broken.
    if found["addressLines"] != 1:
        wrong.append(f"the contact address takes {found['addressLines']} lines")
    return wrong


def _moved(croatian: dict, english: dict) -> list[str]:
    """What sits more than 1 px apart in the two languages."""
    moved = []
    for part, boxes in croatian.items():
        if len(boxes) != len(english[part]):
            moved.append(f"{part}: {len(boxes)} in Croatian, {len(english[part])} in English")
            continue
        for number, (here, there) in enumerate(zip(boxes, english[part], strict=True), start=1):
            moved += [
                f"{part} {number}: {what} {value:.1f}/{there[what]:.1f}"
                for what, value in here.items()
                if abs(value - there[what]) > 1
            ]
    return moved


def _wanted_items(language: str, width: int, with_urgent: bool) -> list[str]:
    urgent, karta = ITEMS[language][URGENT_ITEM], ITEMS[language][MAP_ITEM]
    if not with_urgent:
        return [i for i in ITEMS[language] if i != urgent]
    return [i for i in ITEMS[language] if width >= MAP_ITEM_FROM or i != karta]


@when(
    "{who:Person} opens the home page, the list of reports, the map and the emergency "
    "page in Croatian and in English at every width from 320 to 1280 px"
)
def step_sweep_with_urgent(context, who):
    _sweep(context, who, {**SWEPT_PAGES, **EMERGENCY_PAGE})


@when(
    "{who:Person} opens the home page, the list of reports and the map in Croatian "
    "and in English at every width from 320 to 1280 px"
)
def step_sweep_without_urgent(context, who):
    _sweep(context, who, SWEPT_PAGES)


def _sweep(context, who, pages):
    someone = person(context, who)
    problems = context.sweep_problems = {}
    seen_items = context.sweep_items = {}
    for widths, phone in ((PHONE_WIDTHS, True), (DESK_WIDTHS, False)):
        viewport = {"width": widths[0], "height": SCREEN_HEIGHT}
        p = context.cast.new_browser(someone, viewport=viewport, phone=phone)
        for width in widths:
            p.set_viewport_size({"width": width, "height": SCREEN_HEIGHT})
            for name, path in pages.items():
                found = {}
                for language, prefix in (("Croatian", ""), ("English", "/en")):
                    p.goto(f"{context.base_url}{prefix}{path}")
                    found[language] = p.evaluate(CHROME)
                    wrongs = _misfits(found[language], width)
                    full = FIRST_ITEM[language]
                    first = p.locator("header .nav li:first-child")
                    if first.get_by_role("link", name=full, exact=True).count() != 1:
                        wrongs.append(f'the first item is not named "{full}"')
                    seen_items[(width, name, language)] = _item_names(p)
                    for wrong in wrongs:
                        problems.setdefault(width, []).append(f"{name} in {language}: {wrong}")
                moved = _moved(found["Croatian"]["places"], found["English"]["places"])
                if moved:
                    problems.setdefault(width, []).append(
                        f"{name} moves between languages: " + "; ".join(moved[:SHOWN_MOVES])
                    )


SWEEP_CLEAN = (
    "at every width the header is one line inside its margins on a page no wider "
    "than the screen, lined up with the page's content, the site's name seen from "
    "360 px, {items}, its first "
    "item at least 16 px from the brand and named in full, its "
    "words at least 14 px apart and no gap more than twice another, its tap targets "
    "at least 44 px tall, the contact address one line, and nothing in the header "
    "or the footer moves between the languages"
)


@then(SWEEP_CLEAN.format(items='"Karta" among its items from 768 px and "Hitno" last'))
def step_sweep_clean_with_urgent(context):
    _sweep_clean(context, with_urgent=True)


@then(SWEEP_CLEAN.format(items='"Karta" among its items at every width and no "Hitno"'))
def step_sweep_clean_without_urgent(context):
    _sweep_clean(context, with_urgent=False)


def _sweep_clean(context, with_urgent):
    problems = context.sweep_problems
    for (width, name, language), seen in context.sweep_items.items():
        wanted = _wanted_items(language, width, with_urgent)
        if seen != wanted:
            problems.setdefault(width, []).append(
                f"{name} in {language}: the items are {seen}, not {wanted}"
            )
    assert not problems, f"Wrong at {sorted(problems)} px: " + " | ".join(
        f"{width}: {'; '.join(found[:SHOWN_PROBLEMS_PER_WIDTH])}"
        for width, found in sorted(problems.items())
    )


@then("the header's brand, navigation and language switch sit on one line")
def step_header_one_line(context):
    p = page(context, "he")
    found = p.evaluate(HEADER_LINE)
    # The screen's width, not innerWidth: a phone's browser widens the
    # layout to fit what overflows.
    screen = p.viewport_size["width"]
    assert found["sharesLine"], f"The header's parts do not share a line: {found}"
    assert found["header"] <= HEADER_HEIGHT_MAX, f"The header is {found['header']} px tall: {found}"
    assert found["scrollWidth"] <= screen, f"The page is wider than {screen} px: {found}"
    assert found["right"] <= screen, f"The switch runs off the {screen} px screen: {found}"


@then('{who:Person} is on the {language} page of "{label:Q}"')
def step_on_page(context, who, language, label):
    p = page(context, who)
    expect(p).to_have_url(_page_url(context, language, label))
    expect(p.locator("html")).to_have_attribute("lang", LANG_CODES[language])
    expect(p.get_by_role("heading", level=1)).to_be_visible()


@then("the page gives the report's date with the month's name, as in \"{example:Q}\"")
def step_date_with_month(context, example):
    when = page(context, context.last_person).locator(".detail-when time").inner_text()
    months = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
    assert re.search(rf"\b\d{{1,2}} (?:{months}) at \d\d:\d\d$", when), (
        f"The date reads {when!r}, not like {example!r}"
    )


@then('the short address of "{label:Q}" under /en/ opens its English page')
def step_short_english(context, label):
    p = visitor(context).page
    p.goto(
        f"{context.base_url}/en/{report(context, label).public_id[:PRINTED_CODE_LENGTH].upper()}"
    )
    expect(p).to_have_url(_page_url(context, "English", label))
    expect(p.locator("html")).to_have_attribute("lang", "en")


@then('the printed short address of "{label:Q}" opens its Croatian page')
def step_short_croatian(context, label):
    p = visitor(context).page
    p.goto(f"{context.base_url}/{report(context, label).public_id[:PRINTED_CODE_LENGTH].upper()}")
    expect(p).to_have_url(_page_url(context, "Croatian", label))
    expect(p.locator("html")).to_have_attribute("lang", "hr")


@then(
    "a browser that prefers {wanted} finds one link to the other language "
    'on the {language} page of "{label:Q}"'
)
def step_one_link_whatever_preferred(context, wanted, language, label):
    response = web.get(_page_url(context, language, label), {"Accept-Language": PREFERS[wanted]})
    assert response.status == HTTPStatus.OK, f"The page answered {response.status}"
    links = _language_links(response.text)
    assert len(links) == 1, f"Expected only the switch, found {links}"
    assert 'class="language-switch"' in links[0], f"The one link is not the switch: {links[0]}"


@then(
    'the Croatian and the English page of "{label:Q}" name both addresses as '
    "alternates, the Croatian one as the default, and themselves as canonical"
)
def step_alternates(context, label):
    croatian = _page_url(context, "Croatian", label)
    english = _page_url(context, "English", label)
    expected = {
        f'<link rel="alternate" hreflang="hr" href="{croatian}">',
        f'<link rel="alternate" hreflang="en" href="{english}">',
        f'<link rel="alternate" hreflang="x-default" href="{croatian}">',
    }
    for own in (croatian, english):
        html = web.get(own).text
        found = set(re.findall(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">', html))
        assert found == expected, f"{own} names the alternates {sorted(found)}"
        canonicals = re.findall(r'<link rel="canonical" href="([^"]*)">', html)
        assert canonicals == [own], f"{own} names the canonical {canonicals}"


@then("a browser that prefers English sees the administration's sign-in page in Croatian")
def step_admin_croatian(context):
    response = web.get(f"{context.base_url}/admin/login/", {"Accept-Language": PREFERS["English"]})
    assert response.status == HTTPStatus.OK, f"The sign-in page answered {response.status}"
    assert _html_lang(response.text) == "hr", f"The sign-in page is in {_html_lang(response.text)}"
    assert "Korisničko ime" in response.text, "The sign-in page does not say Korisničko ime"


@then('the sitemap lists the English page of "{label:Q}" with its Croatian page as the alternate')
def step_sitemap_english(context, label):
    response = web.get(f"{context.base_url}/sitemap.xml")
    assert response.status == HTTPStatus.OK, f"/sitemap.xml answered {response.status}"
    english = _page_url(context, "English", label)
    croatian = _page_url(context, "Croatian", label)
    entries = re.findall(r"<url>(.*?)</url>", response.text, flags=re.S)
    entry = next((e for e in entries if f"<loc>{english}</loc>" in e), None)
    assert entry, f"{english} is missing from the sitemap"
    assert f'hreflang="hr" href="{croatian}"' in entry, f"No Croatian alternate in {entry}"


@then('search engines may index the English page of "{label:Q}"')
def step_english_indexable(context, label):
    url = _page_url(context, "English", label)
    response = web.get(url)
    assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
    assert response.headers.get("x-robots-tag") is None, f"{url} asks not to be indexed"


@then("search engines are asked not to index {who:Person}'s English manage page")
def step_english_manage_noindex(context, who):
    someone = person(context, who)
    url = _english(report(context).manage_url, context.base_url)
    # With the owner's cookie, so it is the manage page and not the refusal.
    response = page(context, who).request.get(url)
    assert response.status == HTTPStatus.OK, (
        f"{someone.name}'s manage page answered {response.status}"
    )
    assert _html_lang(response.text()) == "en", f"{url} is not in English"
    robots = response.headers.get("x-robots-tag")
    assert robots == NOINDEX, f"{url} sends X-Robots-Tag {robots!r}"
