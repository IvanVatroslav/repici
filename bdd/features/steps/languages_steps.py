"""Steps for languages.feature: the /en/ twins, the switch, alternates, the
admin's language and the sitemap."""

import re

from behave import then, when
from playwright.sync_api import expect
from support import web
from support.scenario import page, person, report, visitor

PREFERS = {"English": "en-GB,en;q=0.9", "Croatian": "hr-HR,hr;q=0.9,en;q=0.5"}
LANG_CODES = {"English": "en", "Croatian": "hr"}
NOINDEX = "noindex"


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
    p.set_viewport_size({"width": width, "height": 800})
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


# The chrome's boxes: [left, top, width, height] each, the footer's by left edge only.
CHROME_BOXES = """async () => {
  await document.fonts.ready;
  const boxes = s => [...document.querySelectorAll(s)].map(el => {
    const b = el.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; });
  return {"the brand": boxes('header .brand'), "a navigation item": boxes('header .nav a'),
          "the language switch": boxes('header .language-switch'),
          "the footer's brand block": boxes('footer .footer-about').map(b => b.slice(0, 1)),
          "a footer group": boxes('footer .footer-group').map(b => b.slice(0, 1))};
}"""
WHAT = ("left edge", "top", "width", "height")


@when(
    "{who:Person} measures the list of reports in Croatian and in English "
    "on a screen {width:N} px wide"
)
def step_measure_both(context, who, width):
    p = page(context, who)
    p.set_viewport_size({"width": width, "height": 800})
    context.chrome = {}
    for language, prefix in (("Croatian", ""), ("English", "/en")):
        p.goto(f"{context.base_url}{prefix}/oglasi/")
        context.chrome[language] = p.evaluate(CHROME_BOXES)


@then(
    "the brand, each navigation item, the language switch and the footer's "
    "groups sit within 1 px of the same place in both"
)
def step_chrome_still(context):
    croatian, english = context.chrome["Croatian"], context.chrome["English"]
    moved = []
    for part, boxes in croatian.items():
        assert boxes and len(boxes) == len(english[part]), f"{part}: {boxes} and {english[part]}"
        for number, (here, there) in enumerate(zip(boxes, english[part], strict=True), start=1):
            # The footer's boxes carry only their left edge.
            for what, a, b in zip(WHAT, here, there, strict=False):
                if abs(a - b) > 1:
                    moved.append(f"{part} {number}: {what} {a:.1f} in Croatian, {b:.1f} in English")
    assert not moved, "Moved between languages: " + "; ".join(moved)


@then("the header's brand, navigation and language switch sit on one line")
def step_header_one_line(context):
    p = page(context, "he")
    found = p.evaluate(HEADER_LINE)
    # The screen's width, not innerWidth: a phone's browser widens the
    # layout to fit what overflows.
    screen = p.viewport_size["width"]
    assert found["sharesLine"], f"The header's parts do not share a line: {found}"
    assert found["header"] <= 66, f"The header is {found['header']} px tall: {found}"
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
    p.goto(f"{context.base_url}/en/{report(context, label).public_id[:6].upper()}")
    expect(p).to_have_url(_page_url(context, "English", label))
    expect(p.locator("html")).to_have_attribute("lang", "en")


@then('the printed short address of "{label:Q}" opens its Croatian page')
def step_short_croatian(context, label):
    p = visitor(context).page
    p.goto(f"{context.base_url}/{report(context, label).public_id[:6].upper()}")
    expect(p).to_have_url(_page_url(context, "Croatian", label))
    expect(p.locator("html")).to_have_attribute("lang", "hr")


@then(
    "a browser that prefers {wanted} finds one link to the other language "
    'on the {language} page of "{label:Q}"'
)
def step_one_link_whatever_preferred(context, wanted, language, label):
    response = web.get(_page_url(context, language, label), {"Accept-Language": PREFERS[wanted]})
    assert response.status == 200, f"The page answered {response.status}"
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
    assert response.status == 200, f"The sign-in page answered {response.status}"
    assert _html_lang(response.text) == "hr", f"The sign-in page is in {_html_lang(response.text)}"
    assert "Korisničko ime" in response.text, "The sign-in page does not say Korisničko ime"


@then('the sitemap lists the English page of "{label:Q}" with its Croatian page as the alternate')
def step_sitemap_english(context, label):
    response = web.get(f"{context.base_url}/sitemap.xml")
    assert response.status == 200, f"/sitemap.xml answered {response.status}"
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
    assert response.status == 200, f"{url} answered {response.status}"
    assert response.headers.get("x-robots-tag") is None, f"{url} asks not to be indexed"


@then("search engines are asked not to index {who:Person}'s English manage page")
def step_english_manage_noindex(context, who):
    someone = person(context, who)
    url = _english(report(context).manage_url, context.base_url)
    # With the owner's cookie, so it is the manage page and not the refusal.
    response = page(context, who).request.get(url)
    assert response.status == 200, f"{someone.name}'s manage page answered {response.status}"
    assert _html_lang(response.text()) == "en", f"{url} is not in English"
    robots = response.headers.get("x-robots-tag")
    assert robots == NOINDEX, f"{url} sends X-Robots-Tag {robots!r}"
