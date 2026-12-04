"""Steps for confirming an email address: emailed links opened by a link
scanner (no cookies, GET only), by the browser that posted or wrote first,
and the confirmation buttons."""

import html
import re

from behave import then, when
from playwright.sync_api import expect
from support import web
from support.scenario import page, person, report

THREAD_LINK = re.compile(r"/razgovor/[A-Za-z0-9]+/[\w-]+/$")


def _scan(context, link: str) -> None:
    """Open a link the way a mail gateway does: a plain GET, no cookies."""
    response = web.get(link)
    assert response.status == 200, f"The link {link} answered {response.status}"
    context.scanned_page = response


@when('a link scanner opens the private link from the email "{subject:Q}" to {who:Person}')
def step_scan_private_link(context, subject, who):
    fragment = f"/oglas/{report(context).public_id}/vlasnik/"
    email = context.mailbox.wait_until(
        person(context, who).email,
        lambda m: subject in m.subject and fragment in m.body,
        f"{subject!r} with a link to {fragment}",
    )
    _scan(context, email.link_containing(fragment))


@when('a link scanner opens the conversation link from the email "{subject:Q}" to {who:Person}')
def step_scan_thread_link(context, subject, who):
    email = context.mailbox.wait_until(
        person(context, who).email,
        lambda m: subject in m.subject and any(THREAD_LINK.search(u) for u in m.links),
        f"{subject!r} with a conversation link",
    )
    _scan(context, next(u for u in email.links if THREAD_LINK.search(u)))


@then('the page it got asks "{question:Q}"')
def step_scanned_page_asks(context, question):
    text = html.unescape(context.scanned_page.text)
    assert question in text, f"The page does not ask {question!r}"


@when("{who:Person} sends the confirmation form of her report without the link")
def step_confirm_without_link(context, who):
    """The posting browser holds the ownership cookie, not the emailed link."""
    p = page(context, who)
    p.goto(report(context).manage_url)
    token = p.locator('input[name="csrfmiddlewaretoken"]').first.input_value()
    response = p.request.post(
        report(context).manage_url + "potvrdi/",
        form={"csrfmiddlewaretoken": token},
        headers={"Referer": report(context).manage_url},
        max_redirects=0,
    )
    assert response.status == 302, f"The form answered {response.status}"


@then("that message is not labelled")
def step_message_not_labelled(context):
    expect(context.last_message.locator(".msg-meta .badge")).to_have_count(0)


TINT = "rgb(243, 238, 251)"


@then('{who:Person}\'s page has one lavender tile, and it asks "{question:Q}"')
def step_one_tile_asks(context, who, question):
    tiles = (
        page(context, who)
        .locator("main")
        .evaluate(
            """(main, tint) => [...main.querySelectorAll('*')]
            .filter(el => getComputedStyle(el).backgroundColor === tint
                && parseFloat(getComputedStyle(el).borderTopLeftRadius) < 100)
            .map(el => el.innerText)""",
            TINT,
        )
    )
    assert len(tiles) == 1 and question in tiles[0], f"Expected one tile {question!r}: {tiles}"
    text = page(context, who).locator("main").inner_text()
    assert "Otvori poveznicu iz e-maila" not in text, "The page also asks her to open the link"
