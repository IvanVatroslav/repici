"""Steps for managing a report: private links, the browser cookie, edits,
photos, resolving, extending, deleting and asking for new links."""

import re
from http import HTTPStatus

from behave import given, then, when
from playwright.sync_api import expect
from support import english, photos, ui, web
from support.scenario import own_report, page, person, report, split_list, visitor

# The manage page's sections are headed by an h2.
SECTION_HEADING_LEVEL = 2

MANAGE_TITLE = "Upravljanje oglasom"
OWNER_ACTIONS = ("Uredi podatke", "Označi oglas kao riješen", "Obriši oglas i moje podatke")


@when("{who:Person} opens the manage page of her report")
@given("{who:Person} opens the manage page of her report")
def step_open_manage(context, who):
    p = page(context, who)
    p.goto(report(context).url)
    ui.click_and_wait(p, p.get_by_role("link", name="Upravljaj oglasom"))


@then("{who:Person} sees the manage page of her report")
def step_sees_manage(context, who):
    p = page(context, who)
    expect(p.get_by_role("heading", level=1)).to_have_text(MANAGE_TITLE)
    link = p.get_by_role("link", name="Pogledaj javnu stranicu oglasa")
    expect(link).to_have_attribute("href", f"/oglas/{report(context).public_id}/")


@when("{who:Person} opens the manage page of the report")
def step_stranger_manage(context, who):
    page(context, who).goto(report(context).manage_url)


@when("{who:Person} opens the manage page with a made-up private link")
def step_stranger_fake_link(context, who):
    page(context, who).goto(report(context).manage_url + "izmisljeni-token-1234567890abcdef/")


@then(
    "the manage addresses of the report and of a report that was never posted answer alike, "
    "with or without a made-up private link"
)
def step_manage_answers_alike(context):
    real = report(context).manage_url
    # A well-formed id (the id alphabet, ten characters) that no report has.
    never_posted = real.replace(f"/{report(context).public_id}/", "/2222222222/")
    for url in (real, never_posted):
        for address in (url, url + "izmisljeni-token-1234567890abcdef/"):
            response = web.get(address)
            assert response.status == HTTPStatus.FORBIDDEN, (
                f"{address} answered {response.status}, not 403"
            )
            assert "Ne možemo potvrditi da je ovo tvoj oglas" in response.text, address


@then("{who:Person} is offered no way to edit, resolve or delete the report")
def step_no_owner_actions(context, who):
    main = page(context, who).locator("main")
    for name in OWNER_ACTIONS:
        expect(main.get_by_text(name, exact=False)).to_have_count(0)


@when('{who:Person} sends the "{action:Q}" form of the report')
def step_send_form_directly(context, who, action):
    p = page(context, who)
    p.goto(report(context).url)  # any page with a form gives the browser a CSRF token
    token = p.locator('input[name="csrfmiddlewaretoken"]').first.input_value()
    path = {"resolve": "rijeseno/", "delete": "obrisi/", "extend": "produlji/"}[action]
    response = p.request.post(
        report(context).manage_url + path,
        form={"csrfmiddlewaretoken": token},
        headers={"Referer": report(context).url},
        max_redirects=0,
    )
    assert response.status == HTTPStatus.FORBIDDEN, (
        f"A stranger's {action!r} request should be refused with 403, got {response.status}"
    )


@then("a visitor sees the report is still active")
def step_still_active(context):
    p = visitor(context).page
    p.goto(report(context).url)
    # An active report shows no status chip ("Aktivan" is the usual case) and
    # no notice that it has ended.
    expect(p.get_by_role("heading", level=1)).to_be_visible()
    expect(p.locator(".report-detail .badge-status")).to_have_count(0)
    expect(p.locator("main")).not_to_contain_text("Ovaj oglas je")


@then("a visitor sees the report is resolved")
def step_resolved(context):
    p = visitor(context).page
    p.goto(report(context).url)
    # A lost report says the animal is home, any other that it is closed (sharing.feature),
    # and the status chip says the same.
    band = p.locator(".status-band")
    expect(band).to_contain_text(re.compile("je kod kuće|je zatvoren"))
    chip = "Kod kuće" if "kod kuće" in band.inner_text() else "Zatvoren"
    expect(p.locator(".report-detail .badges")).to_contain_text(chip)


@then("the report's photos are no longer served")
def step_photos_gone(context):
    urls = report(context).photo_urls
    assert urls, "No photo addresses were recorded for the report"
    for url in urls:
        status = web.get(url).status
        assert status == HTTPStatus.NOT_FOUND, (
            f"The deleted report's photo {url} is still served ({status})"
        )


def _first_email_link(context):
    first = context.mailbox.wait_for(
        report(context).email, subject="Još jedan korak: potvrdi e-mail za svoj oglas"
    )[0]
    return first.link_containing("/vlasnik/")


@then("the private link from the email no longer opens the manage page")
@then("the private link from the first email no longer opens the manage page")
def step_old_link_dead(context):
    link = _first_email_link(context)
    response = web.get(link)
    assert response.status in (HTTPStatus.FORBIDDEN, HTTPStatus.NOT_FOUND), (
        f"The old private link should no longer work, but it answered {response.status}"
    )
    p = visitor(context).page
    p.goto(link)
    expect(p.get_by_role("heading", level=1)).not_to_have_text(MANAGE_TITLE)


@when('{who:Person} fills in "{label:Q}" with her email address')
def step_fill_own_email(context, who, label):
    someone = person(context, who)
    ui.fill(someone.page, label, someone.email)


@when('{who:Person} opens the link for "{label:Q}" from that email')
def step_open_link_for(context, who, label):
    email = context.last_email
    link = email.link_containing(f"/oglas/{report(context, label).public_id}/vlasnik/")
    page(context, who).goto(link)


def _ask_links(p, base_url, address):
    p.goto(base_url + "/")
    ui.click_and_wait(p, p.get_by_role("link", name="Pošalji mi moje poveznice"))
    ui.fill(p, "Tvoja e-mail adresa", address)
    ui.click_and_wait(p, p.get_by_role("button", name="Pošalji poveznice"))


@when('{who:Person} asks for new links for "{address:Q}"')
def step_ask_links_for(context, who, address):
    _ask_links(page(context, who), context.base_url, address)
    context.asked_addresses = [*getattr(context, "asked_addresses", []), address]


@when("{who:Person} asks for new links for her own address")
@when("{who:Person} asks for new links for his own address")
def step_ask_own_links(context, who):
    someone = person(context, who)
    _ask_links(someone.page, context.base_url, someone.email)


@then("nobody else has been sent links")
def step_nobody_else(context):
    others = [
        m
        for m in context.mailbox.all()
        if "Tvoje poveznice" in m.subject and report(context).email not in m.to
    ]
    assert not others, f"Links were sent to other addresses: {[m.to for m in others]}"


# --- Photos on the edit page -------------------------------------------------------


def _open_edit(context, who):
    p = page(context, who)
    own = own_report(context, who)
    if f"/oglas/{own.public_id}/" not in p.url or "/uredi/" not in p.url:
        p.goto(own.url)
        ui.click_and_wait(p, p.get_by_role("link", name="Upravljaj oglasom"))
        ui.click_and_wait(p, p.get_by_role("link", name="Uredi podatke"))
    return p


@given('{who:Person} has added the photo "{names:Q}" on the edit page')
@given('{who:Person} has added the photos "{names:Q}" on the edit page')
@when('{who:Person} adds the photo "{names:Q}" on the edit page')
@when('{who:Person} adds the photos "{names:Q}" on the edit page')
def step_add_on_edit(context, who, names):
    p = _open_edit(context, who)
    ui.add_photos(p, context.photo_dir, split_list(names))
    ui.click_and_wait(p, p.get_by_role("button", name="Spremi promjene"))


@when('{who:Person} chooses the photo "{names:Q}" on the edit page')
@when('{who:Person} chooses the photos "{names:Q}" on the edit page')
def step_choose_on_edit(context, who, names):
    ui.add_photos(_open_edit(context, who), context.photo_dir, split_list(names))


@then('the field "{label:Q}" on the edit page still holds "{text:Q}"')
def step_edit_field_holds(context, label, text):
    expect(page(context, "Ana").get_by_label(label)).to_have_value(text)


def _photo_item(p, number: int):
    return p.locator("ul.photo-manage > li").nth(number - 1)


@when("{who:Person} chooses to show photo {n:N} first")
def step_cover(context, who, n):
    p = _open_edit(context, who)
    ui.click_and_wait(p, _photo_item(p, n).get_by_role("button", name="Prikaži prvu"))


@when("{who:Person} removes photo {n:N}")
def step_remove_photo(context, who, n):
    p = _open_edit(context, who)
    ui.click_and_wait(p, _photo_item(p, n).get_by_role("button", name="Ukloni"))


def _download(context, src: str) -> bytes:
    url = context.base_url + src if src.startswith("/") else src
    response = web.get(url)
    assert response.status == HTTPStatus.OK, f"{url} is not served ({response.status})"
    return response.body


@then("the first photo on the report page looks {colour}")
def step_first_photo_colour(context, colour):
    p = visitor(context).page
    p.goto(report(context).url)
    src = p.locator(".gallery img").first.get_attribute("src")
    avg = photos.average_colour(_download(context, src))
    assert photos.close_to(avg, photos.COLOURS[colour]), (
        f"The first photo on the report page should look {colour}; average colour {avg}"
    )


@then("the report's card in the list shows the {colour} photo")
def step_card_photo(context, colour):
    p = visitor(context).page
    p.goto(context.base_url + "/oglasi/")
    card = p.locator(f'.card:has(a[href$="/oglas/{report(context).public_id}/"])')
    src = card.locator("img").get_attribute("src")
    avg = photos.average_colour(_download(context, src))
    assert photos.close_to(avg, photos.COLOURS[colour]), (
        f"The report's card should show the {colour} photo; average colour {avg}"
    )


def _edit_page(context):
    p = page(context, "Ana")
    _open_edit(context, "Ana")
    return p


@then("the edit page offers no way to remove the last photo")
def step_no_remove(context):
    p = _edit_page(context)
    expect(p.get_by_role("button", name="Ukloni")).to_have_count(0)


@then('the edit page explains "{text:Q}"')
def step_edit_explains(context, text):
    expect(_edit_page(context).locator("#photos")).to_contain_text(text)


@then('the edit page says "{text:Q}"')
def step_edit_error(context, text):
    p = page(context, "Ana")
    errors = p.locator("#photos .errors").all_inner_texts()
    assert any(text in e for e in errors), f"Expected the error {text!r}; the page shows {errors}"


@then("the edit page offers no way to add photos")
def step_no_add(context):
    p = _edit_page(context)
    expect(ui.photo_input(p)).to_have_count(0)


# --- The contact switch on the manage page ---------------------------------------------


@then("{who:Person} is offered no way to turn off the contact form")
def step_no_contact_off(context, who):
    expect(
        page(context, who).get_by_role("button", name="Isključi obrazac za kontakt")
    ).to_have_count(0)


@when("{who:Person} sends the form that turns off the contact form anyway")
def step_force_contact_off(context, who):
    p = page(context, who)
    token = p.locator('input[name="csrfmiddlewaretoken"]').first.input_value()
    response = p.request.post(
        report(context).manage_url + "kontakt/",
        form={"csrfmiddlewaretoken": token, "allow": "0"},
        headers={"Referer": report(context).manage_url},
    )
    assert response.ok, f"Sending the form failed with {response.status}"
    # The answer is the manage page again (after a redirect) with the outcome.
    p.set_content(response.text())


@then("a visitor of the report page is offered the contact form")
def step_visitor_offered_form(context):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.get_by_label("Tvoja poruka")).to_be_visible()
    expect(p.get_by_role("button", name="Pošalji poruku")).to_be_visible()


@then('the manage page says so once, in its one lavender tile titled "{title:Q}"')
def step_one_email_tile(context, title):
    p = page(context, "Ana")
    tiles = ui.lavender_tiles(p)
    assert len(tiles) == 1 and title in tiles[0], f"Expected one lavender tile {title!r}: {tiles}"
    said = p.locator("main").inner_text().count("Dok to ne učiniš")
    assert said == 1, f"The manage page tells her to open the link {said} times"
    order = p.locator("main").evaluate(
        """main => ['#email-step-title', '#spread-title', '.manage-actions']
            .map(s => main.querySelector(s).getBoundingClientRect().top)"""
    )
    assert order == sorted(order), f"Expected the tile, sharing, then the actions: {order}"
    edit = p.get_by_role("link", name="Uredi podatke")
    colour = edit.evaluate("el => getComputedStyle(el).backgroundColor")
    assert colour == "rgb(255, 255, 255)", f'"Uredi podatke" should be outlined; it is {colour}'


@then("next to extending it the manage page says when the report expired")
def step_says_expired(context):
    note = page(context, "she").locator(".manage-actions .help").first
    expect(note).to_have_text(re.compile(r"^Istekao \d{1,2}\. \d{1,2}\. \d{4}\.$"))


@then('the messages section on {who:Person}\'s page is headed "{heading:Q}"')
def step_messages_heading(context, who, heading):
    section = page(context, who).locator("main #contact")
    expect(section.get_by_role("heading", level=SECTION_HEADING_LEVEL)).to_have_text(heading)
    context.messages_section = section


@then('its words "{words:Q}" link to the manage page of her report')
@then('its words "{words:Q}" link to the English manage page of her report')
def step_messages_link(context, words):
    prefix = "/en" if english.is_english(context.messages_section.page) else ""
    link = context.messages_section.get_by_role("link", name=words, exact=True)
    expect(link).to_have_attribute("href", f"{prefix}/oglas/{report(context).public_id}/vlasnik/")
