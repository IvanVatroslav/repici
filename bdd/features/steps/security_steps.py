"""Steps for the security headers and the administration's sign-in lockout
(security.feature). Headers are read from the answer the browser got."""

import re
from http import HTTPStatus
from urllib.parse import urlsplit

from behave import then, when
from playwright.sync_api import expect
from support import admin, ui
from support.scenario import page, person, report, visitor

# How many problems a failed check lists.
SHOWN_PROBLEMS = 3
MS_PER_SECOND = 1000

WRONG_PASSWORD = "not-the-password"  # noqa: S105 (a deliberately wrong one)
LOCKED_HEADING = "Prijava je zaključana"


# --- Headers ---------------------------------------------------------------------


@when('{who:Person} asks for the page "{address:Q}"')
def step_ask_for(context, who, address):
    response = page(context, who).goto(context.base_url + address)
    context.page_headers = response.headers


def _policy(context, name: str) -> str:
    value = context.page_headers.get(name)
    assert value, f"The page came without a {name} header: {context.page_headers}"
    return value


def _directives(policy: str) -> dict[str, list[str]]:
    parsed = {}
    for part in policy.split(";"):
        words = part.split()
        if words:
            parsed[words[0]] = words[1:]
    return parsed


@then("the page comes with this Content-Security-Policy")
@then("the page comes with this Content-Security-Policy:")
def step_csp_is(context):
    sent = _directives(_policy(context, "content-security-policy"))
    wanted = {row["directive"]: row["sources"].split() for row in context.table}
    assert sent == wanted, f"The Content-Security-Policy differs.\nSent:   {sent}\nWanted: {wanted}"
    assert "content-security-policy-report-only" not in context.page_headers, (
        "The policy must be enforced, not only reported"
    )


def _features(policy: str) -> dict[str, list[str]]:
    """Permissions-Policy as {feature: allowlist}; "camera=()" gives an empty list."""
    parsed = {}
    for item in policy.split(","):
        match = re.fullmatch(r"\s*([a-z-]+)=\(([^)]*)\)\s*", item)
        assert match, f"Cannot read the Permissions-Policy item {item!r}"
        feature, allowlist = match.groups()
        parsed[feature] = [word.strip('"') for word in allowlist.split()]
    return parsed


@then("the page comes with a Permissions-Policy that allows only")
@then("the page comes with a Permissions-Policy that allows only:")
def step_permissions_allow(context):
    sent = _features(_policy(context, "permissions-policy"))
    allowed = {feature: allowlist for feature, allowlist in sent.items() if allowlist}
    wanted = {row["feature"]: row["allowed for"].split() for row in context.table}
    assert allowed == wanted, (
        f"The Permissions-Policy allows something else.\nSent:   {allowed}\nWanted: {wanted}"
    )


@then('that Permissions-Policy switches off "{features:Q}"')
def step_permissions_deny(context, features):
    sent = _features(_policy(context, "permissions-policy"))
    for feature in (f.strip() for f in features.split(",")):
        assert sent.get(feature) == [], (
            f"{feature} is not switched off: {sent.get(feature, 'not in the header')}"
        )


# --- Pages that must keep working under the policy -----------------------------


@then("his browser was never stopped by the Content-Security-Policy")
@then("her browser was never stopped by the Content-Security-Policy")
def step_no_violation(context):
    someone = person(context, "she")
    # Everything the page and its frames asked for has been asked, so any
    # refusal has been reported.
    someone.wait_until_settled()
    assert not someone.csp_violations, (
        f"{someone.name}'s browser refused, because of the policy: {someone.csp_violations}"
    )


@then("the map on the page has asked for its tiles")
def step_tiles_asked(context):
    someone = person(context, "she")
    expect(someone.page.locator("img.leaflet-tile").first).to_be_attached()
    someone.wait_until_settled()
    tiles = [url for kind, url in someone.outside_requests if kind == "image"]
    assert tiles, "The map asked for no tile: the policy, or something else, stopped it"
    loaded = someone.page.locator("img.leaflet-tile-loaded").count()
    assert loaded, "No map tile was shown"


@then("every tile request named the site, and not the page, as where it came from")
def step_tiles_referer(context):
    """OpenStreetMap's tile policy asks for a Referer and may block requests
    without one; the page's path must not go with it (it holds a report's id).
    The header is the one the browser was about to send when the request was
    stopped on its way out (Cast._route)."""
    someone = person(context, "she")
    page_address = urlsplit(someone.page.url)
    assert page_address.path.strip("/"), f"The step needs a page with a path: {someone.page.url}"
    origin = f"{page_address.scheme}://{page_address.netloc}/"
    tiles = [
        (url, referer)
        for url, referer in someone.outside_referers
        if re.search(r"/[0-9]+/[0-9]+/[0-9]+\.png$", url)
    ]
    assert tiles, "The map asked for no tile"
    wrong = [(url, referer) for url, referer in tiles if referer != origin]
    assert not wrong, (
        f"Tiles should name {origin!r} as their referrer; these did not: {wrong[:SHOWN_PROBLEMS]}"
    )


@then("the popup shows the report's small photo")
def step_popup_photo(context):
    photo = page(context, "he").locator(".leaflet-popup-content img")
    expect(photo).to_be_visible()
    expect(photo).to_have_js_property("complete", True)
    assert photo.evaluate("img => img.naturalWidth > 0"), "The popup's photo did not load"


@then("the form shows a preview of {n:N} chosen photo")
@then("the form shows a preview of {n:N} chosen photos")
def step_previews(context, n):
    previews = page(context, "she").locator("#photo-previews img")
    expect(previews).to_have_count(n)
    for preview in previews.all():
        expect(preview).to_have_js_property("complete", True)
        assert preview.evaluate("img => img.naturalWidth > 0"), "A photo preview did not load"


@then('the button "{label:Q}" is offered')
def step_button_offered(context, label):
    expect(page(context, "he").get_by_role("button", name=label, exact=True)).to_be_visible()


# --- The administration ----------------------------------------------------------


@when('{who:Person} opens the report "{label:Q}" in the administration')
def step_admin_report(context, who, label):
    p = page(context, who)
    p.goto(context.base_url + "/admin/reports/report/")
    row = admin.row_of(p, report(context, label).public_id)
    with p.expect_navigation(wait_until="domcontentloaded") as navigation:
        row.locator("th a").first.click()
    assert navigation.value.status == HTTPStatus.OK, (
        f"The report's page answered {navigation.value.status}"
    )
    expect(p.get_by_label("Točna lokacija")).to_have_value(re.compile(r"POINT ?\("))
    expect(p.get_by_role("button", name="Spremi", exact=True)).to_be_visible()


@then("the administration's pages came with the same Content-Security-Policy as the home page")
def step_admin_policy(context):
    home = visitor(context).page.goto(context.base_url + "/").headers
    wanted = home.get("content-security-policy")
    assert wanted, f"The home page came without a Content-Security-Policy: {home}"
    different = {
        address: policy for address, policy in context.admin_policies.items() if policy != wanted
    }
    assert not different, f"These pages came with another policy than {wanted!r}: {different}"


def _try_sign_in(p, base_url: str, user: str, password: str) -> None:
    p.goto(base_url + "/admin/login/")
    p.get_by_label("Korisničko ime").fill(user)
    p.get_by_label("Lozinka").fill(password)
    ui.click_and_wait(p, p.get_by_role("button", name="Prijavi se"))


@when("{who:Person} tries to sign in to the administration with a wrong password {n:N} time")
@when("{who:Person} tries to sign in to the administration with a wrong password {n:N} times")
def step_wrong_password(context, who, n):
    for _ in range(n):
        _try_sign_in(page(context, who), context.base_url, context.cfg.admin_user, WRONG_PASSWORD)


@when(
    '{who:Person} tries to sign in to the administration as "{user:Q}" '
    "with a wrong password {n:N} times"
)
def step_wrong_password_as(context, who, user, n):
    for _ in range(n):
        _try_sign_in(page(context, who), context.base_url, user, WRONG_PASSWORD)


@when("{who:Person} tries to sign in to the administration with the right password")
def step_right_password(context, who):
    _try_sign_in(
        page(context, who), context.base_url, context.cfg.admin_user, context.cfg.admin_password
    )


@then("the sign-in is locked")
def step_locked(context):
    p = page(context, "he")
    expect(p.get_by_role("heading", level=1)).to_have_text(LOCKED_HEADING)
    expect(p.locator("#user-tools")).to_have_count(0)
    # The lockout page is an answer to the sign-in form, with "too many requests".
    status = p.evaluate("() => performance.getEntriesByType('navigation')[0].responseStatus")
    assert status == HTTPStatus.TOO_MANY_REQUESTS, f"The lockout page came with status {status}"


@when("the lockout's wait of {n:N} seconds is over")
def step_wait_lockout(context, n):
    # Time is never faked: the test instance's wait is this short (bdd/run.py).
    page(context, "he").wait_for_timeout((n + 1) * MS_PER_SECOND)


@when("{who:Person} signs out of the administration")
def step_sign_out(context, who):
    p = page(context, who)
    ui.click_and_wait(p, p.get_by_role("button", name="Odjava"))
    expect(p.locator("#user-tools")).to_have_count(0)


ADMIN_PAGES = (
    "/admin/",
    "/admin/reports/report/",
    "/admin/reports/matchcandidate/",
    "/admin/contacts/postercontact/",
    "/admin/messaging/conversation/",
    "/admin/messaging/message/",
    "/admin/messaging/blockedemail/add/",
    "/admin/alerts/alertsubscription/",
    "/admin/jobs/job/",
    "/admin/auth/user/",
    "/admin/auth/user/add/",
    "/admin/auth/group/add/",
    "/admin/axes/accessattempt/",
    "/admin/axes/accesslog/",
    "/admin/password_change/",
)


@when("{who:Person} saves the report in the administration as it is")
def step_admin_save(context, who):
    p = page(context, who)
    ui.click_and_wait(p, p.get_by_role("button", name="Spremi", exact=True))
    expect(p.locator(".messagelist .success")).to_be_visible()


@when("{who:Person} looks through the administration's lists and forms")
def step_admin_tour(context, who):
    someone = person(context, who)
    p = someone.page
    context.admin_policies = {}
    for address in ADMIN_PAGES:
        response = p.goto(context.base_url + address)
        assert response.status == HTTPStatus.OK, f"{address} answered {response.status}"
        context.admin_policies[address] = response.headers.get("content-security-policy")
        someone.wait_until_settled()
    # Forms with date, time and choose-many widgets, opened from their lists.
    for address in ("/admin/contacts/postercontact/", "/admin/auth/user/"):
        p.goto(context.base_url + address)
        ui.click_and_wait(p, p.locator("#result_list tbody tr th a").first)
        someone.wait_until_settled()
        for calendar in p.locator("a[id^=calendarlink]").all()[:1]:
            calendar.click()
            expect(p.locator(".calendarbox").first).to_be_visible()


SIGN_IN_LISTS = {
    "the failed sign-in attempts": "/admin/axes/accessattempt/",
    "the log of sign-ins": "/admin/axes/accesslog/",
}


@then("{who:Person} finds nothing in {which}")
def step_admin_list_empty(context, who, which):
    p = page(context, who)
    p.goto(context.base_url + SIGN_IN_LISTS[which])
    expect(p.locator("#content h1")).to_have_count(1)
    expect(p.locator("#result_list tbody tr")).to_have_count(0)
