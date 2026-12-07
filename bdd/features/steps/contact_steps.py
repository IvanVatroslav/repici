"""Steps for contact through the site: the contact form, conversation pages,
the emails about them, and the privacy of both sides."""

import os
import re
from http import HTTPStatus
from urllib.parse import urljoin

from behave import given, then, when
from playwright.sync_api import expect
from support import photos, ui
from support.mailbox import THREAD_LINK
from support.scenario import page, person, report, visitor

# How much of the page a failed check shows, and how many leaks it lists.
SHOWN_TEXT_CHARS = 500
SHOWN_LEAKS = 5
# Beyond the notification interval, the time the worker needs to send.
NOTIFY_WAIT_MARGIN_S = 30
# "exactly 2 such emails in total"
GROUPED_EMAILS_IN_TOTAL = 2
# A Croatian mobile number's network prefix ("091"), left off when the rest
# is looked for on its own.
NETWORK_PREFIX_DIGITS = 3

SENT_HEADING = "Provjeri e-mail"
PHOTO_LABEL = "Fotografija (nije obavezno)"
BLOCKED_TEXT = "Makni poveznicu ili broj bankovnog računa iz poruke."


def notify_interval() -> int:
    return int(os.environ.get("MESSAGE_NOTIFY_INTERVAL_SECONDS", "600"))


# --- Writing through the report page ----------------------------------------------


def _fill_contact_form(context, who, message, first_name=None, photo=None):
    someone = person(context, who)
    ui.send_contact_form(
        someone.page,
        report(context).url,
        message,
        email=someone.email,
        first_name=someone.first_name if first_name is None else first_name,
        photo=photos.make(photo, context.photo_dir) if photo else None,
    )
    return someone.page


@when('{who:Person} writes "{message:Q}" to the poster')
@when('{who:Person} writes "{message:Q}" to the poster with the photo "{photo:Q}"')
def step_write(context, who, message, photo=None):
    p = _fill_contact_form(context, who, message, photo=photo)
    heading = p.get_by_role("heading", level=1).inner_text()
    # First message: the "check your email" page. From a browser that already
    # holds the conversation: straight to the conversation, with a notice.
    continued = "Razgovor" in heading and "Poruka je poslana." in ui.visible_text(p)
    if heading != SENT_HEADING and not continued:
        raise AssertionError(
            f"{who}'s message should have been sent, but the page says: "
            f"{p.locator('.errors').all_inner_texts() or ui.visible_text(p)[:SHOWN_TEXT_CHARS]}"
        )


@when("{who:Person} sends the contact form without filling it in")
def step_send_empty(context, who):
    p = page(context, who)
    p.goto(report(context).url)
    ui.click_and_wait(p, p.get_by_role("button", name="Pošalji poruku"))


@when('someone else writes "{message:Q}" to the poster with {who:Person}\'s address')
def step_impostor_writes(context, message, who):
    """Another browser, the same address. They are shown what anyone is shown."""
    p = visitor(context).page
    ui.send_contact_form(p, report(context).url, message, email=person(context, who).email)
    expect(p.get_by_role("heading", level=1)).to_have_text(SENT_HEADING)
    assert message not in ui.visible_text(p)


@when('someone else tries to write "{message:Q}" to the poster with {who:Person}\'s address')
def step_impostor_tries(context, message, who):
    """Like the step above, without expecting any outcome; "he" is then the stranger."""
    owner = person(context, who)
    p = person(context, "a stranger").page
    ui.send_contact_form(p, report(context).url, message, email=owner.email)


@when('{who:Person} tries to write "{message:Q}" to the poster')
@when('{who:Person} tries to write "{message:Q}" to the poster under the name "{first_name:Q}"')
@when('{who:Person} tries to write "{message:Q}" to the poster with the photo "{photo:Q}"')
def step_try_write(context, who, message, first_name=None, photo=None):
    _fill_contact_form(context, who, message, first_name=first_name, photo=photo)


@then('his message is refused with "{text:Q}"')
def step_refused(context, text):
    p = page(context, "he")
    expect(p.get_by_role("heading", level=1)).not_to_have_text(SENT_HEADING)
    errors = p.locator(".errors").all_inner_texts()
    assert any(text in e for e in errors), f"Expected the refusal {text!r}, the page shows {errors}"
    context.refusal = " ".join(errors)


@then('the explanation says "{text:Q}"')
def step_explanation(context, text):
    assert text in context.refusal, f"The refusal does not explain {text!r}: {context.refusal}"


# --- Conversation links and pages ---------------------------------------------------


def _latest_thread_email(context, someone, subject=""):
    return context.mailbox.wait_until(
        someone.email,
        lambda m: subject in m.subject and any(THREAD_LINK.search(u) for u in m.links),
        f"with a conversation link{f' and {subject!r}' if subject else ''}",
    )


def _thread_link(email) -> str:
    for link in email.links:
        if THREAD_LINK.search(link):
            return link
    raise AssertionError(f"No conversation link in {email.subject!r}")


@when("{who:Person} opens the conversation link from his email")
@when("{who:Person} opens the conversation link from her email")
def step_open_thread_link(context, who):
    someone = person(context, who)
    link = _thread_link(_latest_thread_email(context, someone))
    context.conversations[someone.name] = THREAD_LINK.search(link).group(1)
    context.thread_links = {**getattr(context, "thread_links", {}), someone.name: link}
    ui.goto_checked(someone.page, link, "Razgovor")


@when('{who:Person} opens the conversation link from the email "{subject:Q}"')
def step_open_thread_link_subject(context, who, subject):
    someone = person(context, who)
    link = _thread_link(_latest_thread_email(context, someone, subject))
    ui.goto_checked(someone.page, link, "Razgovor")


@when("{who:Person} opens the conversation link from that email")
def step_open_thread_from_that(context, who):
    someone = person(context, who)
    ui.goto_checked(someone.page, _thread_link(context.last_email), "Razgovor")


def _open_manage(context, who):
    p = page(context, who)
    p.goto(report(context).url)
    ui.click_and_wait(p, p.get_by_role("link", name="Upravljaj oglasom"))
    return p


@when("{who:Person} opens the conversation from her manage page")
@given("{who:Person} opens the conversation from her manage page")
def step_open_from_manage(context, who):
    p = _open_manage(context, who)
    ui.click_and_wait(p, p.get_by_role("link", name="Otvori razgovor").first)


def _reply(context, who, text, photo=None):
    p = page(context, who)
    expect(p.get_by_role("heading", level=1)).to_contain_text("Razgovor")
    p.get_by_label("Tvoj odgovor").fill(text)
    if photo:
        p.get_by_label(PHOTO_LABEL).set_input_files(str(photos.make(photo, context.photo_dir)))
    ui.click_and_wait(p, p.get_by_role("button", name="Pošalji", exact=True))
    return p


@when('{who:Person} replies "{text:Q}"')
@when('{who:Person} replies "{text:Q}" with the photo "{photo:Q}"')
def step_reply(context, who, text, photo=None):
    p = _reply(context, who, text, photo)
    expect(p.locator(".messages")).to_contain_text("Poruka je poslana.")


@when('{who:Person} tries to reply "{text:Q}"')
@when('{who:Person} tries to reply "{text:Q}" with the photo "{photo:Q}"')
def step_try_reply(context, who, text, photo=None):
    _reply(context, who, text, photo)


@then('her reply is refused with "{text:Q}"')
def step_reply_refused(context, text):
    p = page(context, "she")
    expect(p.locator(".reply-form .errors")).to_contain_text(text)


def _message(p, text, author):
    return (
        p.locator("article.msg")
        .filter(has=p.locator(".msg-body", has_text=text))
        .filter(has=p.locator(".msg-meta strong", has_text=re.compile(rf"^{re.escape(author)}$")))
    )


@then('{who:Person} sees the message "{text:Q}" from "{author:Q}"')
def step_sees_message(context, who, text, author):
    p = page(context, who)
    p.reload()
    messages = _message(p, text, author)
    if messages.count() == 0:
        shown = p.locator("article.msg").all_inner_texts()
        raise AssertionError(
            f"{who} should see the message {text!r} from {author!r}; the conversation shows {shown}"
        )
    context.last_message = messages.first


@then('that message is labelled "{label:Q}"')
def step_message_labelled(context, label):
    expect(context.last_message.locator(".msg-meta .badge")).to_have_text(label)


@then('{who:Person} sees a {colour:w} photo with the message "{text:Q}"')
def step_sees_message_photo(context, who, colour, text):
    p = page(context, who)
    p.reload()
    with_text = p.locator("article.msg").filter(has=p.locator(".msg-body", has_text=text))
    image = with_text.locator(".msg-photo img")
    expect(image).to_have_count(1)
    # Asked for with this browser's own cookies, as the page's <img> is.
    response = p.request.get(urljoin(p.url, image.get_attribute("src")))
    assert response.status == HTTPStatus.OK, f"{who}'s photo answered {response.status}"
    data = response.body()
    info = photos.describe(data)
    assert info["format"] == "JPEG", f"The message photo is {info['format']}, not a JPEG"
    average = photos.average_colour(data)
    assert photos.close_to(average, photos.COLOURS[colour]), (
        f"The photo with {text!r} should look {colour}; its average colour is {average}"
    )


@then("no email carries an attachment or a link to a message's photo")
def step_no_photo_in_email(context):
    emails = context.mailbox.all()
    assert emails, "No email was sent in this scenario"
    for message in emails:
        kind = message.headers.get("content-type", "")
        assert kind.startswith("text/plain"), (
            f"The email {message.subject!r} is {kind!r}, not plain text only"
        )
        assert "/slika/" not in message.body, (
            f"The email {message.subject!r} links to a message's photo"
        )


@then('{who:Person} sees the warning "{title:Q}" with "{text:Q}"')
def step_sees_warning(context, who, title, text):
    warning = page(context, who).locator(".msg-risk")
    expect(warning).to_contain_text(title)
    expect(warning).to_contain_text(text)


@then("{who:Person} is offered no way to reply")
def step_no_reply(context, who):
    p = page(context, who)
    expect(p.get_by_label("Tvoj odgovor")).to_have_count(0)
    expect(p.get_by_role("button", name="Pošalji", exact=True)).to_have_count(0)


@then('Marko\'s conversation does not show "{text:Q}"')
def step_marko_not_shown(context, text):
    marko = person(context, "Marko")
    link = _thread_link(_latest_thread_email(context, marko))
    marko.page.goto(link)
    assert text not in ui.visible_text(marko.page), f"Marko's conversation shows {text!r}"


@when('{who:Person} reports the conversation because "{reason:Q}"')
def step_flag(context, who, reason):
    p = page(context, who)
    p.get_by_text("Prijavi ovaj razgovor").click()
    p.get_by_label("Što nije u redu?").fill(reason)
    ui.click_and_wait(p, p.get_by_role("button", name="Prijavi moderatoru"))


# --- The poster's side ------------------------------------------------------------


@given("Ana has confirmed her email address")
@given("Ivo has confirmed his email address")
@given("Marko has confirmed his email address")
def step_ana_confirmed(context):
    # The poster of the latest report, in the browser that posted it.
    poster = person(context, report(context).poster)
    fragment = f"/oglas/{report(context).public_id}/vlasnik/"
    email = context.mailbox.wait_until(
        poster.email, lambda m: fragment in m.body, f"with a private link to {fragment}"
    )
    ui.goto_checked(poster.page, email.link_containing(fragment), "Upravljanje oglasom")


@given('Ana\'s phone number is "{phone:Q}"')
def step_ana_phone(context, phone):
    person(context, "Ana").phone = phone


@then('Ana\'s manage page lists a conversation with "{text:Q}"')
def step_manage_lists(context, text):
    p = _open_manage(context, "Ana")
    expect(p.locator("ul.conversations")).to_contain_text(text)


@then("Ana's manage page lists {n:N} conversation")
@then("Ana's manage page lists {n:N} conversations")
def step_manage_count(context, n):
    p = _open_manage(context, "Ana")
    expect(p.locator("ul.conversations > li")).to_have_count(n)


@then("Ana's manage page lists no conversations")
def step_manage_none(context):
    p = _open_manage(context, "Ana")
    expect(p.locator("ul.conversations > li")).to_have_count(0)
    expect(p.locator("#messages")).to_contain_text("Još nema poruka.")


@then("Ana's manage page asks her to confirm her email address")
def step_manage_confirm(context):
    p = _open_manage(context, "Ana")
    expect(p.locator(".email-step")).to_contain_text("Potvrdi svoju e-mail adresu")


@then('Ana\'s manage page marks the conversation "{badge:Q}"')
def step_manage_badge(context, badge):
    p = _open_manage(context, "Ana")
    badges = p.locator("ul.conversations > li").first.locator(".badge")
    expect(badges.filter(has_text=badge)).to_have_count(1)


@then('Ana\'s manage page does not mark the conversation "{badge:Q}"')
def step_manage_no_badge(context, badge):
    p = _open_manage(context, "Ana")
    card = p.locator("ul.conversations > li").first
    expect(card).to_be_visible()
    expect(card.locator(".badge").filter(has_text=badge)).to_have_count(0)


@then("the page offers Ana no contact form")
def step_ana_no_form(context):
    p = page(context, "Ana")
    expect(p.get_by_role("button", name="Pošalji poruku")).to_have_count(0)


# --- Emails ---------------------------------------------------------------------------


@then("that email is the link to his conversation")
def step_that_is_link(context):
    marko_mail = context.mailbox.to(person(context, "he").email)[-1]
    assert marko_mail.subject.startswith("Otvori da dobiješ odgovor o oglasu"), marko_mail.subject
    _thread_link(marko_mail)


@then('that email does not contain "{text:Q}"')
def step_email_not_contains(context, text):
    assert text not in context.last_email.text, (
        f"The email {context.last_email.subject!r} should not contain {text!r}"
    )


@then("that email names neither {who:Person} nor his address")
@then("that email names neither {who:Person} nor her address")
def step_email_names_nobody(context, who):
    someone = person(context, who)
    text = context.last_email.text
    for private in (someone.email, someone.email.split("@")[0], someone.first_name):
        assert private not in text, (
            f"The email {context.last_email.subject!r} should not contain {private!r}"
        )


@then('{who:Person} then receives one email "{subject:Q}" with both "{one:Q}" and "{two:Q}"')
def step_grouped_email(context, who, subject, one, two):
    someone = person(context, who)
    email = context.mailbox.wait_until(
        someone.email,
        lambda m: subject in m.subject and one in m.body and two in m.body,
        f"{subject!r} containing both {one!r} and {two!r}",
        timeout=notify_interval() + NOTIFY_WAIT_MARGIN_S,
    )
    matching = [m for m in context.mailbox.to(someone.email) if subject in m.subject]
    assert len(matching) == GROUPED_EMAILS_IN_TOTAL, (
        f"Expected exactly 2 such emails in total, got {len(matching)}"
    )
    context.first_notification, context.last_email = matching[0], email


@given("the mail server keeps the next email to {who:Person} waiting")
def step_hold_next(context, who):
    context.mailbox.hold_next(person(context, who).email)


@when("the email to {who:Person} is waiting at the mail server")
def step_email_waiting(context, who):
    context.mailbox.wait_until_held(person(context, who).email)


@when("the mail server lets the email to {who:Person} through")
def step_release(context, who):
    context.mailbox.release(person(context, who).email)


@then("it arrived no sooner than the notification interval after the first one")
def step_interval(context):
    gap = context.last_email.received_at - context.first_notification.received_at
    assert gap >= notify_interval() - 1, (
        f"The grouped email came {gap:.1f} s after the first; the interval is {notify_interval()} s"
    )


# --- Access ---------------------------------------------------------------------------


def _conversation_id(context, name):
    if name not in context.conversations:
        someone = person(context, name)
        link = _thread_link(_latest_thread_email(context, someone))
        context.conversations[name] = THREAD_LINK.search(link).group(1)
    return context.conversations[name]


@then("a stranger who opens Marko's first conversation link is told it no longer works")
def step_stale_link(context):
    p = visitor(context).page
    p.goto(context.thread_links["Marko"])
    expect(p.get_by_role("heading", level=1)).to_have_text("Ne možemo otvoriti ovaj razgovor")
    expect(p.locator("main")).to_contain_text("Ova poveznica više ne vrijedi")
    assert "Vidio sam mačku kod tržnice." not in ui.visible_text(p)
    # The page offers the one way back: the form that sends fresh links.
    main = p.locator("main")
    ui.click_and_wait(p, main.get_by_role("link", name="Pošalji mi moje poveznice"))
    expect(p.get_by_role("heading", level=1)).to_have_text("Pošalji mi moje poveznice")


@then("Marko cannot open Ivo's conversation in his browser")
def step_marko_cannot_open_ivo(context):
    ivo_id = _conversation_id(context, "Ivo")
    p = person(context, "Marko").page
    p.goto(f"{context.base_url}/razgovor/{ivo_id}/")
    expect(p.get_by_role("heading", level=1)).to_have_text("Ne možemo otvoriti ovaj razgovor")
    assert "Ja sam Ivo" not in ui.visible_text(p)


@then("Marko's private link does not open Ivo's conversation in any browser")
def step_marko_link_ivo(context):
    ivo_id = _conversation_id(context, "Ivo")
    marko_link = context.thread_links["Marko"]
    _conversation, token = THREAD_LINK.search(marko_link).groups()
    p = visitor(context).page
    p.goto(f"{context.base_url}/razgovor/{ivo_id}/{token}/")
    expect(p.get_by_role("heading", level=1)).to_have_text("Ne možemo otvoriti ovaj razgovor")
    assert "Ja sam Ivo" not in ui.visible_text(p)


@when("{who:Person} opens Marko's conversation without a link")
def step_stranger_thread(context, who):
    conversation_id = _conversation_id(context, "Marko")
    page(context, who).goto(f"{context.base_url}/razgovor/{conversation_id}/")


# --- Nothing leaks between the two sides ----------------------------------------------


def _everything_seen(context, someone, extra_urls) -> list[tuple[str, str]]:
    p = someone.page
    for url in extra_urls:
        p.goto(url)
        someone.seen.append((p.url, p.content()))
    shown = list(someone.seen)
    shown += [(f"email {m.subject!r}", m.text) for m in context.mailbox.to(someone.email)]
    return shown


def _check_nothing_contains(context, viewer_name, values, what):
    viewer = person(context, viewer_name)
    extra = [report(context).url]
    if viewer_name == "Ana":
        extra.append(report(context).manage_url)
    conversation_id = _conversation_id(context, "Marko")
    extra.append(f"{context.base_url}/razgovor/{conversation_id}/")
    places = _everything_seen(context, viewer, extra)
    assert len(places) > len(extra), "Nothing was recorded as seen"
    leaks = [(where, value) for where, text in places for value in values if value in text]
    assert not leaks, f"{viewer_name} was shown {what}: {leaks[:SHOWN_LEAKS]}"


@then("nothing Ana was shown or emailed contains Marko's email address")
def step_ana_never_sees_marko(context):
    email = person(context, "Marko").email
    _check_nothing_contains(context, "Ana", [email, email.split("@")[0]], "Marko's address")


@then("nothing Marko was shown or emailed contains Ana's email address")
def step_marko_never_sees_ana_email(context):
    email = person(context, "Ana").email
    _check_nothing_contains(context, "Marko", [email, email.split("@")[0]], "Ana's address")


@then("nothing Marko was shown or emailed contains Ana's phone number")
def step_marko_never_sees_phone(context):
    phone = person(context, "Ana").phone
    assert phone, "Ana has no phone number in this scenario"
    digits = "".join(c for c in phone if c.isdigit())
    _check_nothing_contains(
        context, "Marko", [phone, digits, digits[NETWORK_PREFIX_DIGITS:]], "Ana's phone number"
    )


@then('nothing Marko was shown or emailed contains the secret mark "{mark:Q}"')
def step_marko_never_sees_mark(context, mark):
    _check_nothing_contains(context, "Marko", [mark], "the secret mark")


@then('the newest message "{text:Q}" is on the first screen')
def step_newest_on_screen(context, text):
    p = page(context, "she")
    newest = p.locator("section.thread article.msg").last
    expect(newest).to_contain_text(text)
    top = newest.evaluate("el => el.getBoundingClientRect().top")
    # The browser rounds the scroll position, so "at the top" may be a fraction of a pixel above.
    assert -1 < top < p.viewport_size["height"], f"The newest message starts at {top} px"


@then("the safety advice under the messages is {state}")
def step_safety_under(context, state):
    p = page(context, "she")
    advice = p.locator("details.safety-fold")
    expect(advice).to_have_count(1)
    below = p.evaluate(
        "() => !!(document.querySelector('section.thread').compareDocumentPosition("
        "document.querySelector('details.safety-fold')) & Node.DOCUMENT_POSITION_FOLLOWING)"
    )
    assert below, "The safety advice is not under the messages"
    assert advice.evaluate("d => d.open") == (state == "open"), f"The advice is not {state}"
