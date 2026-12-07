"""Steps for video and fundraiser links on a report (links.feature).

The browsers in these scenarios answer no request to another site
(support/people.py): requests are recorded, map tiles get a blank image and
everything else is refused, so nothing here needs the internet or depends on
Instagram, TikTok, YouTube or Facebook answering.
"""

import re
from http import HTTPStatus

from behave import given, then, when
from playwright.sync_api import expect
from support import admin, ui, web
from support.scenario import page, person, report, split_list, visitor

# A browser's request or the player's new height may take a moment: this many
# checks, this far apart.
CHECKS = 50
CHECK_WAIT_MS = 100
# The time the page has to act on a message it posted to itself.
MESSAGE_WAIT_MS = 500

REL = ("noopener", "noreferrer", "nofollow")


def _on_report_page(p, url: str) -> None:
    if p.url != url:
        p.goto(url)


def _opens_on_that_site(link, url: str, what: str) -> None:
    expect(link).to_have_count(1)
    assert link.get_attribute("href") == url, (
        f"The {what} should open {url}, it opens {link.get_attribute('href')}"
    )
    rel = (link.get_attribute("rel") or "").split()
    missing = [r for r in REL if r not in rel]
    assert not missing, f"The {what} link lacks rel {missing} (it has {rel})"
    assert link.get_attribute("target") == "_blank", f"The {what} should open in a new tab"


@then('the video button on the report page opens "{url:Q}" on that site')
def step_video_link(context, url):
    p = visitor(context).page
    _on_report_page(p, report(context).url)
    _opens_on_that_site(p.locator(".video a"), url, "video button")


@then('the fundraiser link on the report page opens "{url:Q}" on that site')
def step_fundraiser_link(context, url):
    p = visitor(context).page
    _on_report_page(p, report(context).url)
    _opens_on_that_site(p.locator(".fundraiser a"), url, "fundraiser")


def _source_lacks(url: str, text: str) -> None:
    response = web.get(url)
    assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
    assert text not in response.text, f"The source of {url} contains {text!r}"


@then('the report page source does not contain "{text:Q}"')
def step_source_lacks(context, text):
    _source_lacks(report(context).url, text)


@then('the page source does not contain "{text:Q}"')
def step_this_source_lacks(context, text):
    _source_lacks(page(context, "she").url, text)


@then("his browser has asked nothing from another site except map tiles")
@then("her browser has asked nothing from another site except map tiles")
def step_nothing_outside(context):
    someone = person(context, "she")
    someone.wait_until_settled()
    # Map tiles are the only thing from another site a report page may show.
    # Which addresses they have is read from the page's own map settings
    # (the "map-config" JSON the map script uses), not from the app's code.
    tiles = _tile_pattern(someone.page)
    asked = [url for _kind, url in someone.outside_requests if not tiles.fullmatch(url)]
    assert not asked, f"{someone.name}'s browser asked other sites for {asked}"


def _tile_pattern(p) -> re.Pattern:
    """The page's tile address template ("https://{s}.tile.../{z}/{x}/{y}.png") as a pattern."""
    template = p.evaluate("JSON.parse(document.getElementById('map-config').textContent).tileUrl")
    pattern = re.escape(template)
    parts = {"s": "[a-z]", "z": "[0-9]+", "x": "[0-9]+", "y": "[0-9]+", "r": "(@2x)?"}
    for name, part in parts.items():
        pattern = pattern.replace(re.escape("{" + name + "}"), part)
    return re.compile(pattern)


@then("the report page has no video player")
def step_no_player(context):
    p = page(context, "she")
    expect(p.locator(".video")).to_have_count(1)
    expect(p.locator("iframe")).to_have_count(0)


@when('{who:Person} presses the video button "{label:Q}"')
def step_press_video(context, who, label):
    p = page(context, who)
    _serve_fake_instagram(context, p)
    p.locator(".video").get_by_role("link", name=label).click()


@then('the video player on the page loads "{url:Q}"')
def step_player_loads(context, url):
    p = page(context, "she")
    expect(p.locator(".video iframe")).to_have_attribute("src", url)
    expect(p.locator(".video iframe")).to_have_attribute(
        "referrerpolicy", "strict-origin-when-cross-origin"
    )


@then("the video player {can} move the page it is in elsewhere")
def step_player_sandbox(context, can):
    sandbox = page(context, "she").locator(".video iframe").get_attribute("sandbox")
    if can == "can":
        assert sandbox is None, f"The player is sandboxed after all: {sandbox!r}"
        return
    allowed = (sandbox or "").split()
    assert "allow-scripts" in allowed, f"The player's frame is not sandboxed: {sandbox!r}"
    moving = [word for word in allowed if word.startswith("allow-top-navigation")]
    assert not moving, f"The sandbox lets the player move the page: {moving}"


@then('his browser has asked for "{url:Q}"')
@then('her browser has asked for "{url:Q}"')
def step_asked_for(context, url):
    someone = person(context, "she")
    # The frame's request reaches the router a moment after the click.
    for _ in range(CHECKS):
        asked = [u for _kind, u in someone.outside_requests]
        if url in asked:
            break
        someone.page.wait_for_timeout(CHECK_WAIT_MS)
    assert url in asked, f"{someone.name}'s browser should have asked for {url}; it asked {asked}"


@then("the report page offers no video player to load")
def step_no_embed(context):
    p = visitor(context).page
    _on_report_page(p, report(context).url)
    expect(p.locator(".video a")).to_have_count(1)
    expect(p.locator(".video a[data-video-embed]")).to_have_count(0)


@then("the report page has no video section")
def step_no_video_section(context):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.locator(".video")).to_have_count(0)
    assert "Pogledaj video" not in ui.visible_text(p)


def _absent_from(context, urls: list[str], needles: tuple[str, ...]) -> None:
    for url in urls:
        text = web.get(url).text
        for needle in needles:
            assert needle not in text, f"{url} contains {needle!r}"


def _lists_map_poster(context) -> list[str]:
    base = context.base_url
    public_id = report(context).public_id
    return [
        f"{base}/",
        f"{base}/oglasi/",
        f"{base}/oglasi/?scope=all",
        f"{base}/oglasi/karta.geojson?scope=all",
        f"{base}/oglas/{public_id}/plakat/",
    ]


@then('none of "{needles:Q}" appears on any public page')
def step_on_no_public_page(context, needles):
    urls = [*_lists_map_poster(context), report(context).url]
    _absent_from(context, urls, tuple(split_list(needles)))


@then('none of "{needles:Q}" appears in the lists, the map data or on the poster')
def step_not_beyond_report_page(context, needles):
    _absent_from(context, _lists_map_poster(context), tuple(split_list(needles)))


@then('no email to {first:Person} or {second:Person} contains any of "{needles:Q}"')
def step_no_email_contains(context, first, second, needles):
    for who in (first, second):
        someone = person(context, who)
        for email in context.mailbox.to(someone.email):
            for needle in split_list(needles):
                assert needle not in email.text, (
                    f"The email {email.subject!r} to {someone.name} contains {needle!r}"
                )


@when('{who:Person} removes the links of the report "{label:Q}"')
def step_admin_clear_links(context, who, label):
    p = page(context, who)
    p.goto(context.base_url + "/admin/reports/report/")
    admin.run_action(p, report(context, label).public_id, admin.CLEAR_LINKS)


@then('the field "{label:Q}" holds "{value:Q}"')
def step_field_holds(context, label, value):
    # The owner's edit form shows what is stored.
    expect(page(context, "she").get_by_label(label)).to_have_value(value)


@then('the IBAN on the report page reads "{grouped:Q}" with a copy button')
def step_iban_shown(context, grouped):
    p = visitor(context).page
    _on_report_page(p, report(context).url)
    expect(p.locator(".fundraiser .iban")).to_have_text(grouped)
    button = p.locator(".fundraiser").get_by_role("button", name="Kopiraj IBAN")
    expect(button).to_be_visible()


@then('the form has a field "{label:Q}"')
def step_form_has(context, label):
    p = page(context, "she")
    expect(p.get_by_label(label)).to_have_count(1)


@then('the form has no field "{label:Q}"')
def step_form_lacks(context, label):
    p = page(context, "she")
    expect(p.get_by_label(label)).to_have_count(0)


# --- The instance where fundraising is switched off (bdd/run.py) -----------


def _off_url(context) -> str:
    off = context.cfg.short_expiry_url
    assert off, "This needs the second app instance (BDD_SHORT_EXPIRY_URL)"
    return off


@when("{who:Person} opens the report page where fundraising is switched off")
def step_open_off(context, who):
    p = page(context, who)
    p.goto(f"{_off_url(context)}/oglas/{report(context).public_id}/")
    expect(p.get_by_role("heading", level=1)).to_have_text(report(context).label)


@when("{who:Person} opens the form for a {kind:Kind} report where fundraising is switched off")
def step_open_form_off(context, who, kind):
    ui.open_form(page(context, who), _off_url(context), kind)


@when("{who:Person} saves her report on the edit page where fundraising is switched off")
def step_save_off(context, who):
    p = page(context, who)
    p.goto(f"{_off_url(context)}/oglas/{report(context).public_id}/vlasnik/uredi/")
    ui.save_edit(p)


# A stand-in for Instagram's embed page: it tells the page around it how tall
# it is, the way Instagram's own embed page does (seen 4 December 2026).
FAKE_INSTAGRAM = """<!doctype html><html><body style="margin:0">
<p>Instagram</p>
<script>
parent.postMessage(JSON.stringify({type: "MEASURE", details: {height: %d}}), "*");
</script></body></html>"""


@given("Instagram's player says it is {height:N} pixels tall")
def step_fake_instagram(context, height):
    context.fake_instagram_height = height


def _serve_fake_instagram(context, p):
    height = getattr(context, "fake_instagram_height", None)
    if height is None:
        return
    # A page-level route is asked before the browser's own refuse-everything router.
    p.route(
        "https://www.instagram.com/**",
        lambda route: route.fulfill(
            status=HTTPStatus.OK, content_type="text/html", body=FAKE_INSTAGRAM % height
        ),
    )


def _player_height(p) -> float:
    return p.locator(".video iframe").evaluate("f => f.getBoundingClientRect().height")


@then("the video player is {height:N} pixels tall")
@then("the video player is still {height:N} pixels tall")
def step_player_height(context, height):
    p = page(context, "he")
    for _ in range(CHECKS):
        if round(_player_height(p)) == height:
            return
        p.wait_for_timeout(CHECK_WAIT_MS)
    raise AssertionError(f"The video player is {_player_height(p)} pixels tall, not {height}")


@when("the report page itself claims the player is {height:N} pixels tall")
def step_page_claims(context, height):
    p = page(context, "he")
    # The same message, but from the report page, not from Instagram's frame.
    p.evaluate(
        "h => window.postMessage(JSON.stringify({type: 'MEASURE', details: {height: h}}), '*')",
        height,
    )
    p.wait_for_timeout(MESSAGE_WAIT_MS)
