"""The moderators' administration (Django admin), driven through the browser."""

from playwright.sync_api import expect

from . import ui


def sign_in(p, base_url: str, user: str, password: str) -> None:
    p.goto(base_url + "/admin/")
    p.get_by_label("Korisničko ime").fill(user)
    p.get_by_label("Lozinka").fill(password)
    ui.click_and_wait(p, p.get_by_role("button", name="Prijavi se"))
    expect(p.locator("#user-tools")).to_contain_text(user)


def row_of(p, public_id: str):
    """The list row of the object with this public id.

    Matched on the row's own id cell: another report's row may name it too,
    in its "same photo as" column."""
    own_id = p.locator("th, td.field-public_id").filter(has_text=public_id)
    return p.locator("#result_list tbody tr").filter(has=own_id)


def run_action(p, public_id: str, action: str) -> None:
    """Tick the one list row of ``public_id`` and run ``action`` on it."""
    row = row_of(p, public_id)
    expect(row).to_have_count(1)
    row.get_by_role("checkbox").check()
    p.get_by_label("Akcija").select_option(label=action)
    ui.click_and_wait(p, p.get_by_role("button", name="Idi"))


def run_action_on_all(p, action: str) -> None:
    """Tick every row of the list and run ``action`` on them."""
    p.locator("#action-toggle").check()
    p.get_by_label("Akcija").select_option(label=action)
    ui.click_and_wait(p, p.get_by_role("button", name="Idi"))


HIDE_REPORTS = "Sakrij odabrane oglase (moderacija)"
# The same, from the list of flags.
HIDE_FLAGGED_REPORTS = "Sakrij oglase iz odabranih dojava"
CLEAR_LINKS = "Ukloni video, poveznicu na prikupljanje novca i IBAN odabranih oglasa"
HIDE_QUESTION = "Sakriti ove oglase?"
HIDE_YES = "Da, sakrij"


def confirm_hiding(p) -> None:
    """Say yes on the page every hide action asks first."""
    expect(p.locator("#content h1")).to_have_text(HIDE_QUESTION)
    ui.click_and_wait(p, p.get_by_role("button", name=HIDE_YES))


def hide_report(p, base_url: str, public_id: str) -> None:
    p.goto(base_url + "/admin/reports/report/")
    run_action(p, public_id, HIDE_REPORTS)
    confirm_hiding(p)
