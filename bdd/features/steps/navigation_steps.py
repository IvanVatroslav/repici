"""Steps for the header, the page-not-found page and keyboard focus."""

from behave import then, when
from playwright.sync_api import expect
from support.scenario import page, person

# Every screen of these steps is this tall; they look at the header.
SCREEN_HEIGHT = 800
# The most presses of Tab a step makes looking for a part of the page.
MAX_TABS = 80
# The time a pressed key has to start loading another page.
KEY_RELOAD_WAIT_MS = 800

# The link's look, compared between the current section and the others.
LINK_LOOK = """a => { const s = getComputedStyle(a);
  return [s.color, s.fontWeight, s.textDecorationLine, s.borderBottomWidth,
          s.borderBottomColor, s.boxShadow, s.backgroundColor].join('|'); }"""


def _nav_links(p):
    return p.get_by_role("navigation", name="Glavna navigacija").get_by_role("link")


@then('the header marks "{section:Q}" as the section he is in')
def step_nav_current(context, section):
    p = page(context, "he")
    links = _nav_links(p)
    current = links.filter(has_text=section)
    assert current.count() == 1, f"No header link {section!r}"
    marked = current.get_attribute("aria-current")
    assert marked in ("page", "true"), f"{section!r} has aria-current={marked!r}"
    others = [
        links.nth(i)
        for i in range(links.count())
        if links.nth(i).get_attribute("aria-current") is None
    ]
    looks = {o.evaluate(LINK_LOOK) for o in others}
    assert current.evaluate(LINK_LOOK) not in looks, (
        f"{section!r} looks the same as the other header links"
    )


@then('the header\'s items read "{items}" on a screen {width:d} px wide')
def step_nav_items(context, items, width):
    p = page(context, "he")
    p.set_viewport_size({"width": width, "height": SCREEN_HEIGHT})
    links = _nav_links(p)
    wanted = [item.strip() for item in items.split(",")]
    expect(links).to_have_count(len(wanted))
    for number, name in enumerate(wanted):
        expect(links.nth(number)).to_have_accessible_name(name)
        expect(links.nth(number)).to_be_visible()


@then("the header marks no other section")
def step_nav_no_other(context):
    links = _nav_links(page(context, "he"))
    marked = [
        links.nth(i).inner_text()
        for i in range(links.count())
        if links.nth(i).get_attribute("aria-current")
    ]
    assert len(marked) == 1, f"The header marks {marked}"


@when("{who:Person} opens a page that does not exist")
def step_open_missing(context, who):
    page(context, who).goto(context.base_url + "/nema-ove-stranice/")


def _tab_until(p, test_js: str, what: str) -> None:
    p.locator("body").click(position={"x": 1, "y": 1})
    for _ in range(MAX_TABS):
        p.keyboard.press("Tab")
        if p.evaluate(test_js):
            return
    raise AssertionError(f"The keyboard focus never reached {what}")


@when('{who:Person} moves the keyboard focus to the report "{title:Q}"')
def step_focus_card(context, who, title):
    test = (
        "() => { const a = document.activeElement;"
        " return a.matches('a.card-link') &&"
        f" a.querySelector('.card-title').textContent.trim() === {title!r}; }}"
    )
    _tab_until(page(context, who), test, f"the card of {title!r}")


@when('{who:Person} moves the keyboard focus to the choice "{label:Q}"')
def step_focus_choice(context, who, label):
    test = (
        "() => { const l = document.activeElement.closest('label');"
        f" return !!l && l.textContent.trim() === {label!r}; }}"
    )
    _tab_until(page(context, who), test, f"the choice {label!r}")


# The ring of the focused element, or of the label around it: it must be
# drawn, differ in colour from what it is drawn on, and not be cut off by
# any box around it that hides what overflows.
RING_CHECK = """() => {
  // A focus ring is at least 2 px wide; a box may be off by rounding.
  const MIN_RING_PX = 2;
  const ROUNDING_PX = 0.5;
  const WHITE = 'rgb(255, 255, 255)';
  const SHOWN_HTML_CHARS = 120;
  const focused = document.activeElement;
  const hasRing = el => { const s = getComputedStyle(el);
    return s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= MIN_RING_PX; };
  const label = focused.closest('label');
  const el = hasRing(focused) ? focused : (label && hasRing(label) ? label : null);
  if (!el) return 'no focus ring on ' + focused.outerHTML.slice(0, SHOWN_HTML_CHARS);
  const s = getComputedStyle(el);
  const offset = parseFloat(s.outlineOffset);
  let surface = offset >= 0 ? el.parentElement : el;
  const clear = 'rgba(0, 0, 0, 0)';
  while (surface && getComputedStyle(surface).backgroundColor === clear) {
    surface = surface.parentElement;
  }
  const behind = surface ? getComputedStyle(surface).backgroundColor : WHITE;
  if (behind === s.outlineColor) return 'the ring has the colour of what is behind it: ' + behind;
  const grow = parseFloat(s.outlineWidth) + Math.max(0, offset);
  const r = el.getBoundingClientRect();
  for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
    const o = getComputedStyle(a);
    if (o.overflowX === 'visible' && o.overflowY === 'visible') continue;
    const q = a.getBoundingClientRect();
    if (r.left - grow < q.left - ROUNDING_PX || r.top - grow < q.top - ROUNDING_PX ||
        r.right + grow > q.right + ROUNDING_PX || r.bottom + grow > q.bottom + ROUNDING_PX)
      return 'the ring is cut off by ' + a.tagName + '.' + a.className;
  }
  return 'ok';
}"""


@then("the focus ring is fully visible")
def step_ring_visible(context):
    result = page(context, "he").evaluate(RING_CHECK)
    assert result == "ok", result


@when('{who:Person} presses the key "{key:Q}"')
def step_press_key(context, who, key):
    """Presses a key where the focus is. A page the key reloads has loaded
    before the next step; a page it does not reload keeps a mark."""
    p = page(context, who)
    p.evaluate("() => { window.bddStillHere = true; }")
    p.keyboard.press(key)
    p.wait_for_timeout(KEY_RELOAD_WAIT_MS)
    p.wait_for_load_state("domcontentloaded")


@then("the page has not reloaded")
def step_not_reloaded(context):
    assert page(context, "he").evaluate("() => window.bddStillHere === true"), (
        "The key reloaded the page"
    )


@then('the keyboard focus is on the choice "{label:Q}"')
def step_focus_on_choice(context, label):
    focused = page(context, "he").evaluate(
        "() => { const l = document.activeElement.closest('label');"
        " return l ? l.textContent.trim() : document.activeElement.tagName; }"
    )
    assert focused == label, f"The keyboard focus is on {focused!r}"


@when("{who:Person}'s browser forgets the site's cookies")
def step_forget_cookies(context, who):
    person(context, who).browser_context.clear_cookies()


@then("the page is in Croatian, with the site's header and footer")
def step_site_page(context):
    p = page(context, "he")
    assert p.evaluate("() => document.documentElement.lang") == "hr"
    expect(p.get_by_role("navigation", name="Glavna navigacija")).to_be_visible()
    expect(p.locator("footer")).to_be_visible()


# Each list of the footer's navigation, named by the label it points to.
FOOTER_GROUPS = """nav => [...nav.querySelectorAll('ul')].map(list => {
  const label = document.getElementById(list.getAttribute('aria-labelledby'));
  return [label ? label.textContent.trim() : null,
          [...list.querySelectorAll('a')].map(a => a.textContent.trim()).join(', ')];
})"""


@then("the footer's navigation has these groups, in this order:")
def step_footer_groups(context):
    footer = page(context, "he").locator("footer")
    nav = footer.get_by_role("navigation", name="Poveznice u podnožju")
    expect(nav).to_be_visible()
    found = nav.evaluate(FOOTER_GROUPS)
    expected = [[row["group"], row["links"]] for row in context.table]
    assert found == expected, f"The footer's groups are {found}"


@then("the footer links to neither the home page, the list of reports nor the map")
def step_footer_without_report_links(context):
    footer = page(context, "he").locator("footer")
    for path in ("/", "/oglasi/", "/oglasi/karta/"):
        expect(footer.locator(f'a[href="{path}"]')).to_have_count(0)


@then('the footer links "{address:Q}" as an email address')
def step_footer_mailto(context, address):
    link = page(context, "he").locator(f'footer a[href="mailto:{address}"]')
    expect(link).to_have_text(address)
