"""Steps for who may change a report's status, and when: the owner's
reactivation, a moderator's "Aktivan" and "mark resolved" in the
administration, and the reminder links after a report changed hands."""

import re
from http import HTTPStatus

from behave import then, when
from playwright.sync_api import expect
from support import admin, reminders
from support.scenario import page, person, report

MANAGE_TITLE = "Upravljanje oglasom"
# "Ponovno aktiviraj oglas", after any ending ("Ako ipak nije kod kuće." under it after "home").
REACTIVATE = re.compile("ponovno aktiviraj oglas", re.IGNORECASE)


@then('{who:Person}\'s edit page of "{label:Q}" shows the microchip number "{number:Q}"')
def step_chip_kept(context, who, label, number):
    p = page(context, who)
    p.goto(report(context, label).manage_url + "uredi/")
    expect(p.get_by_label("Broj čipa")).to_have_value(number)


@when('{who:Person} runs "{action:Q}" on the report "{label:Q}" in the list of reports')
def step_run_action(context, who, action, label):
    p = page(context, who)
    p.goto(context.base_url + "/admin/reports/report/")
    admin.run_action(p, report(context, label).public_id, action)


@then("{who:Person}'s manage page offers no way to make the report active again")
def step_no_reactivation(context, who):
    p = page(context, who)
    p.goto(report(context).manage_url)
    expect(p.get_by_role("heading", level=1)).to_have_text(MANAGE_TITLE)
    expect(p.get_by_role("button", name=REACTIVATE)).to_have_count(0)


@when("{who:Person} sends the reactivation form of her report directly")
def step_send_reactivation(context, who):
    """As a browser that kept an old manage page open would: the owner's own
    cookie and a valid token, so only the rule on the report can refuse it."""
    p = page(context, who)
    # Any page with a form gives the browser a token; the manage page may have none.
    p.goto(context.base_url + "/izgubljena-poveznica/")
    token = p.locator('input[name="csrfmiddlewaretoken"]').first.input_value()
    response = p.request.post(
        report(context).manage_url + "ponovno-aktiviraj/",
        form={"csrfmiddlewaretoken": token},
        headers={"Referer": report(context).manage_url},
        max_redirects=0,
    )
    assert response.status == HTTPStatus.FOUND, (
        f"The owner's reactivation answered {response.status}"
    )


@then('the flag gives the reason "{reason:Q}"')
def step_flag_reason(context, reason):
    row = page(context, "the moderator").locator("#result_list tbody tr").first
    expect(row.locator(".field-reason")).to_have_text(reason)


@when('{who:Person} opens the "{which:Q}" link from the first reminder again')
def step_open_old_reminder_link(context, who, which):
    """The first reminder's link, whatever later reminders were sent since."""
    someone = person(context, who)
    email = reminders.wait(context.mailbox, someone.email)[0]
    url = reminders.link(email, which, report(context).public_id)
    response = someone.page.goto(url)
    assert response is not None and response.status == HTTPStatus.GONE, (
        f"The old reminder link answered {response and response.status}, not 410"
    )
