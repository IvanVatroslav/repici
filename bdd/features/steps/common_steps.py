"""Steps shared by every feature: seeing things, links and buttons, emails,
and reports posted as a starting point."""

import re
from http import HTTPStatus

from behave import given, then, when
from playwright.sync_api import expect
from support import connections, marker, ui, web
from support.mailbox import MAIL_POLL_S, MAIL_WAIT_S
from support.scenario import (
    PRINTED_CODE_LENGTH,
    page,
    person,
    post_as,
    report,
    split_list,
    visitor,
)

# How much of a page, a source or an email a failed check shows.
SHOWN_TEXT_CHARS = 1500
SHOWN_SOURCE_CHARS = 2000
SHOWN_BODY_CHARS = 200
SHOWN_START_CHARS = 300
# The worker tries a failed job again after 30 seconds (jobs/queue.py), so
# an email that needed a retry may take this long.
RETRIED_MAIL_WAIT_S = 90

# --- Starting points -------------------------------------------------------------


@given("{who:Person} has posted a {kind:Kind} {species:Species} report")
def step_posted(context, who, kind, species):
    post_as(context, who, kind, species)


@given('{who:Person} has posted a {kind:Kind} {species:Species} report named "{name:Q}"')
def step_posted_named(context, who, kind, species, name):
    post_as(context, who, kind, species, name=name)


@given("{who:Person} has posted a {kind:Kind} {species:Species} report in {place}")
@when("{who:Person} posts a {kind:Kind} {species:Species} report in {place}")
def step_posted_in(context, who, kind, species, place):
    post_as(context, who, kind, species, place=place)


@given('{who:Person} has posted a lost cat report named "{name:Q}" with the secret mark "{mark:Q}"')
def step_posted_secret(context, who, name, mark):
    post_as(context, who, "lost", "cat", name=name, secret_mark=mark)


@given(
    '{who:Person} has posted a lost cat report named "{name:Q}" with the microchip number '
    '"{chip:Q}"'
)
def step_posted_chip(context, who, name, chip):
    post_as(context, who, "lost", "cat", name=name, microchip=chip)


@given('{who:Person} has posted a lost cat report named "{name:Q}" with the video link "{link:Q}"')
def step_posted_video(context, who, name, link):
    post_as(context, who, "lost", "cat", name=name, video=link)


# The optional public extras, by the names a table in a scenario uses.
EXTRAS = {
    "video link": "video",
    "fundraiser link": "fundraiser",
    "IBAN": "iban",
    "account holder": "holder",
}


@given('{who:Person} has posted a lost cat report named "{name:Q}" with:')
def step_posted_with_extras(context, who, name):
    fields = {EXTRAS[row["detail"]]: row["value"] for row in context.table}
    post_as(context, who, "lost", "cat", name=name, **fields)


@given("{who:Person} has posted {n:N} reports")
def step_posted_n(context, who, n):
    for i in range(1, n + 1):
        post_as(context, who, "lost", "cat", name=f"Maca {i}")


@given(
    "{who:Person} has posted a spotted {species:Species} report without agreeing to be contacted"
)
def step_posted_no_contact(context, who, species):
    post_as(context, who, "spotted", species, contact=False)


@given("these reports were posted")
@given("these reports were posted:")
def step_reports_table(context):
    for row in context.table:
        fields = {"place": row["place"]}
        if "name" in row.headings and row["name"]:
            fields["name"] = row["name"]
        if "area" in row.headings and row["area"]:
            fields["area"] = row["area"]
        if "sex" in row.headings and row["sex"]:
            fields["sex"] = row["sex"]
        post_as(context, row["poster"], row["kind"], row["animal"], **fields)


# --- Navigating ------------------------------------------------------------------


@when("{who:Person} opens the home page")
def step_home(context, who):
    page(context, who).goto(context.base_url + "/")


@when("{who:Person} opens the report page")
@when('{who:Person} opens the report page of "{label:Q}"')
@given("{who:Person} opens the report page")
def step_open_report(context, who, label=None):
    page(context, who).goto(report(context, label).url)


@when('{who:Person} follows "{text:Q}"')
def step_follow(context, who, text):
    p = page(context, who)
    ui.click_and_wait(p, p.get_by_role("link", name=text).first)


@when('{who:Person} presses "{text:Q}"')
def step_press(context, who, text):
    p = page(context, who)
    ui.click_and_wait(p, p.get_by_role("button", name=text))


@given("{who:Person} is on the connection {address}")
@when("{who:Person} is on the connection {address}")
def step_on_connection(context, who, address):
    connections.move(person(context, who), address)


@when("{who:Person} moves to a connection of her own")
@when("{who:Person} moves to a connection of his own")
def step_own_connection(context, who):
    connections.move_to_own(context, person(context, who))


@when("{who:Person} reaches the site without going through its proxy")
def step_without_proxy(context, who):
    # No X-Forwarded-For at all, as a request straight to the app's port.
    person(context, who).browser_context.set_extra_http_headers({})


@given("{who:Person} uses a different browser")
@when("{who:Person} uses a different browser")
def step_new_browser(context, who):
    someone = person(context, who)
    context.cast.new_browser(someone)


# --- Seeing ----------------------------------------------------------------------


@then('{who:Person} is told "{text:Q}"')
@then('{who:Person} sees "{text:Q}"')
def step_told(context, who, text):
    p = page(context, who)
    try:
        expect(p.locator("body")).to_contain_text(text)
    except AssertionError as exc:
        raise AssertionError(
            f"Expected {person(context, who).name} to be told {text!r} on {p.url}, "
            f"but the page says:\n{ui.visible_text(p)[:SHOWN_TEXT_CHARS]}"
        ) from exc


@then('{who:Person} does not see "{text:Q}"')
def step_not_see(context, who, text):
    p = page(context, who)
    ui.wait_for_page_without_error(p)
    body = ui.visible_text(p)
    assert text not in body, f"{person(context, who).name} should not see {text!r} on {p.url}"


@then('the report page shows "{text:Q}"')
def step_report_shows(context, text):
    p = page(context, "she" if getattr(context, "last_person", None) else "a stranger")
    if p.url != report(context).url:
        p.goto(report(context).url)
    expect(p.locator("main")).to_contain_text(text)


@then('the report page does not show "{text:Q}"')
def step_report_not_shows(context, text):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.get_by_role("heading", level=1)).to_be_visible()
    expect(p.locator("main")).not_to_contain_text(text)


@then("the report page shows {n:N} photo")
@then("the report page shows {n:N} photos")
def step_report_photo_count(context, n):
    p = visitor(context).page
    p.goto(report(context).url)
    count = p.locator(".gallery img").count()
    assert count == n, f"Expected the report page to show {n} photo(s), it shows {count}"


@then("the list of reports is empty")
def step_list_empty(context):
    p = visitor(context).page
    p.goto(context.base_url + "/oglasi/?scope=all")
    titles = ui.card_titles(p)
    assert not titles, f"Expected no reports in the list, but it shows {titles}"
    expect(p.locator("main")).to_contain_text("Nema oglasa za odabrane filtre.")


@then("the report is not in the list of active reports")
def step_not_in_active_list(context):
    p = visitor(context).page
    p.goto(context.base_url + "/oglasi/")
    links = p.locator(f'.card a[href$="/oglas/{report(context).public_id}/"]')
    assert links.count() == 0, "The report is still listed among active reports"


@then("the report is in the list that includes resolved and expired reports")
def step_in_all_list(context):
    p = visitor(context).page
    p.goto(context.base_url + "/oglasi/")
    ui.choose_filter(p, "Status oglasa", "I riješene i istekle")
    p.get_by_role("button", name="Primijeni").click()
    links = p.locator(f'.card a[href$="/oglas/{report(context).public_id}/"]')
    assert links.count() == 1, "The report is missing from the list that includes all reports"


@then("the report's public page no longer exists")
def step_public_gone(context):
    response = web.get(report(context).url)
    assert response.status == HTTPStatus.NOT_FOUND, (
        f"Expected 404 for the deleted report, got {response.status}"
    )
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.get_by_role("heading", level=1)).to_have_text("Ovdje nema oglasa")


def _says_being_checked(context, url: str) -> None:
    # People who scan a poster must not conclude the animal is home, and the
    # page must not keep showing a report a moderator has not looked at yet.
    own = report(context)
    response = web.get(url)
    assert response.status == HTTPStatus.NOT_FOUND, f"{url} answered {response.status}, not 404"
    source = response.text
    assert "Ovaj oglas privremeno provjeravamo. Pokušaj ponovno kasnije." in source, source[
        :SHOWN_SOURCE_CHARS
    ]
    assert response.headers.get("x-robots-tag") == "noindex", f"{url} may be indexed"
    shown = [
        text
        for text in (own.name, own.area, own.public_id, 'property="og:', *own.photo_urls)
        if text and text in source
    ]
    assert not shown, f"{url}, the page of a report being checked, shows {shown}"
    p = visitor(context).page
    p.goto(url)
    expect(p.get_by_role("heading", level=1)).to_have_text("Oglas na provjeri")


@then("the report's public page says it is being checked and shows nothing of the report")
def step_public_being_checked(context):
    _says_being_checked(context, report(context).url)


@then("the report's short address says it is being checked and shows nothing of the report")
def step_short_being_checked(context):
    # As printed on posters and share images: the first six characters in capitals.
    _says_being_checked(
        context, f"{context.base_url}/{report(context).public_id[:PRINTED_CODE_LENGTH].upper()}"
    )


@then("the report's whole code typed as a short address says the same")
def step_whole_code_being_checked(context):
    _says_being_checked(context, f"{context.base_url}/{report(context).public_id.upper()}")


# --- Email -----------------------------------------------------------------------


@given("the mail server turns away the next email to {who:Person}")
def step_refuse_next(context, who):
    context.mailbox.refuse_next(person(context, who).email)


@then('{who:Person} receives an email "{subject:Q}" once the mail server takes it')
def step_receives_after_retry(context, who, subject):
    # The worker tries a failed job again after 30 seconds (jobs/queue.py).
    someone = person(context, who)
    context.last_email = context.mailbox.wait_for(
        someone.email, subject=subject, timeout=RETRIED_MAIL_WAIT_S
    )[-1]


@given('{who:Person} has received the email "{subject:Q}"')
@then('{who:Person} receives an email "{subject:Q}"')
def step_receives(context, who, subject):
    someone = person(context, who)
    context.last_email = context.mailbox.wait_for(someone.email, subject=subject)[-1]


@then('{who:Person} receives an email "{subject:Q}" containing "{text:Q}"')
def step_receives_containing(context, who, subject, text):
    someone = person(context, who)
    emails = context.mailbox.wait_for(someone.email, subject=subject)
    matching = [m for m in emails if text in m.body]
    if not matching:
        # A later email may still be on its way.
        emails = _wait_containing(context, someone.email, subject, text)
        matching = [m for m in emails if text in m.body]
    context.last_email = matching[-1]


def _wait_containing(context, address, subject, text, timeout=MAIL_WAIT_S):
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        emails = [m for m in context.mailbox.to(address) if subject in m.subject]
        if any(text in m.body for m in emails):
            return emails
        time.sleep(MAIL_POLL_S)
    bodies = [m.body for m in context.mailbox.to(address)]
    raise AssertionError(
        f"Expected an email {subject!r} to {address} containing {text!r}; it received: {bodies}"
    )


@then('{who:Person} receives an email "{subject:Q}" with her private link')
@then('{who:Person} receives an email "{subject:Q}" with his private link')
def step_receives_private_link(context, who, subject):
    someone = person(context, who)
    email = context.mailbox.wait_for(someone.email, subject=subject)[-1]
    link = email.link_containing(f"/oglas/{report(context).public_id}/vlasnik/")
    assert re.search(r"/vlasnik/[\w-]{20,}/$", link), f"No private token in the link {link}"
    context.last_email = email


@when('{who:Person} opens the private link from the email "{subject:Q}"')
@given('{who:Person} opens the private link from the email "{subject:Q}"')
def step_open_private_link(context, who, subject):
    someone = person(context, who)
    fragment = "/vlasnik/"
    if context.report is not None:
        fragment = f"/oglas/{context.report.public_id}/vlasnik/"
    email = context.mailbox.wait_until(
        someone.email,
        lambda m: subject in m.subject and fragment in m.body,
        f"{subject!r} with a link to {fragment}",
    )
    link = email.link_containing(fragment)
    context.opened_private_links = [*getattr(context, "opened_private_links", []), link]
    someone.page.goto(link)


@then("{who:Person} has received exactly {n:N} email")
@then("{who:Person} has received exactly {n:N} emails")
def step_exactly(context, who, n):
    someone = person(context, who)
    if n:
        context.mailbox.wait_for(someone.email, count=n)
    emails = context.mailbox.to(someone.email)
    assert len(emails) == n, (
        f"Expected {someone.name} to have received exactly {n} email(s), "
        f"but got {[m.subject for m in emails]}"
    )


@then('{who:Person} has received no email "{subject:Q}"')
def step_no_email(context, who, subject):
    someone = person(context, who)
    marker.wait_for_worker(context)
    emails = [m for m in context.mailbox.to(someone.email) if subject in m.subject]
    assert not emails, f"{someone.name} should not have received {subject!r}, got {len(emails)}"


@then('{who:Person} has received at most {n:N} emails "{subject:Q}"')
def step_at_most_subject(context, who, n, subject):
    someone = person(context, who)
    marker.wait_for_worker(context)
    emails = [m for m in context.mailbox.to(someone.email) if subject in m.subject]
    assert len(emails) <= n, (
        f"Expected {someone.name} to have received at most {n} email(s) {subject!r}, "
        f"got {len(emails)}: {[m.body[:SHOWN_BODY_CHARS] for m in emails]}"
    )


@then('{who:Person} has received exactly {n:N} email "{subject:Q}"')
@then('{who:Person} has received exactly {n:N} emails "{subject:Q}"')
def step_exactly_subject(context, who, n, subject):
    someone = person(context, who)
    if n:
        context.mailbox.wait_for(someone.email, subject=subject, count=n)
    emails = [m for m in context.mailbox.to(someone.email) if subject in m.subject]
    assert len(emails) == n, (
        f"Expected {someone.name} to have received exactly {n} email(s) {subject!r}, "
        f"got {len(emails)}: {[m.body[:SHOWN_BODY_CHARS] for m in emails]}"
    )


def items(text: str) -> list[str]:
    return split_list(text)


@then('the email "{subject:Q}" to {who:Person} begins with "{text:Q}"')
def step_email_begins(context, subject, who, text):
    emails = context.mailbox.wait_for(person(context, who).email, subject=subject)
    first = emails[-1].body.lstrip()
    assert first.startswith(text), f"The email begins:\n{first[:SHOWN_START_CHARS]}"


# A person taps the first link of an email; it must be the one that confirms.
FIRST_LINKS = {
    "her private link": r"/vlasnik/[\w-]{20,}/$",
    "his conversation link": r"/razgovor/[^/]+/[\w-]{20,}/$",
}


@then('the first link in the email "{subject:Q}" to {who:Person} is {which}')
def step_email_first_link(context, subject, who, which):
    links = context.mailbox.wait_for(person(context, who).email, subject=subject)[-1].links
    assert links and re.search(FIRST_LINKS[which], links[0]), f"The links, in order: {links}"


@then('the last link in the email "{subject:Q}" to {who:Person} is the report\'s public page')
def step_email_last_link_public(context, subject, who):
    links = context.mailbox.wait_for(person(context, who).email, subject=subject)[-1].links
    public = f"/oglas/{report(context).public_id}/"
    assert links and links[-1].endswith(public), f"The links, in order: {links}"
