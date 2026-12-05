"""Steps for languages.feature: the /en/ twins, the switch, the suggestion
line, alternates, the admin's language and the sitemap."""

import re

from behave import then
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


def _suggestion_lines(html: str) -> list[str]:
    return re.findall(r'<p class="notice language-line"[^>]*>.*?</p>', html, flags=re.S)


@then('the page is in English and its navigation reads "{a:Q}", "{b:Q}" and "{c:Q}"')
def step_page_in_english(context, a, b, c):
    p = visitor(context).page
    expect(p.locator("html")).to_have_attribute("lang", "en")
    nav = p.get_by_role("navigation", name="Main navigation")
    for text in (a, b, c):
        expect(nav.get_by_role("link", name=text, exact=True)).to_be_visible()


@then('its footer links to the Croatian home page, named "{name:Q}"')
def step_footer_links_croatian(context, name):
    link = visitor(context).page.locator("footer a.language-switch")
    expect(link).to_have_text(name)
    expect(link).to_have_attribute("href", "/")
    expect(link).to_have_attribute("lang", "hr")
    expect(link).to_have_attribute("hreflang", "hr")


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
    "a browser that prefers {wanted} sees on the {language} page of "
    '"{label:Q}" one line in {offered} that links to its {other} page'
)
def step_sees_line(context, wanted, language, label, offered, other):
    response = web.get(_page_url(context, language, label), {"Accept-Language": PREFERS[wanted]})
    assert response.status == 200, f"The page answered {response.status}"
    lines = _suggestion_lines(response.text)
    assert len(lines) == 1, f"Expected one suggestion line, found {lines}"
    code = LANG_CODES[offered]
    target = _page_url(context, other, label).removeprefix(context.base_url)
    assert f'lang="{code}"' in lines[0], f"The line is not marked {code}: {lines[0]}"
    assert f'href="{target}"' in lines[0], f"The line does not link to {target}: {lines[0]}"


@then('a browser that prefers {wanted} sees no such line on the {language} page of "{label:Q}"')
def step_sees_no_line(context, wanted, language, label):
    response = web.get(_page_url(context, language, label), {"Accept-Language": PREFERS[wanted]})
    assert response.status == 200, f"The page answered {response.status}"
    assert not _suggestion_lines(response.text), "A suggestion line is shown"


@then('both pages of "{label:Q}" say they vary with the browser\'s language')
def step_vary(context, label):
    for language in ("Croatian", "English"):
        url = _page_url(context, language, label)
        vary = web.get(url).headers.get("vary", "")
        assert "accept-language" in vary.lower(), f"{url} sends Vary: {vary!r}"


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
