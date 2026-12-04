"""Steps for video and fundraiser links on a report (links.feature).

The browsers in these scenarios answer no request to another site
(support/people.py): requests are recorded, map tiles get a blank image and
everything else is refused, so nothing here needs the internet or depends on
Instagram, TikTok, YouTube or Facebook answering.
"""

from behave import then, when
from playwright.sync_api import expect
from support import admin, ui, web
from support.scenario import page, person, report, split_list, visitor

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


@then('the report page source does not contain "{text:Q}"')
def step_source_lacks(context, text):
    response = web.get(report(context).url)
    assert response.status == 200, f"The report page answered {response.status}"
    assert text not in response.text, f"The report page's source contains {text!r}"


@then('the page source does not contain "{text:Q}"')
def step_this_source_lacks(context, text):
    p = page(context, "she")
    response = web.get(p.url)
    assert text not in response.text, f"The source of {p.url} contains {text!r}"


@then("his browser has asked nothing from another site except map tiles")
@then("her browser has asked nothing from another site except map tiles")
def step_nothing_outside(context):
    someone = person(context, "she")
    someone.page.wait_for_load_state("networkidle")
    # Map tiles are the only pictures from another site a report page shows.
    asked = [url for kind, url in someone.outside_requests if kind != "image"]
    assert not asked, f"{someone.name}'s browser asked other sites for {asked}"


@then("the report page has no video player")
def step_no_player(context):
    p = page(context, "she")
    expect(p.locator(".video")).to_have_count(1)
    expect(p.locator("iframe")).to_have_count(0)


@when('{who:Person} presses the video button "{label:Q}"')
def step_press_video(context, who, label):
    p = page(context, who)
    p.locator(".video").get_by_role("link", name=label).click()


@then('the video player on the page loads "{url:Q}"')
def step_player_loads(context, url):
    p = page(context, "she")
    expect(p.locator(".video iframe")).to_have_attribute("src", url)
    expect(p.locator(".video iframe")).to_have_attribute(
        "referrerpolicy", "strict-origin-when-cross-origin"
    )


@then('his browser has asked for "{url:Q}"')
@then('her browser has asked for "{url:Q}"')
def step_asked_for(context, url):
    someone = person(context, "she")
    # The frame's request reaches the router a moment after the click.
    for _ in range(50):
        asked = [u for _kind, u in someone.outside_requests]
        if url in asked:
            break
        someone.page.wait_for_timeout(100)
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
    ui.click_and_wait(p, p.get_by_role("button", name="Spremi promjene"))
    expect(p.locator(".messages")).to_contain_text("Promjene su spremljene.")
