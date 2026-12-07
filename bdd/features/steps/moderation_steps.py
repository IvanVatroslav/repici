"""Steps for the moderators' administration (Django admin, at desktop size)."""

from http import HTTPStatus
from urllib.parse import urljoin

from behave import given, then, when
from playwright.sync_api import expect
from support import admin, photos, ui, web
from support.scenario import page, person, report, split_list, visitor

# A conversation's link ends in its id and then its token.
CONVERSATION_ID_PART = -2


@when("the moderator signs in to the administration")
@given("the moderator has signed in to the administration")
def step_admin_login(context):
    p = page(context, "the moderator")
    admin.sign_in(p, context.base_url, context.cfg.admin_user, context.cfg.admin_password)


@then('the front page of the administration says "{text:Q}"')
def step_front_page_says(context, text):
    p = page(context, "the moderator")
    p.goto(context.base_url + "/admin/")
    expect(p.locator("#waiting-decisions")).to_contain_text(text)


@then("the front page of the administration lists {names}")
def step_front_page_lists(context, names):
    p = page(context, "the moderator")
    p.goto(context.base_url + "/admin/")
    models = p.locator("#content-main th[scope=row] a")
    for name in split_list(names):
        expect(models.filter(has_text=name).first).to_have_text(name)


@then('the list of reports offers the action "{action:Q}"')
def step_offers_action(context, action):
    p = page(context, "the moderator")
    p.goto(context.base_url + "/admin/reports/report/")
    expect(p.get_by_label("Akcija").locator("option", has_text=action)).to_have_count(1)


@when('{who:Person} follows "{text:Q}" on the front page of the administration')
def step_follow_front_page(context, who, text):
    p = page(context, who)
    p.goto(context.base_url + "/admin/")
    ui.click_and_wait(p, p.locator("#waiting-decisions a").filter(has_text=text))


@when("{who:Person} searches the reports for {owner:Person}'s email address written in capitals")
def step_search_by_email(context, who, owner):
    # The owner is looked up without making her the "she" of later steps.
    address = context.cast.get(owner).email.upper()
    p = page(context, who)
    p.goto(context.base_url + "/admin/reports/report/")
    p.locator("#searchbar").fill(address)
    ui.click_and_wait(p, p.locator('#changelist-search input[type="submit"]'))


@then(
    '{who:Person} sees the reports "{first:Q}" and "{second:Q}" in the list, and no email address'
)
def step_sees_two_reports(context, who, first, second):
    p = page(context, who)
    rows = p.locator("#result_list tbody tr")
    expect(rows).to_have_count(len((first, second)))
    for label in (first, second):
        expect(admin.row_of(p, report(context, label).public_id)).to_have_count(1)
    assert "@" not in p.locator("#result_list").inner_text(), "The list shows an email address"


def _same_photo_cell(context, label):
    p = page(context, "the moderator")
    p.goto(context.base_url + "/admin/reports/report/")
    return admin.row_of(p, report(context, label).public_id).locator("td.field-same_photo")


@then('in the list of reports "{label:Q}" has the same photo as "{other:Q}"')
def step_same_photo(context, label, other):
    cell = _same_photo_cell(context, label)
    expect(cell.get_by_role("link")).to_have_text([report(context, other).public_id])


@then('in the list of reports "{label:Q}" has the same photo as no other report')
def step_no_same_photo(context, label):
    expect(_same_photo_cell(context, label)).to_have_text("-")


@when("{who:Person} follows the link to the report with the same photo")
def step_follow_same_photo(context, who):
    p = page(context, who)
    ui.click_and_wait(p, p.locator(".field-same_photo a").first)


@then('{who:Person} is on the page of the report "{label:Q}" in the administration')
def step_on_admin_page(context, who, label):
    p = page(context, who)
    expect(p.locator("#content")).to_contain_text(report(context, label).public_id)
    expect(p.locator("#id_name")).to_have_value(label)


@when('{who:Person} hides the report "{label:Q}"')
@when("{who:Person} hides the report")
def step_hide(context, who, label=None):
    admin.hide_report(page(context, who), context.base_url, report(context, label).public_id)


@when("{who:Person} opens the report's public page")
def step_open_public_page(context, who):
    p = page(context, who)
    response = p.goto(report(context).url)
    assert response.status == HTTPStatus.OK, f"The report's page answered {response.status}"


@then('{who:Person} sees the banner for staff "{text:Q}"')
def step_staff_banner(context, who, text):
    expect(page(context, who).locator("#staff-preview")).to_contain_text(text)


@then("the page asks search engines not to index it and offers no link preview")
def step_noindex(context):
    p = page(context, "the moderator")
    # Fetched again with the moderator's cookies: the header, not the page, says it.
    robots = p.request.get(p.url).headers.get("x-robots-tag")
    assert robots == "noindex", f"The staff preview's X-Robots-Tag is {robots!r}"
    expect(p.locator('meta[property^="og:"]')).to_have_count(0)


@then("the report is in no list, not even the one with resolved and expired reports")
def step_in_no_list(context):
    p = visitor(context).page
    for url in ("/oglasi/", "/oglasi/?scope=all", "/"):
        p.goto(context.base_url + url)
        links = p.locator(f'.card a[href$="/oglas/{report(context).public_id}/"]')
        assert links.count() == 0, f"The hidden report is still listed on {url}"


@then("the report is not in the map data")
def step_not_in_map(context):
    data = web.get(context.base_url + "/oglasi/karta.geojson?scope=all").json()
    ids = [f["properties"]["id"] for f in data["features"]]
    assert report(context).public_id not in ids, "The hidden report is still in the map data"


@then('Ana\'s manage page says "{text:Q}"')
def step_ana_manage_says(context, text):
    p = page(context, "Ana")
    p.goto(report(context).manage_url)
    expect(p.locator("main")).to_contain_text(text)


@then('Ana\'s manage page does not say "{text:Q}"')
def step_ana_manage_not_says(context, text):
    p = page(context, "Ana")
    p.goto(report(context).manage_url)
    expect(p.get_by_role("heading", level=1)).to_have_text("Upravljanje oglasom")
    expect(p.locator("main")).not_to_contain_text(text)


def _write(context, who, message, label=None, photo=None):
    someone = person(context, who)
    ui.send_contact_form(
        someone.page,
        report(context, label).url,
        message,
        email=someone.email,
        first_name=someone.first_name,
        photo=photos.make(photo, context.photo_dir) if photo else None,
    )
    return someone.page


@given('{who:Person} has written "{message:Q}" to the poster')
@given('{who:Person} has written "{message:Q}" to the poster of "{label:Q}"')
def step_has_written(context, who, message, label=None, photo=None):
    p = _write(context, who, message, label, photo)
    expect(p.get_by_role("heading", level=1)).to_have_text("Provjeri e-mail")
    someone = person(context, who)
    email = context.mailbox.wait_for(someone.email, subject="Otvori da dobiješ odgovor o oglasu")[
        -1
    ]
    link = next(u for u in email.links if "/razgovor/" in u)
    context.conversations[someone.name] = link.rstrip("/").split("/")[CONVERSATION_ID_PART]
    context.thread_links = {**getattr(context, "thread_links", {}), someone.name: link}


@when('{who:Person} writes "{message:Q}" to the poster of "{label:Q}"')
def step_write_to(context, who, message, label):
    p = _write(context, who, message, label)
    expect(p.get_by_role("heading", level=1)).to_have_text("Provjeri e-mail")


@given(
    '{who:Person} has written "{message:Q}" to the poster and reported the conversation '
    'because "{reason:Q}"'
)
@given(
    '{who:Person} has written "{message:Q}" with the photo "{photo:Q}" to the poster and '
    'reported the conversation because "{reason:Q}"'
)
def step_written_and_flagged(context, who, message, reason, photo=None):
    step_has_written(context, who, message, photo=photo)
    someone = person(context, who)
    email = context.mailbox.to(someone.email)[-1]
    p = someone.page
    p.goto(next(u for u in email.links if "/razgovor/" in u))
    p.get_by_text("Prijavi ovaj razgovor").click()
    p.get_by_label("Što nije u redu?").fill(reason)
    ui.click_and_wait(p, p.get_by_role("button", name="Prijavi moderatoru"))
    expect(p.locator(".messages")).to_contain_text("Moderator će pregledati")


@when('{who:Person} tries to write "{message:Q}" to the poster of "{label:Q}"')
def step_try_write_to(context, who, message, label):
    _write(context, who, message, label)


@then('{who:Person}\'s manage page of "{label:Q}" lists no conversations')
def step_manage_of_none(context, who, label):
    p = page(context, who)
    p.goto(report(context, label).manage_url)
    expect(p.locator("ul.conversations > li")).to_have_count(0)


@then('{who:Person}\'s manage page of "{label:Q}" lists {n:N} conversation')
@then('{who:Person}\'s manage page of "{label:Q}" lists {n:N} conversations')
def step_manage_of_count(context, who, label, n):
    p = page(context, who)
    p.goto(report(context, label).manage_url)
    expect(p.locator("ul.conversations > li")).to_have_count(n)


@when("{who:Person} opens the conversations that were reported")
def step_open_flagged(context, who):
    p = page(context, who)
    p.goto(context.base_url + "/admin/messaging/conversation/")
    flt = p.locator('#changelist-filter details[data-filter-title="prijavio sudionik"]')
    ui.click_and_wait(p, flt.get_by_role("link", name="Da", exact=True))


@then("{who:Person} sees only Marko's conversation in the list")
def step_only_marko(context, who):
    rows = page(context, who).locator("#result_list tbody tr")
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text(context.conversations["Marko"])


@when("{who:Person} opens Marko's conversation")
def step_open_marko_admin(context, who):
    p = page(context, who)
    ui.click_and_wait(p, p.get_by_role("link", name=context.conversations["Marko"]))


@when("{who:Person} finds Marko's conversation in the administration")
def step_find_marko_admin(context, who):
    p = page(context, who)
    conversation = context.conversations["Marko"]
    p.goto(f"{context.base_url}/admin/messaging/conversation/?q={conversation}")
    ui.click_and_wait(p, p.get_by_role("link", name=conversation))


@then('the message "{body:Q}" warns of "{warnings:Q}"')
def step_message_warns(context, body, warnings):
    p = page(context, "the moderator")
    row = p.locator("tr").filter(has=p.locator("td.field-body", has_text=body))
    expect(row.locator("td.field-page_warnings")).to_have_text(warnings)


@then("{who:Person} sees a {colour:w} photo among the messages")
def step_admin_sees_photo(context, who, colour):
    p = page(context, who)
    image = p.locator('img[src*="/razgovor/"]')
    expect(image).to_have_count(1)
    response = p.request.get(urljoin(p.url, image.get_attribute("src")))
    assert response.status == HTTPStatus.OK, (
        f"The moderator's photo link answered {response.status}"
    )
    average = photos.average_colour(response.body())
    assert photos.close_to(average, photos.COLOURS[colour]), (
        f"The photo should look {colour}; its average colour is {average}"
    )


@when("{who:Person} clears the report of Marko's conversation")
def step_clear_report(context, who):
    admin.run_action(
        page(context, who),
        context.conversations["Marko"],
        "Ukloni oznaku prijave i proslijedi zadržane poruke",
    )


@when("{who:Person} blocks the sender of Marko's conversation")
def step_block(context, who):
    p = page(context, who)
    p.goto(context.base_url + "/admin/messaging/conversation/")
    admin.run_action(p, context.conversations["Marko"], "Blokiraj pošiljatelja i zatvori razgovor")
