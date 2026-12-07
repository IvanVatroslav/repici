"""Steps for pages opened inside an app's own browser (sharing.feature).
The app is stood for by its User-Agent, the only thing the site reads."""

from http import HTTPStatus

from behave import given, then
from playwright.sync_api import expect
from support import web
from support.scenario import page, person

# As the apps send them (core/in_app.py names the tokens).
APP_USER_AGENTS = {
    "Instagram": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Mobile/15E148 Instagram 337.0.3.23.54 (iPhone14,5; iOS 17_5; hr_HR)"
    ),
    "Facebook": (
        "Mozilla/5.0 (Linux; Android 14; SM-S911B Build/UP1A.231005.007) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Version/4.0 Chrome/126.0.6478.71 Mobile Safari/537.36 "
        "[FB_IAB/FB4A;FBAV/471.0.0.35.80;]"
    ),
}


@given("{who:Person} opens the site inside {app}'s app")
def step_inside_app(context, who, app):
    context.cast.new_browser(person(context, who), user_agent=APP_USER_AGENTS[app])


@then('the answer to "{address}" depends on the browser it was asked from')
def step_varies(context, address):
    """A cache in front of the site must not hand the app's line to Chrome."""
    response = web.get(context.base_url + address)
    assert response.status == HTTPStatus.OK, response.status
    vary = response.headers.get("vary", "")
    assert "user-agent" in vary.lower(), f"Vary: {vary!r}"


@then("the app line on {who:Person}'s page offers no address to copy")
def step_no_copy(context, who):
    line = page(context, who).locator(".in-app-line")
    expect(line).to_be_visible()
    expect(line.locator("[data-copy]")).to_have_count(0)


@then('the app line on {who:Person}\'s page links to "{text:Q}"')
def step_line_links(context, who, text):
    line = page(context, who).locator(".in-app-line")
    expect(line.get_by_role("link", name=text, exact=True)).to_be_visible()
