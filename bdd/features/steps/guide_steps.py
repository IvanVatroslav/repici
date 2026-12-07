"""Steps for guide.feature: the food guide, its links to first aid and the one search."""

import re
from http import HTTPStatus

from behave import given, then, when
from playwright.sync_api import expect
from support import first_aid, ui, web
from support.scenario import page

# Enough of an editor's note to find it on the page.
NOTE_PREFIX_CHARS = 40

ENGLISH = "/en"
NOINDEX = "noindex"


def _quoted(text: str) -> list[str]:
    return re.findall(r'"([^"]*)"', text)


# --- Filling the guide --------------------------------------------------------------


@given("the guide's test entries are loaded as drafts")
def step_guide_drafts(context):
    first_aid.load_guide(context, list(first_aid.guide_samples().values()))


@given("the guide's test entries are published as compared with their sources")
def step_guide_checked(context):
    records = [first_aid.checked(r) for r in first_aid.guide_samples().values()]
    first_aid.load_guide(context, records)


@given(
    "the guide's test entries are published as compared with their sources, "
    '"{slug:Q}" without its English text'
)
def step_guide_checked_one_without_english(context, slug):
    records = [
        first_aid.checked(first_aid.without_english(r) if name == slug else r)
        for name, r in first_aid.guide_samples().items()
    ]
    first_aid.load_guide(context, records)


@given(
    "the guide's test entries are published as compared with their sources, "
    '"{slug:Q}" left a draft'
)
def step_guide_checked_one_draft(context, slug):
    records = [
        r if name == slug else first_aid.checked(r) for name, r in first_aid.guide_samples().items()
    ]
    first_aid.load_guide(context, records)


@given(
    "the guide's test entries are published as compared with their sources, "
    "every one without its English text"
)
def step_guide_checked_without_english(context):
    records = [
        first_aid.checked(first_aid.without_english(r)) for r in first_aid.guide_samples().values()
    ]
    first_aid.load_guide(context, records)


@given('a vet has read and published the guide entry "{slug:Q}"')
def step_guide_vet_read(context, slug):
    record = first_aid.guide_samples()[slug]
    first_aid.load_guide(context, [record])
    first_aid.enter_vet_reading(
        page(context, "the editor"),
        context.cfg,
        context.base_url,
        first_aid.GUIDE_ADMIN_LIST_PATH,
        record["hr"]["name"],
    )


@when('a guide file whose entry "{slug:Q}" says a vet read it is loaded, the loader refuses it')
def step_guide_loader_refuses(context, slug):
    record = {
        **first_aid.guide_samples()[slug],
        "vet_read_on": first_aid.yesterday().isoformat(),
    }
    try:
        output = first_aid.run_loader(context, "load_guide", [record])
    except AssertionError as refused:
        assert "not valid" in str(refused), f"The loader failed for another reason: {refused}"
        return
    raise AssertionError(f"The loader accepted the file: {output}")


# --- Opening, choosing, searching ---------------------------------------------------


@when("{who:Person} opens the guide list")
def step_open_guide(context, who):
    page(context, who).goto(context.base_url + first_aid.GUIDE_PATH)


@when("{who:Person} opens the English guide list")
def step_open_english_guide(context, who):
    page(context, who).goto(context.base_url + ENGLISH + first_aid.GUIDE_PATH)


@when('{who:Person} opens the guide entry "{slug:Q}"')
def step_open_guide_entry(context, who, slug):
    page(context, who).goto(context.base_url + first_aid.guide_path(slug))


@when('{who:Person} opens the English guide entry "{slug:Q}"')
def step_open_english_guide_entry(context, who, slug):
    page(context, who).goto(context.base_url + ENGLISH + first_aid.guide_path(slug))


@when('{who:Person} searches the guide list for "{phrase:Q}"')
def step_search_guide(context, who, phrase):
    p = page(context, who)
    p.goto(context.base_url + first_aid.GUIDE_PATH)
    p.get_by_role("searchbox").fill(phrase)
    ui.click_and_wait(p, p.get_by_role("button", name="Traži"))
    context.first_aid_phrase = phrase


def _animal_chip(p, label: str):
    return p.locator(".guide-animal label").filter(has_text=re.compile(rf"^\s*{label}\s*$"))


@when('he taps the animal chip "{label:Q}"')
def step_tap_animal(context, label):
    p = page(context, "he")
    # The chip shows its result at once (js/filter-chips.js).
    ui.click_and_wait(p, _animal_chip(p, label))


@when('he chooses the animal chip "{label:Q}" and presses "{button:Q}"')
def step_choose_animal(context, label, button):
    p = page(context, "he")
    _animal_chip(p, label).click()
    ui.click_and_wait(p, p.get_by_role("button", name=button))


@when('he ticks "{label:Q}" on the guide entry "{name:Q}" and saves it')
def step_admin_publish_guide(context, label, name):
    p = page(context, "the moderator")
    p.goto(context.base_url + first_aid.GUIDE_ADMIN_LIST_PATH)
    ui.click_and_wait(p, p.locator("#result_list").get_by_role("link", name=name, exact=True))
    p.get_by_label(label, exact=True).check()
    ui.click_and_wait(p, p.locator("input[name=_continue]"))


# --- What exists, and what links to it ----------------------------------------------


def _guide_paths(slug: str) -> tuple[str, str]:
    return first_aid.GUIDE_PATH, first_aid.guide_path(slug)


@then('the guide list and the guide entry "{slug:Q}" do not exist, in Croatian or in English')
def step_guide_missing(context, slug):
    for prefix in ("", ENGLISH):
        for path in _guide_paths(slug):
            status = first_aid.status(context.base_url + prefix + path)
            assert status == HTTPStatus.NOT_FOUND, f"{prefix}{path} answered {status}"


@then('the guide list and the guide entry "{slug:Q}" exist where the section is on')
def step_guide_on(context, slug):
    for path in _guide_paths(slug):
        status = first_aid.status(context.base_url + path)
        assert status == HTTPStatus.OK, f"{path} answered {status}"


@then('the guide list and the guide entry "{slug:Q}" do not exist where the section is off')
def step_guide_off(context, slug):
    off = context.cfg.short_expiry_url
    assert off, "This needs the second app instance (BDD_SHORT_EXPIRY_URL)"
    for path in (*_guide_paths(slug), ENGLISH + first_aid.GUIDE_PATH):
        status = first_aid.status(off + path)
        assert status == HTTPStatus.NOT_FOUND, f"{path} answered {status} where the section is off"


@then('the guide entry "{slug:Q}" does not exist, in Croatian or in English')
def step_guide_entry_missing(context, slug):
    for prefix in ("", ENGLISH):
        status = first_aid.status(context.base_url + prefix + first_aid.guide_path(slug))
        assert status == HTTPStatus.NOT_FOUND, (
            f"{prefix}{first_aid.guide_path(slug)} answered {status}"
        )


@then('the English guide entry "{slug:Q}" does not exist')
def step_english_guide_entry_missing(context, slug):
    status = first_aid.status(context.base_url + ENGLISH + first_aid.guide_path(slug))
    assert status == HTTPStatus.NOT_FOUND, f"The English guide entry answered {status}"


@then("the English guide list does not exist")
def step_english_guide_missing(context):
    status = first_aid.status(context.base_url + ENGLISH + first_aid.GUIDE_PATH)
    assert status == HTTPStatus.NOT_FOUND, f"The English guide list answered {status}"


@then('the guide entry "{slug:Q}" exists')
def step_guide_entry_exists(context, slug):
    status = first_aid.status(context.base_url + first_aid.guide_path(slug))
    assert status == HTTPStatus.OK, f"The guide entry answered {status}"


@then("{who:Person} sees no link to the guide")
def step_no_guide_link(context, who):
    p = page(context, who)
    ui.wait_for_page_without_error(p)
    expect(p.locator(f'a[href*="{first_aid.GUIDE_PATH}"]')).to_have_count(0)
    text = ui.visible_text(p)
    for name in ("Što smije, a što ne", "What's safe and what isn't"):
        assert name not in text, f"{p.url} still names the guide"


@then("the footer does not link to the guide")
def step_footer_no_guide(context):
    p = page(context, "he")
    ui.wait_for_page_without_error(p)
    expect(p.locator(f'footer a[href*="{first_aid.GUIDE_PATH}"]')).to_have_count(0)


@then('the footer links "{text:Q}" to the guide list')
def step_footer_guide(context, text):
    link = page(context, "he").locator("footer").get_by_role("link", name=text, exact=True)
    expect(link).to_have_attribute("href", first_aid.GUIDE_PATH)


def _links_once_outside_footer(context, text: str, href: str) -> None:
    p = page(context, "he")
    links = p.locator("main").get_by_role("link", name=text, exact=True)
    expect(links).to_have_count(1)
    expect(links).to_have_attribute("href", href)
    # One place per function: no other link on the page leads there.
    every = p.locator(f'main a[href="{href}"]')
    expect(every).to_have_count(1)


@then('the page links "{text:Q}" to the guide list once, outside the footer')
def step_links_guide_once(context, text):
    _links_once_outside_footer(context, text, first_aid.GUIDE_PATH)


@then('the page links "{text:Q}" to the first-aid list once, outside the footer')
def step_links_first_aid_once(context, text):
    _links_once_outside_footer(context, text, first_aid.LIST_PATH)


@then('the page links "{text:Q}" to the guide entry "{slug:Q}" once')
def step_links_guide_entry_once(context, text, slug):
    _links_once_outside_footer(context, text, first_aid.guide_path(slug))


# --- What the pages show ------------------------------------------------------------


@then("the guide list has these entries under these verdicts:")
def step_guide_groups(context):
    p = page(context, "he")
    for row in context.table:
        group = p.locator(".aid-group").filter(
            has=p.get_by_role("heading", name=row["verdict"], exact=True)
        )
        entry = group.locator(".aid-row").filter(has_text=row["entry"])
        expect(entry).to_have_count(1)
        expect(entry.locator(".aid-animal")).to_have_text(row["animal"])
        expect(entry.locator(".aid-verdict")).to_have_text(row["chip"])
    headings = [row["verdict"] for row in context.table]
    expect(p.locator(".aid-group h2")).to_have_text(headings)


@then('the animal chips are {labels}, with "{chosen:Q}" chosen')
def step_animal_chips(context, labels, chosen):
    p = page(context, "he")
    expect(p.locator(".guide-animal label")).to_have_text(_quoted(labels))
    expect(_animal_chip(p, chosen).locator("input")).to_be_checked()


@then('the address of the page has "{text:Q}" in it')
def step_address_has(context, text):
    p = page(context, "he")
    expect(p).to_have_url(re.compile(re.escape(text)))


@then('the entry is marked "{chip:Q}" and "{animal:Q}" right under its heading')
def step_guide_marks(context, chip, animal):
    p = page(context, "he")
    meta = p.locator("main h1 + .aid-meta")
    expect(meta.locator(".aid-verdict")).to_have_text(chip)
    expect(meta.locator(".aid-animal")).to_have_text(animal)


@then('under "{part:Q}" the only link is "{name:Q}" to the first-aid entry "{slug:Q}"')
def step_under_part_link(context, part, name, slug):
    p = page(context, "he")
    links = p.locator(f"xpath=//main//h2[normalize-space()='{part}']/following-sibling::ul[1]/li/a")
    expect(links).to_have_text([name])
    expect(links).to_have_attribute("href", first_aid.entry_path(slug))


@then("every source opens in a new tab and is told nothing about the page")
def step_sources_new_tab(context):
    links = page(context, "he").locator(".aid-sources a")
    assert links.count(), "The entry lists no source"
    for target, rel in links.evaluate_all("as => as.map(a => [a.target, a.rel])"):
        assert target == "_blank", f"A source opens in {target!r}"
        assert {"noopener", "noreferrer"} <= set(rel.split()), rel


@then("the page says nothing about being put together from its sources")
def step_no_sources_line(context):
    text = ui.visible_text(page(context, "he"))
    for words in (first_aid.FROM_SOURCES, first_aid.FROM_SOURCES_EN):
        assert words not in text, f"The page says {words!r}"


@then('the first entry found is "{name:Q}" with the chip "{chip:Q}"')
def step_first_found_with_chip(context, name, chip):
    first = page(context, "he").locator(".aid-found .aid-row").first
    expect(first.locator(".aid-row-name")).to_have_text(name)
    expect(first.locator(".chip").last).to_have_text(chip)


@then("the entries found are {names}")
def step_entries_found(context, names):
    rows = page(context, "he").locator(".aid-found .aid-row-name")
    expect(rows).to_have_text(_quoted(names))


# --- The sitemap and search engines -------------------------------------------------


@then("the sitemap lists no guide page")
def step_sitemap_no_guide(context):
    source = first_aid.sitemap_source(context.base_url)
    assert first_aid.GUIDE_PATH not in source, "The sitemap names a guide page"


@then('the sitemap lists the guide entry "{slug:Q}" only in Croatian')
def step_sitemap_guide_croatian(context, slug):
    path = first_aid.guide_path(slug)
    assert path in first_aid.sitemap_paths(context.base_url), f"{path} is missing"
    source = first_aid.sitemap_source(context.base_url)
    assert ENGLISH + path not in source, f"The sitemap names {ENGLISH + path}"


@then('the sitemap lists the guide list and the guide entry "{slug:Q}", in Croatian and in English')
def step_sitemap_guide_both(context, slug):
    paths = first_aid.sitemap_paths(context.base_url)
    wanted = list(_guide_paths(slug))
    missing = [path for path in [*wanted, *(ENGLISH + p for p in wanted)] if path not in paths]
    assert not missing, f"Missing from the sitemap: {missing}"


@then('search engines may index the guide list and the guide entry "{slug:Q}", in both languages')
def step_guide_indexable(context, slug):
    for prefix in ("", ENGLISH):
        for path in _guide_paths(slug):
            response = web.get(context.base_url + prefix + path)
            assert response.status == HTTPStatus.OK, f"{prefix}{path} answered {response.status}"
            robots = response.headers.get("x-robots-tag")
            assert robots is None, f"{prefix}{path} sends X-Robots-Tag {robots!r}"


@then('search engines are asked not to index the guide list for "{phrase:Q}" or for dogs only')
def step_guide_search_noindex(context, phrase):
    for query in (f"q={phrase}", "zivotinja=pas"):
        url = f"{context.base_url}{first_aid.GUIDE_PATH}?{query}"
        response = web.get(url)
        assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
        assert response.headers.get("x-robots-tag") == NOINDEX, f"{url} may be indexed"


# --- What never reaches a page --------------------------------------------------------


def _hidden_of(slug: str) -> tuple[list[str], str]:
    """The words people type that no shown text has, and the note's first
    words: neither may be on a page."""
    record = first_aid.guide_samples()[slug]
    shown = " ".join(
        " ".join(value) if isinstance(value, list) else value
        for language in ("hr", "en")
        for key, value in record[language].items()
        if key != "words"
    ).lower()
    words = [
        word
        for language in ("hr", "en")
        for word in record[language]["words"].lower().split()
        if word not in shown
    ]
    assert words, f"every hidden search word of {slug!r} is also shown; the check proves nothing"
    return words, record["editor_note"][:NOTE_PREFIX_CHARS].lower()


def _assert_hidden(source: str, where: str, slug: str) -> None:
    words, note = _hidden_of(slug)
    found = [word for word in words if re.search(rf"\b{re.escape(word)}\b", source)]
    assert not found, f"Hidden search words on {where}: {found}"
    assert note not in source, f"The editor's note is on {where}"


@then(
    "the page's source has neither the guide's editor's note nor the hidden search words "
    'of "{slug:Q}", nor the draft "{draft:Q}"'
)
def step_guide_no_hidden_text(context, slug, draft):
    response = web.get(context.checked_url)
    assert response.status == HTTPStatus.OK, f"{context.checked_url} answered {response.status}"
    source = response.text.lower()
    _assert_hidden(source, context.checked_url, slug)
    other = first_aid.guide_samples()[draft]
    names = [other["hr"]["name"].lower(), other["en"]["name"].lower()]
    assert not [name for name in names if name in source], f"The draft is on {context.checked_url}"


@then(
    "the moderator's page has neither the guide's editor's note nor the hidden search "
    'words of "{slug:Q}"'
)
def step_guide_staff_no_hidden_text(context, slug):
    p = page(context, "the moderator")
    record = first_aid.guide_samples()[slug]
    # The draft itself is on the page, or the check proves nothing.
    expect(p.locator("main")).to_contain_text(record["hr"]["name"])
    _assert_hidden(p.content().lower(), p.url, slug)


@then("the crawl reached the English guide list and every guide entry")
def step_crawl_reached_guide(context):
    reached = {re.sub(r"^https?://[^/]+", "", url).split("?")[0] for url in context.crawled}
    entries = [ENGLISH + first_aid.guide_path(slug) for slug in first_aid.guide_samples()]
    wanted = [ENGLISH + first_aid.GUIDE_PATH, *entries]
    missing = [path for path in wanted if path not in reached]
    assert not missing, f"The crawl did not reach {missing}"
