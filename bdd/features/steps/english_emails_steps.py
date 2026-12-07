"""Steps for english_emails.feature: emails in the reader's language.

An email "in English" has every link to the site under /en/ and, its site
name aside, no Croatian letters (the scenarios' reports have none in their
own text). An email "in Croatian" has no /en/ link and its known Croatian
subject. English pages are told by `<html lang="en">`, not by their words,
which are still being written.
"""

import re

from behave import then, when
from playwright.sync_api import expect
from support import english, reminders, ui
from support import leaks as leak_check
from support.mailbox import Email
from support.scenario import person, remember_report, report, visitor

METRES_PER_KM = 1000

# Grouped alerts and emails about finds nearby wait for their interval.
GROUPED_TIMEOUT = 60

CROATIAN_SUBJECT = {
    "the private link to her report": "Još jedan korak: potvrdi e-mail za svoj oglas",
    "a new message": "Nova poruka o oglasu",
    "the link to his conversation": "Otvori da dobiješ odgovor",
}


def _bases(context) -> tuple[str, ...]:
    """The site's addresses: this scenario's app and the main one, whose
    address the worker writes into every email."""
    return (context.base_url, context.cfg.base_url)


def _english_report(context):
    return getattr(context, "english_report", None) or report(context)


def _wait(context, who, fragment: str, description: str, contains: str = "") -> Email:
    someone = person(context, who)
    email = context.mailbox.wait_until(
        someone.email,
        lambda m: fragment in m.body and contains in m.body,
        description,
        timeout=GROUPED_TIMEOUT,
    )
    context.last_email = email
    return email


def _assert_english(context, email: Email) -> None:
    links = english.site_links(email, _bases(context))
    assert links, f"The email {email.subject!r} has no link to the site"
    croatian = english.english_links_missing(links, _bases(context))
    assert not croatian, f"The English email {email.subject!r} links Croatian pages: {croatian}"
    letters = english.croatian_letters(email)
    assert not letters, f"The English email has Croatian letters {letters}:\n{email.text}"


def _assert_croatian(context, email: Email, subject: str) -> None:
    assert subject in email.subject, f"Expected the Croatian subject {subject!r}: {email.subject!r}"
    english_links = [link for link in email.links if "/en/" in link]
    assert not english_links, f"The Croatian email links English pages: {english_links}"


def _open_english(page, url: str) -> None:
    page.goto(url)
    ui.wait_for_page_without_error(page)
    assert english.is_english(page), f"{page.url} is not an English page"


# --- Posting and editing in English ----------------------------------------------


@when('{who:Person} posts a lost cat report named "{name:Q}" on the English site')
def step_post_english(context, who, name):
    _post_english(context, who, name, nearby_finds=False)


@when(
    '{who:Person} posts a lost cat report named "{name:Q}" on the English site, '
    "asking to hear about finds nearby"
)
def step_post_english_nearby(context, who, name):
    _post_english(context, who, name, nearby_finds=True)


def _post_english(context, who, name, nearby_finds: bool) -> None:
    someone = person(context, who)
    posted = english.post_report(
        someone.page,
        context.photo_dir,
        context.base_url,
        kind="lost",
        species="cat",
        poster=someone.name,
        email=someone.email,
        name=name,
        nearby_finds=nearby_finds,
    )
    context.english_report = remember_report(context, posted)


@when("{who:Person} saves the edit page of her report on the English site")
def step_save_edit_english(context, who):
    p = person(context, who).page
    _open_english(p, f"{context.base_url}/en/oglas/{report(context).public_id}/vlasnik/uredi/")
    english.submit(p, "form#report-edit")
    expect(p).to_have_url(re.compile(r"/en/oglas/[a-z0-9]+/vlasnik/$"))


# --- The owner's private link ------------------------------------------------------


def _owner_link_email(context, who) -> Email:
    fragment = f"/oglas/{_english_report(context).public_id}/vlasnik/"
    return _wait(context, who, fragment, f"with a private link to {fragment}")


@then("{who:Person} receives the email with the private link to her report, in English")
def step_owner_link_english(context, who):
    _assert_english(context, _owner_link_email(context, who))


@then("{who:Person} receives the email with the private link to her report, in Croatian")
def step_owner_link_croatian(context, who):
    email = _owner_link_email(context, who)
    _assert_croatian(context, email, CROATIAN_SUBJECT["the private link to her report"])


@when("{who:Person} opens the private link from that email")
@when("{who:Person} opens the private link from the email about her report")
@when("{who:Person} opens the link to her report from that email")
def step_open_owner_link(context, who):
    email = _owner_link_email(context, who)
    fragment = f"/oglas/{_english_report(context).public_id}/vlasnik/"
    person(context, who).page.goto(email.link_containing(fragment))


@then("{who:Person} is on the English manage page of her report")
def step_on_english_manage(context, who):
    p = person(context, who).page
    # With the emailed token in the address, or without it.
    manage = f"{context.base_url}/en/oglas/{report(context).public_id}/vlasnik/"
    expect(p).to_have_url(re.compile(rf"^{re.escape(manage)}([\w-]+/)?$"))
    ui.wait_for_page_without_error(p)
    assert english.is_english(p), f"{p.url} is not an English page"


# --- "Send me my links" ------------------------------------------------------------


@when("{who:Person} asks for her links on the English site")
def step_ask_links_english(context, who):
    someone = person(context, who)
    _open_english(someone.page, f"{context.base_url}/en/izgubljena-poveznica/")
    english.fill(someone.page, "email", someone.email)
    english.submit(someone.page, "form:has([name=email])")


@then("{who:Person} receives her links, in English")
def step_links_english(context, who):
    fragment = f"/en/oglas/{report(context).public_id}/vlasnik/"
    _assert_english(context, _wait(context, who, fragment, f"with a link to {fragment}"))


# --- Alerts --------------------------------------------------------------------------


@when("{who:Person} asks on the English site for alerts for cats within {km:N} km of {place}")
def step_alerts_english(context, who, km, place):
    someone = person(context, who)
    p = someone.page
    _open_english(p, f"{context.base_url}/en/obavijesti/")
    english.tick(p, "species", "cats")
    lat, lng = english.PLACES[place]
    english.fill(p, "lat", f"{lat:.6f}")
    english.fill(p, "lng", f"{lng:.6f}")
    english.field(p, "radius").select_option(str(km * METRES_PER_KM))
    english.fill(p, "email", someone.email)
    english.tick(p, "consent")
    english.submit(p, "#alert-form")


@then("{who:Person} receives the email to confirm her alerts, in English")
def step_alert_confirm_english(context, who):
    email = _wait(context, who, "/obavijesti/potvrdi/", "with a link to confirm alerts")
    _assert_english(context, email)


@when("{who:Person} confirms her alerts from that email")
def step_confirm_alerts(context, who):
    p = person(context, who).page
    _open_english(p, context.last_email.link_containing("/en/obavijesti/potvrdi/"))
    english.submit(p, "main form[method=post]")
    expect(p.locator("main form[method=post]")).to_have_count(0)


@then("{who:Person} receives an alert about that report, in English")
def step_alert_english(context, who):
    fragment = f"/en/oglas/{report(context).public_id}/"
    _assert_english(context, _wait(context, who, fragment, f"with a link to {fragment}"))


@then(
    "none of the private details appear in {who:Person}'s English alert "
    "or on the pages its links open"
)
def step_no_leaks_english_alert(context, who):
    fragment = f"/en/oglas/{report(context).public_id}/"
    email = _wait(context, who, fragment, f"with a link to {fragment}")
    links = english.site_links(email, _bases(context))
    assert links and not english.english_links_missing(links, _bases(context)), links
    found = {"the alert": leak_check.leaks(context.private, email.text)}
    p = visitor(context).page
    for link in links:
        p.goto(link)
        ui.wait_for_page_without_error(p)
        found[link] = leak_check.leaks(context.private, p.content() + ui.visible_text(p))
    leaks = {where: names for where, names in found.items() if names}
    assert not leaks, f"Private details leak: {leaks}"


@when("{who:Person} stops the alerts with the link from that email")
@when("{who:Person} stops the emails about finds nearby with the link from that email")
def step_stop(context, who):
    email = context.last_email
    links = re.findall(r"<([^>]+)>", email.headers.get("list-unsubscribe", ""))
    assert len(links) == 1 and links[0] in email.links, (
        f"The List-Unsubscribe header {links} is not the stop link in the text"
    )
    p = person(context, who).page
    _open_english(p, links[0])
    english.submit(p, "main form[method=post]")


@then("the English page says the alerts are stopped")
@then("the English page says the emails are stopped")
def step_stopped(context):
    p = person(context, "she").page
    ui.wait_for_page_without_error(p)
    assert english.is_english(p), f"{p.url} is not an English page"
    # The page that asked "stop?" is gone: the button worked.
    expect(p.locator("main form[method=post]")).to_have_count(0)
    _open_english(p, p.url)
    expect(p.locator("main form[method=post]")).to_have_count(0)


@then("{who:Person} receives the email about finds nearby, in English")
def step_nearby_english(context, who):
    email = _wait(context, who, "/obavijesti/u-blizini/odjava/", "about finds nearby")
    assert f"/en/oglas/{report(context).public_id}/" in email.body, email.body
    _assert_english(context, email)


# --- Reminders -----------------------------------------------------------------------


@then("{who:Person} receives the first reminder, in English")
def step_reminder_english(context, who):
    # Told apart by its link, not by its Croatian subject (reminders.SUBJECT).
    fragment = f"/oglas/{_english_report(context).public_id}/podsjetnik/"
    _wait(context, who, fragment, "with a reminder link")
    reminder = [m for m in context.mailbox.to(person(context, who).email) if fragment in m.body]
    email = context.last_email = reminder[0]
    _assert_english(context, email)


@then('its "{which:Q}" link opens an English page')
def step_reminder_link(context, which):
    public_id = _english_report(context).public_id
    link = context.last_email.link_containing(f"/en/oglas/{public_id}{reminders.LINK_PATH[which]}")
    p = person(context, "she").page
    _open_english(p, link)
    expect(p.locator("main form[method=post]")).to_have_count(1)


# --- Conversations -------------------------------------------------------------------


@when('{who:Person} writes "{message:Q}" to {owner:Person} from the {language} report page')
def step_write(context, who, message, owner, language):
    someone = person(context, who)
    prefix = {"English": "/en", "Croatian": ""}[language]
    p = someone.page
    p.goto(f"{context.base_url}{prefix}/oglas/{report(context).public_id}/")
    english.fill(p, "message", message)
    english.fill(p, "email", someone.email)
    english.tick(p, "consent")
    english.submit(p, "form:has([name=consent])")
    ui.wait_for_page_without_error(p)


@then("{who:Person} receives the link to her conversation, in English")
@then("{who:Person} receives the link to his conversation, in English")
def step_sender_link_english(context, who):
    _assert_english(context, _wait(context, who, "/en/razgovor/", "with a conversation link"))


@then("{who:Person} receives the link to his conversation, in Croatian")
def step_sender_link_croatian(context, who):
    email = _wait(context, who, "/razgovor/", "with a conversation link")
    _assert_croatian(context, email, CROATIAN_SUBJECT["the link to his conversation"])


@then("{who:Person} receives the email about a new message, in Croatian")
def step_new_message_croatian(context, who):
    # By its subject too: the link to the person's own conversation has the same address.
    subject = CROATIAN_SUBJECT["a new message"]
    email = context.mailbox.wait_until(
        person(context, who).email,
        lambda m: "/razgovor/" in m.body and subject in m.subject,
        "about a new message",
        timeout=GROUPED_TIMEOUT,
    )
    context.last_email = email
    _assert_croatian(context, email, CROATIAN_SUBJECT["a new message"])


@then('{who:Person} receives the email about a new message, in English, containing "{text:Q}"')
def step_new_message_english(context, who, text):
    email = _wait(context, who, "/en/razgovor/", f"containing {text!r}", contains=text)
    _assert_english(context, email)


@when("{who:Person} opens the link to her conversation from that email")
@when("{who:Person} opens the link to his conversation from that email")
def step_open_conversation(context, who):
    email = _wait(context, who, "/en/razgovor/", "with a conversation link")
    _open_english(person(context, who).page, email.link_containing("/en/razgovor/"))


@when('{who:Person} replies "{text:Q}" from the link in her email')
def step_reply_from_email(context, who, text):
    someone = person(context, who)
    email = context.mailbox.wait_for(someone.email, subject=CROATIAN_SUBJECT["a new message"])[-1]
    p = someone.page
    p.goto(email.link_containing("/razgovor/"))
    english.fill(p, "body", text)
    english.submit(p, "form.reply-form")
    ui.wait_for_page_without_error(p)
