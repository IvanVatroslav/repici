"""Steps for who may change a report's status, and when: the owner's
reactivation, a moderator's "Aktivan" and "mark resolved" in the
administration, and the reminder links after a report changed hands."""

from behave import then
from playwright.sync_api import expect
from support.scenario import page, report


@then('{who:Person}\'s edit page of "{label:Q}" shows the microchip number "{number:Q}"')
def step_chip_kept(context, who, label, number):
    p = page(context, who)
    p.goto(report(context, label).manage_url + "uredi/")
    expect(p.get_by_label("Broj čipa")).to_have_value(number)
