"""Steps for the about page and the support page (about.feature)."""

from http import HTTPStatus

from behave import then, when
from playwright.sync_api import expect
from support import english, ui, web
from support.scenario import page

ABOUT_PATH = "/o-nama/"
SUPPORT_PATH = "/podrzi/"


def _off_url(context) -> str:
    """The second app instance, where no DONATION_* is set (bdd/run.py)."""
    off = context.cfg.short_expiry_url
    assert off, "This needs the second app instance (BDD_SHORT_EXPIRY_URL)"
    return off


def _assert_no_donations(p, allowed: str) -> None:
    """The owner's own sentence about a possible future (about.html) is no offer to donate."""
    ui.wait_for_page_without_error(p)
    expect(p.locator(f'a[href*="{SUPPORT_PATH}"]')).to_have_count(0)
    text = ui.visible_text(p).lower()
    assert allowed.lower() in text, f"{p.url} does not say {allowed!r}"
    text = text.replace(allowed.lower(), "")
    for word in ("podrži", "donac", "donir"):
        assert word not in text, f"{p.url} says {word!r} though donations are not set up"


@when('{who:Person} follows "{text:Q}" in the footer')
def step_follow_in_footer(context, who, text):
    p = page(context, who)
    ui.click_and_wait(p, p.locator("footer").get_by_role("link", name=text, exact=True))


@when("{who:Person} opens the about page")
def step_open_about(context, who):
    page(context, who).goto(context.base_url + ABOUT_PATH)


@when("{who:Person} opens the English about page")
def step_open_about_english(context, who):
    page(context, who).goto(context.base_url + english.PREFIX + ABOUT_PATH)


@when("{who:Person} opens the about page where donations are not set up")
def step_open_about_off(context, who):
    page(context, who).goto(_off_url(context) + ABOUT_PATH)


@when("{who:Person} opens the home page where donations are not set up")
def step_open_home_off(context, who):
    page(context, who).goto(_off_url(context) + "/")


@when("{who:Person} opens the English support page")
def step_open_support_english(context, who):
    page(context, who).goto(context.base_url + english.PREFIX + SUPPORT_PATH)


@when("{who:Person} opens the support page")
def step_open_support(context, who):
    page(context, who).goto(context.base_url + SUPPORT_PATH)


@then('{who:Person}\'s page has one lavender tile, and it says "{text:Q}"')
def step_one_tile_says(context, who, text):
    tiles = ui.lavender_tiles(page(context, who))
    assert len(tiles) == 1 and text in tiles[0], f"Expected one tile with {text!r}: {tiles}"


@then('{who:Person}\'s page links "{address:Q}" as an email address')
def step_page_mailto(context, who, address):
    links = page(context, who).locator(f'main a[href="mailto:{address}"]')
    expect(links.first).to_have_text(address)


@then('{who:Person} sees the notice "{text:Q}"')
def step_notice(context, who, text):
    expect(page(context, who).locator("main .notice")).to_contain_text(text)


@then('"{label:Q}" on {who:Person}\'s page opens "{address:Q}", named "{host:Q}" under it')
def step_donate_link(context, label, who, address, host):
    p = page(context, who)
    link = p.locator("main").get_by_role("link", name=label, exact=True)
    expect(link).to_have_attribute("href", address)
    expect(link).to_have_attribute("rel", "noopener noreferrer")
    expect(p.locator("main p.help").filter(has_text=host)).to_have_text(f"Vodi na {host}.")


@then('{who:Person}\'s page gives the recipient "{recipient:Q}" and the IBAN "{grouped:Q}"')
def step_iban_shown(context, who, recipient, grouped):
    p = page(context, who)
    expect(p.locator(".donation dd").first).to_have_text(recipient)
    expect(p.locator(".donation .iban")).to_have_text(grouped)
    expect(p.locator(".donation").get_by_role("button", name="Kopiraj IBAN")).to_be_visible()


@then("the support page does not exist where donations are not set up")
def step_support_off(context):
    on = web.get(context.base_url + SUPPORT_PATH)
    assert on.status == HTTPStatus.OK, (
        f"{SUPPORT_PATH} answered {on.status} where donations are set up"
    )
    off = web.get(_off_url(context) + SUPPORT_PATH)
    assert off.status == HTTPStatus.NOT_FOUND, (
        f"{SUPPORT_PATH} answered {off.status} where they are not"
    )
    assert "Ovdje nema oglasa" in off.text, "It is not the site's ordinary 404 page"


@then("nothing on {who:Person}'s page leads to the support page or mentions donations")
def step_no_support_link(context, who):
    _assert_no_donations(page(context, who), allowed="")


@then(
    "nothing on {who:Person}'s page leads to the support page or mentions donations, "
    'apart from the owner\'s "{allowed:Q}"'
)
def step_no_support_link_but(context, who, allowed):
    _assert_no_donations(page(context, who), allowed=allowed)
