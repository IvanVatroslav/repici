"""Steps for what hiding a report, or checking it after flags, does to its
conversations."""

from behave import when
from support import admin, ui
from support.scenario import page, report


@when("{who:Person} hides the report from the list of flags")
def step_hide_from_flags(context, who):
    p = page(context, who)
    p.goto(context.base_url + "/admin/flags/reportflag/")
    p.locator("#action-toggle").check()
    p.get_by_label("Akcija").select_option(label="Sakrij oglase iz odabranih dojava")
    ui.click_and_wait(p, p.get_by_role("button", name="Idi"))
    admin.confirm_hiding(p)


@when('{who:Person} sets the status of the report to "{status:Q}" on the report\'s own page')
def step_set_status_on_change_page(context, who, status):
    p = page(context, who)
    public_id = report(context).public_id
    p.goto(f"{context.base_url}/admin/reports/report/?q={public_id}")
    ui.click_and_wait(p, p.locator("#result_list tbody tr").get_by_role("link").first)
    p.locator("#id_status").select_option(label=status)
    ui.click_and_wait(p, p.locator('input[name="_save"]'))


@when("{who:Person} opens the conversation from the manage page of her report")
def step_open_from_manage_direct(context, who):
    """Through the manage page's own address: the report's public page may be gone."""
    p = page(context, who)
    p.goto(report(context).manage_url)
    ui.click_and_wait(p, p.get_by_role("link", name="Otvori razgovor").first)
