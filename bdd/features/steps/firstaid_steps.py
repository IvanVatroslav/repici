"""Steps for firstaid.feature: the first-aid list, its search and its entries."""

import re
from http import HTTPStatus
from urllib.parse import parse_qs, urlsplit

from behave import given, then, when
from playwright.sync_api import expect
from support import curated, first_aid, ui, web
from support.scenario import page

# The vet tile's heading is an h2.
TILE_HEADING_LEVEL = 2
# Enough of the first line of an editor's note to find it on the page.
NOTE_PREFIX_CHARS = 60

ENGLISH = "/en"
NOINDEX = "noindex"


def _quoted(text: str) -> list[str]:
    return re.findall(r'"([^"]*)"', text)


# --- Filling the list -------------------------------------------------------------


@given("the first-aid drafts are loaded")
def step_drafts_loaded(context):
    first_aid.load(context, list(first_aid.drafts().values()))


@given('the first-aid entry "{slug:Q}" is published as compared with its sources')
@given("the first-aid entries {slugs} are published as compared with their sources")
def step_checked(context, slug=None, slugs=None):
    drafts = first_aid.drafts()
    chosen = [slug] if slug else _quoted(slugs)
    first_aid.load(context, [first_aid.checked(drafts[name]) for name in chosen])


@given(
    'the first-aid entry "{slug:Q}" is published as compared with its sources, '
    "without its English text"
)
def step_checked_without_english(context, slug):
    record = first_aid.without_english(first_aid.drafts()[slug])
    first_aid.load(context, [first_aid.checked(record)])


@given("all the first-aid drafts are published as compared with their sources")
def step_all_checked(context):
    first_aid.load(context, [first_aid.checked(r) for r in first_aid.drafts().values()])


@given('a vet has read and published the first-aid entry "{slug:Q}"')
def step_vet_read(context, slug):
    record = first_aid.drafts()[slug]
    first_aid.load(context, [record])
    first_aid.enter_vet_reading(
        page(context, "the editor"),
        context.cfg,
        context.base_url,
        first_aid.ADMIN_LIST_PATH,
        record["hr"]["name"],
    )


# --- Opening and searching ---------------------------------------------------------


@when("{who:Person} opens the first-aid list")
def step_open_list(context, who):
    page(context, who).goto(context.base_url + first_aid.LIST_PATH)


@when("{who:Person} opens the English first-aid list")
def step_open_english_list(context, who):
    page(context, who).goto(context.base_url + ENGLISH + first_aid.LIST_PATH)


@when('{who:Person} opens the first-aid entry "{slug:Q}"')
def step_open_entry(context, who, slug):
    page(context, who).goto(context.base_url + first_aid.entry_path(slug))


@when('{who:Person} opens the English first-aid entry "{slug:Q}"')
def step_open_english_entry(context, who, slug):
    page(context, who).goto(context.base_url + ENGLISH + first_aid.entry_path(slug))


@when('{who:Person} searches the first-aid list for "{phrase:Q}"')
def step_search(context, who, phrase):
    p = page(context, who)
    p.goto(context.base_url + first_aid.LIST_PATH)
    p.get_by_role("searchbox").fill(phrase)
    ui.click_and_wait(p, p.get_by_role("button", name="Traži"))
    context.first_aid_phrase = phrase


@when('{who:Person} searches the English first-aid list for "{phrase:Q}"')
def step_search_english(context, who, phrase):
    p = page(context, who)
    p.goto(context.base_url + ENGLISH + first_aid.LIST_PATH)
    p.get_by_role("searchbox").fill(phrase)
    ui.click_and_wait(p, p.get_by_role("button", name="Search"))
    context.first_aid_phrase = phrase


@when('{who:Person} types "{phrase:Q}" into the first-aid search without pressing the button')
def step_type_live(context, who, phrase):
    p = page(context, who)
    p.get_by_role("searchbox").press_sequentially(phrase)
    context.first_aid_phrase = phrase
    # The script waits for a pause in typing, then swaps the results in.
    expect(p.locator("#aid-results .aid-found")).to_be_visible()


@when('{who:Person} types "{phrase:Q}" into the first-aid search and presses "{label:Q}"')
def step_type_and_press(context, who, phrase, label):
    p = page(context, who)
    p.get_by_role("searchbox").fill(phrase)
    ui.click_and_wait(p, p.get_by_role("button", name=label))
    context.first_aid_phrase = phrase


# --- What the pages show -----------------------------------------------------------


def _rows(p):
    return p.locator(".aid-row-name")


@then('the page says "{text:Q}"')
def step_page_says(context, text):
    p = page(context, "he")
    expect(p.locator("main")).to_contain_text(text)


@then('the list has only the entry "{name:Q}"')
@then("the list has the entries {names}")
def step_list_entries(context, name=None, names=None):
    p = page(context, "he")
    wanted = [name] if name else _quoted(names)
    expect(_rows(p)).to_have_text(wanted)


@then("the list has these entries under these kinds:")
def step_list_kinds(context):
    p = page(context, "he")
    for row in context.table:
        group = p.locator(".aid-group").filter(
            has=p.get_by_role("heading", name=row["kind"], exact=True)
        )
        entry = group.locator(".aid-row").filter(has_text=row["entry"])
        expect(entry).to_have_count(1)
        expect(entry.locator(".aid-animal")).to_have_text(row["animal"])
        expect(entry.locator(".aid-urgency")).to_have_text(row["urgency"])
    # The kinds are also jump links above the list.
    kinds = [row["kind"] for row in context.table]
    expect(p.locator(".aid-kinds a")).to_have_text(kinds)


@then('the first entry found is "{name:Q}"')
def step_first_found(context, name):
    p = page(context, "he")
    expect(p.locator(".aid-found .aid-row-name").first).to_have_text(name)


@then("the address of the page has the search in it")
def step_address_has_search(context):
    p = page(context, "he")
    expect(p).to_have_url(re.compile(r"\?q="))
    query = parse_qs(urlsplit(p.url).query)
    assert query.get("q") == [context.first_aid_phrase], f"The address is {p.url}"


@then("the page told screen readers how many entries it shows")
def step_status(context):
    browser_page = page(context, "he")
    shown = browser_page.locator("#aid-results .aid-row").count()
    assert shown > 0, "the search found nothing"
    expect(browser_page.locator("#aid-status[role=status]")).to_have_text(
        re.compile(rf"^Pronađen\w* {shown} rezultat\w*$")
    )


@then(
    'the first thing under the heading is "{title:Q}" with the link "{label:Q}" '
    "to the emergency page"
)
def step_vet_first(context, title, label):
    p = page(context, "he")
    tile = p.locator("main h1 + .aid-vet-first")
    expect(tile.get_by_role("heading", level=TILE_HEADING_LEVEL)).to_have_text(title)
    link = tile.get_by_role("link", name=label)
    expect(link).to_have_attribute("href", curated.EMERGENCY_PATH)
    # The page's one filled button.
    expect(p.locator("main .button-primary")).to_have_count(1)
    expect(link).to_have_class(re.compile(r"\bbutton-primary\b"))


@then('the vet tile says "{text:Q}" and nothing on the page links to the emergency page')
def step_vet_tile_without_places(context, text):
    p = page(context, "he")
    expect(p.locator("main h1 + .aid-vet-first")).to_contain_text(text)
    expect(p.locator(f'a[href$="{curated.EMERGENCY_PATH}"]')).to_have_count(0)


@then('the entry is marked "{urgency:Q}" and "{animal:Q}" before the box "{title:Q}"')
def step_entry_marks(context, urgency, animal, title):
    p = page(context, "he")
    expect(p.locator(".aid-meta .aid-urgency")).to_have_text(urgency)
    expect(p.locator(".aid-meta .aid-animal")).to_have_text(animal)
    order = p.locator(".aid-meta, .aid-vet-first h2").all_inner_texts()
    assert order[-1].strip() == title and urgency in order[0], f"The page's order is {order}"


@then("the entry shows no urgency, neither as a chip nor as a sentence")
def step_entry_no_urgency(context):
    p = page(context, "he")
    expect(p.locator(".aid-meta .aid-animal")).to_have_count(1)
    expect(p.locator(".aid-urgency, .aid-advice")).to_have_count(0)


@then("the entry has the parts {names}, in this order")
def step_entry_parts(context, names):
    p = page(context, "he")
    wanted = _quoted(names)
    headings = [h.strip() for h in p.locator("main h2").all_inner_texts()]
    shown = [h for h in headings if h in wanted]
    assert shown == wanted, f"The entry's headings are {headings}"


@then('under "{part:Q}" it says "{text:Q}"')
def step_under_part(context, part, text):
    p = page(context, "he")
    items = p.locator(f"xpath=//main//h2[normalize-space()='{part}']/following-sibling::ul[1]/li")
    expect(items.filter(has_text=text)).to_have_count(1)


@then("the sources link to {hosts} outside the site")
def step_sources(context, hosts):
    p = page(context, "he")
    links = p.locator(".aid-sources a")
    expect(links).to_have_text(_quoted(hosts))
    for href in links.evaluate_all("as => as.map(a => a.href)"):
        assert href.startswith("https://") and context.base_url not in href, href
    for rel in links.evaluate_all("as => as.map(a => a.rel)"):
        assert "noopener" in rel and "nofollow" in rel, rel


@then("the entry says a vet read it yesterday")
def step_read_yesterday(context):
    day = first_aid.yesterday()
    # Croatian dates read "4. 12. 2026" (core/dates.py).
    expected = f"Veterinar je ovo pročitao {day.day}. {day.month}. {day.year}."
    expect(page(context, "he").locator(".aid-read")).to_have_text(expected)


@then("the page offers no English twin")
def step_no_twin(context):
    p = page(context, "he")
    expect(p.locator('link[rel=alternate][hreflang="en"]')).to_have_count(0)
    switch = p.locator("a.language-switch").first
    expect(switch).to_have_attribute("href", "/en/")


# --- Where things exist ------------------------------------------------------------


def _off_url(context) -> str:
    off = context.cfg.short_expiry_url
    assert off, "This needs the second app instance (BDD_SHORT_EXPIRY_URL)"
    return off


@then('the first-aid list and the entry "{slug:Q}" exist where the section is on')
def step_exist_on(context, slug):
    for path in (first_aid.LIST_PATH, first_aid.entry_path(slug)):
        status = first_aid.status(context.base_url + path)
        assert status == HTTPStatus.OK, f"{path} answered {status}"


@then('the first-aid list and the entry "{slug:Q}" do not exist where the section is off')
def step_exist_off(context, slug):
    for path in (first_aid.LIST_PATH, first_aid.entry_path(slug), ENGLISH + first_aid.LIST_PATH):
        status = first_aid.status(_off_url(context) + path)
        assert status == HTTPStatus.NOT_FOUND, f"{path} answered {status} where the section is off"


@when("{who:Person} opens the home page where the section is switched off")
def step_home_off(context, who):
    page(context, who).goto(_off_url(context) + "/")


@then("{who:Person} sees no link to the first-aid section")
def step_no_link(context, who):
    p = page(context, who)
    ui.wait_for_page_without_error(p)
    expect(p.locator(f'a[href*="{first_aid.LIST_PATH}"]')).to_have_count(0)
    text = ui.visible_text(p)
    for name in ("Prva pomoć", "First aid"):
        assert name not in text, f"{p.url} still names the section"


@when("{who:Person} opens the privacy page")
def step_open_privacy(context, who):
    page(context, who).goto(context.base_url + "/privatnost/")


@when("{who:Person} opens the English home page")
def step_open_english_home(context, who):
    page(context, who).goto(context.base_url + ENGLISH + "/")


@then('{who:Person} sees no heading "{text:Q}"')
def step_no_heading(context, who, text):
    p = page(context, who)
    ui.wait_for_page_without_error(p)
    expect(p.get_by_role("heading", name=text)).to_have_count(0)


@then('the first-aid list and the entry "{slug:Q}" do not exist, in Croatian or in English')
def step_missing_everywhere(context, slug):
    for prefix in ("", ENGLISH):
        for path in (first_aid.LIST_PATH, first_aid.entry_path(slug)):
            status = first_aid.status(context.base_url + prefix + path)
            assert status == HTTPStatus.NOT_FOUND, f"{prefix}{path} answered {status}"


@then("the English first-aid list does not exist")
def step_english_list_missing(context):
    status = first_aid.status(context.base_url + ENGLISH + first_aid.LIST_PATH)
    assert status == HTTPStatus.NOT_FOUND, f"The English first-aid list answered {status}"


@then("the sitemap lists no first-aid page")
def step_sitemap_none(context):
    listed = [
        path for path in first_aid.sitemap_paths(context.base_url) if first_aid.LIST_PATH in path
    ]
    source = web.get(f"{context.base_url}/sitemap.xml").text
    assert not listed and first_aid.LIST_PATH not in source, f"The sitemap lists {listed}"


@then("the sitemap lists the first-aid list only in Croatian")
def step_sitemap_list_croatian(context):
    paths = first_aid.sitemap_paths(context.base_url)
    assert first_aid.LIST_PATH in paths, "The first-aid list is missing from the sitemap"
    source = web.get(f"{context.base_url}/sitemap.xml").text
    assert ENGLISH + first_aid.LIST_PATH not in source, "The sitemap names the English list"


@then("the sitemap where the section is off lists no first-aid page")
def step_sitemap_off(context):
    listed = [
        path for path in first_aid.sitemap_paths(_off_url(context)) if first_aid.LIST_PATH in path
    ]
    assert not listed, f"The sitemap lists {listed}"


@then('the sitemap lists the first-aid list and the entry "{slug:Q}", in Croatian and in English')
def step_sitemap_lists(context, slug):
    paths = first_aid.sitemap_paths(context.base_url)
    wanted = [first_aid.LIST_PATH, first_aid.entry_path(slug)]
    missing = [path for path in [*wanted, *(ENGLISH + p for p in wanted)] if path not in paths]
    assert not missing, f"Missing from the sitemap: {missing}"


@then('the sitemap does not list the entry "{slug:Q}"')
def step_sitemap_not_lists(context, slug):
    listed = [
        path
        for path in first_aid.sitemap_paths(context.base_url)
        if path.endswith(first_aid.entry_path(slug))
    ]
    assert not listed, f"The sitemap lists {listed}"


@then('the sitemap lists the entry "{slug:Q}" only in Croatian')
def step_sitemap_croatian_only(context, slug):
    paths = first_aid.sitemap_paths(context.base_url)
    path = first_aid.entry_path(slug)
    assert path in paths, f"{path} is missing from the sitemap"
    assert ENGLISH + path not in paths, f"The sitemap lists {ENGLISH + path}"
    source = web.get(f"{context.base_url}/sitemap.xml").text
    assert f"{ENGLISH}{path}" not in source, "The sitemap names the English address as an alternate"


@then('the entry "{slug:Q}" does not exist, in Croatian or in English')
def step_entry_missing(context, slug):
    for prefix in ("", ENGLISH):
        status = first_aid.status(context.base_url + prefix + first_aid.entry_path(slug))
        assert status == HTTPStatus.NOT_FOUND, (
            f"{prefix}{first_aid.entry_path(slug)} answered {status}"
        )


@then('the English entry "{slug:Q}" does not exist')
def step_english_missing(context, slug):
    status = first_aid.status(context.base_url + ENGLISH + first_aid.entry_path(slug))
    assert status == HTTPStatus.NOT_FOUND, f"The English entry answered {status}"


@then('the entry "{slug:Q}" exists')
def step_entry_exists(context, slug):
    status = first_aid.status(context.base_url + first_aid.entry_path(slug))
    assert status == HTTPStatus.OK, f"The entry answered {status}"


@then('search engines may index the first-aid list and the entry "{slug:Q}", in both languages')
def step_indexable(context, slug):
    for prefix in ("", ENGLISH):
        for path in (first_aid.LIST_PATH, first_aid.entry_path(slug)):
            response = web.get(context.base_url + prefix + path)
            assert response.status == HTTPStatus.OK, f"{prefix}{path} answered {response.status}"
            robots = response.headers.get("x-robots-tag")
            assert robots is None, f"{prefix}{path} sends X-Robots-Tag {robots!r}"


@then('search engines are asked not to index the first-aid search for "{phrase:Q}"')
def step_search_noindex(context, phrase):
    for prefix in ("", ENGLISH):
        response = web.get(f"{context.base_url}{prefix}{first_aid.LIST_PATH}?q={phrase}")
        assert response.status == HTTPStatus.OK, f"The search answered {response.status}"
        assert response.headers.get("x-robots-tag") == NOINDEX, "The search may be indexed"


# --- Links to the section -----------------------------------------------------------


@then('the footer links "{text:Q}" to the first-aid list')
def step_footer_link(context, text):
    link = page(context, "he").locator("footer").get_by_role("link", name=text, exact=True)
    expect(link).to_have_attribute("href", first_aid.LIST_PATH)


@then('the home page\'s line about injured animals links "{text:Q}" to the first-aid list')
def step_home_line(context, text):
    link = page(context, "he").locator(".hero-urgent").get_by_role("link", name=text, exact=True)
    expect(link).to_have_attribute("href", first_aid.LIST_PATH)


@then("the box about calling first links to the first-aid list")
def step_call_first_link(context):
    link = page(context, "he").locator(".call-first a")
    expect(link).to_have_attribute("href", first_aid.LIST_PATH)


# --- The staff's view of drafts ---------------------------------------------------


@when('{who:Person} opens the first-aid entry "{slug:Q}" where the section is switched off')
def step_open_entry_off(context, who, slug):
    page(context, who).goto(_off_url(context) + first_aid.entry_path(slug))


@then('the staff band says "{first:Q}"')
@then('the staff band says "{first:Q}" and "{second:Q}"')
def step_staff_band(context, first, second=None):
    p = page(context, "he")
    band = p.locator("main .status-band-staff")
    expect(band).to_have_count(1)
    expect(band.locator("p")).to_have_text([text for text in (first, second) if text])
    # The band stands at the top, before the page's heading.
    order = p.locator("main .status-band-staff, main h1").evaluate_all(
        "els => els.map(el => el.tagName)"
    )
    assert order[0] == "DIV", f"The band is not first: {order}"


@then("the page has no staff band")
def step_no_staff_band(context):
    p = page(context, "he")
    ui.wait_for_page_without_error(p)
    expect(p.locator(".status-band-staff")).to_have_count(0)


@then("the page says nothing about a vet having read it")
def step_no_vet_line(context):
    p = page(context, "he")
    expect(p.get_by_role("heading", level=1)).to_be_visible()
    expect(p.locator(".aid-read")).to_have_count(0)
    text = ui.visible_text(p)
    for words in ("Veterinar je ovo pročitao", "Read by a vet"):
        assert words not in text, f"{p.url} says {words!r}"


@then("no cache may keep the moderator's page and search engines are asked not to index it")
def step_staff_headers(context):
    p = page(context, "the moderator")
    # Fetched again with the moderator's cookies: the headers, not the page, say it.
    response = p.request.get(p.url)
    assert response.status == HTTPStatus.OK, f"{p.url} answered {response.status}"
    assert "no-store" in response.headers.get("cache-control", ""), response.headers
    assert response.headers.get("x-robots-tag") == NOINDEX, response.headers


def _row(p, name: str):
    row = p.locator(".aid-row").filter(
        # The whole name, then no letter: "\b" would never match after "(probni unos)".
        has=p.locator(".aid-row-name", has_text=re.compile(rf"^{re.escape(name)}(?!\w)"))
    )
    expect(row).to_have_count(1)
    return row


@then('the row "{name:Q}" is marked "{chip:Q}"')
def step_row_marked(context, name, chip):
    expect(_row(page(context, "he"), name).locator(".aid-draft")).to_have_text(chip)


@then('the row "{name:Q}" is not marked "{chip:Q}"')
def step_row_not_marked(context, name, chip):
    row = _row(page(context, "he"), name)
    expect(row.locator(".aid-draft")).to_have_count(0)
    assert chip not in row.inner_text(), f"The row {name!r} says {chip!r}"


@then('the row "{name:Q}" shows no urgency')
def step_row_no_urgency(context, name):
    row = _row(page(context, "he"), name)
    expect(row.locator(".aid-animal")).to_have_count(1)
    expect(row.locator(".aid-urgency")).to_have_count(0)


@then('the first entry found is the draft "{name:Q}"')
def step_first_found_draft(context, name):
    first = page(context, "he").locator(".aid-found .aid-row").first
    expect(first.locator(".aid-row-name")).to_contain_text(name)
    expect(first.locator(".aid-draft")).to_have_count(1)


@then(
    "the moderator's page has neither the editor's note nor the hidden search words of \"{slug:Q}\""
)
def step_staff_page_no_hidden_text(context, slug):
    p = page(context, "the moderator")
    source = p.content().lower()
    record = first_aid.drafts()[slug]
    # The draft itself is on the page, or the check proves nothing.
    expect(p.locator("main")).to_contain_text(record["hr"]["name"])
    shown = " ".join(
        " ".join(value) if isinstance(value, list) else value
        for language in ("hr", "en")
        for key, value in record[language].items()
        if key != "words"
    ).lower()
    hidden = [
        word
        for language in ("hr", "en")
        for word in record[language]["words"].lower().split()
        if word not in shown and word != slug
    ]
    assert hidden, f"every hidden search word of {slug!r} is also shown; the check proves nothing"
    found = [word for word in hidden if re.search(rf"\b{re.escape(word)}\b", source)]
    note = record["editor_note"].splitlines()[0][:NOTE_PREFIX_CHARS].lower()
    assert not found, f"Hidden search words on {p.url}: {found}"
    assert note not in source, f"The editor's note is on {p.url}"


# --- The administration ----------------------------------------------------------


def _moderator(context):
    return page(context, "the moderator")


def _open_entry_in_admin(p, base_url: str, name: str) -> None:
    p.goto(base_url + first_aid.ADMIN_LIST_PATH)
    ui.click_and_wait(p, p.locator("#result_list").get_by_role("link", name=name, exact=True))


@when('he ticks "{label:Q}" on the first-aid entry "{name:Q}" and saves it')
def step_admin_publish(context, label, name):
    p = _moderator(context)
    _open_entry_in_admin(p, context.base_url, name)
    p.get_by_label(label, exact=True).check()
    ui.click_and_wait(p, p.locator("input[name=_continue]"))
    context.first_aid_label = label


@when('he fills in yesterday as the day a vet read it, ticks "{label:Q}" and saves it')
def step_admin_publish_with_date(context, label):
    p = _moderator(context)
    p.get_by_label(first_aid.VET_DATE_LABEL, exact=True).fill(first_aid.yesterday().isoformat())
    p.get_by_label(label, exact=True).check()
    ui.click_and_wait(p, p.locator("input[name=_continue]"))
    expect(p.locator(".errornote")).to_have_count(0)


@then(
    "the page's source has neither the editor's note nor the hidden search words "
    'of "{slug:Q}", nor the draft "{draft:Q}"'
)
def step_no_hidden_text(context, slug, draft):
    response = web.get(context.checked_url)
    assert response.status == HTTPStatus.OK, f"{context.checked_url} answered {response.status}"
    source = response.text.lower()
    record = first_aid.drafts()[slug]
    shown = " ".join(
        " ".join(value) if isinstance(value, list) else value
        for language in ("hr", "en")
        for key, value in record[language].items()
        if key != "words"
    ).lower()
    hidden = [
        word
        for language in ("hr", "en")
        for word in record[language]["words"].lower().split()
        if word not in shown and word != "cokolada"
    ]
    assert hidden, f"every hidden search word of {slug!r} is also shown; the check proves nothing"
    found = [word for word in hidden if re.search(rf"\b{re.escape(word)}\b", source)]
    note = record["editor_note"].splitlines()[0][:NOTE_PREFIX_CHARS].lower()
    other = first_aid.drafts()[draft]
    drafts = [other["hr"]["name"].lower(), other["en"]["name"].lower()]
    assert not found, f"Hidden search words on {context.checked_url}: {found}"
    assert note not in source, f"The editor's note is on {context.checked_url}"
    assert not [name for name in drafts if name in source], f"The draft is on {context.checked_url}"


@then("the crawl reached the English first-aid list and every first-aid entry")
def step_crawl_reached_first_aid(context):
    reached = {re.sub(r"^https?://[^/]+", "", url).split("?")[0] for url in context.crawled}
    wanted = ["/en" + first_aid.LIST_PATH] + [
        "/en" + first_aid.entry_path(slug) for slug in first_aid.drafts()
    ]
    missing = [path for path in wanted if path not in reached]
    assert not missing, f"The crawl did not reach {missing}"


@when(
    'he fills in yesterday as the day it was compared with its sources, ticks "{label:Q}" '
    "and saves it"
)
def step_admin_publish_checked(context, label):
    p = _moderator(context)
    p.get_by_label(first_aid.CHECKED_DATE_LABEL, exact=True).fill(first_aid.yesterday().isoformat())
    p.get_by_label(label, exact=True).check()
    ui.click_and_wait(p, p.locator("input[name=_continue]"))
    expect(p.locator(".errornote")).to_have_count(0)


# --- How an entry is known -----------------------------------------------------------


def _says_from_sources(context, sentence: str) -> None:
    p = page(context, "he")
    expect(p.locator(".aid-read")).to_have_text(sentence)
    text = ui.visible_text(p)
    for words in ("Veterinar je ovo pročitao", "Read by a vet"):
        assert words not in text, f"{p.url} says {words!r}"


@then("the entry says it was put together from its sources and no vet has read it")
def step_from_sources(context):
    _says_from_sources(context, first_aid.FROM_SOURCES)


@then("the English entry says it was put together from its sources and no vet has read it")
def step_from_sources_english(context):
    _says_from_sources(context, first_aid.FROM_SOURCES_EN)


# --- The loader ----------------------------------------------------------------------


REFUSED_RECORDS = {
    "says a vet read it": lambda record: {
        **record,
        "vet_read_on": first_aid.yesterday().isoformat(),
    },
    "says only that it is published": lambda record: {**record, "published": True},
}


@when('a first-aid file whose entry "{slug:Q}" {what} is loaded, the loader refuses it')
def step_loader_refuses(context, slug, what):
    record = REFUSED_RECORDS[what](first_aid.drafts()[slug])
    try:
        output = first_aid.run_loader(context, "load_first_aid", [record])
    except AssertionError as refused:
        assert "not valid" in str(refused), f"The loader failed for another reason: {refused}"
        return
    raise AssertionError(f"The loader accepted the file: {output}")


def _renamed(slug: str, name: str) -> dict:
    record = first_aid.drafts()[slug]
    return {**record, "hr": {**record["hr"], "name": name}}


@given(
    'the first-aid file is loaded with the name of "{first:Q}" as "{first_name:Q}" '
    'and of "{second:Q}" as "{second_name:Q}"'
)
def step_load_renamed(context, first, first_name, second, second_name):
    first_aid.load(context, [_renamed(first, first_name), _renamed(second, second_name)])


@when('he saves the first-aid entry "{name:Q}" in the administration without changing it')
def step_admin_save_unchanged(context, name):
    p = _moderator(context)
    _open_entry_in_admin(p, context.base_url, name)
    ui.click_and_wait(p, p.locator("input[name=_continue]"))
    expect(p.locator(".errornote")).to_have_count(0)


REPLACE_DRAFTS = "--replace-drafts"


@when(
    "the first-aid file is loaded again with --replace-drafts, the names of {slugs} "
    'ending in "{suffix:Q}"'
)
def step_reload_replacing(context, slugs, suffix):
    drafts = first_aid.drafts()
    records = [_renamed(slug, f"{drafts[slug]['hr']['name']}, {suffix}") for slug in _quoted(slugs)]
    first_aid.load(context, records, REPLACE_DRAFTS)


@when(
    'the first-aid file is loaded again without --replace-drafts, the name of "{slug:Q}" '
    'ending in "{suffix:Q}"'
)
def step_reload_keeping(context, slug, suffix):
    name = first_aid.drafts()[slug]["hr"]["name"]
    first_aid.load(context, [_renamed(slug, f"{name}, {suffix}")])


@then('the first-aid entry "{slug:Q}" is named "{name:Q}" in the administration')
def step_named_in_admin(context, slug, name):
    p = _moderator(context)
    p.goto(f"{context.base_url}{first_aid.ADMIN_LIST_PATH}?slug__exact={slug}")
    rows = p.locator("#result_list tbody tr")
    expect(rows).to_have_count(1)
    expect(rows.locator("th a")).to_have_text(name)
