"""Steps for "Sumnjiv oglas? Javi nam": flagging a report and what the
moderators do with flags (Django admin, at desktop size)."""

from behave import given, then, when
from playwright.sync_api import expect
from support import admin, connections, ui, web
from support.scenario import page, person, report, split_list

FLAG_LINK = "Sumnjiv oglas? Javi nam"
SEND = "Pošalji moderatorima"
NOTE_LABEL = "Želiš li nešto dodati?"
THANKS = "Hvala što si nam javio/la"
FLAGS_ADMIN = "/admin/flags/reportflag/"
KEEP_REPORTS = "Odbaci dojave i zadrži oglase"
HIDE_REPORTS = "Sakrij oglase iz odabranih dojava"
RESOLVE_BUTTON = "Označi oglas kao riješen"


def _own_connection(context, who) -> None:
    """Put this person behind an address nobody else in the scenario has."""
    connections.move(person(context, who), connections.new_address(context))


@given("{names} are each on a connection of their own")
def step_own_connections(context, names):
    for who in split_list(names):
        _own_connection(context, who)


def _open_flag_form(context, who, label=None):
    p = page(context, who)
    p.goto(report(context, label).url)
    ui.click_and_wait(p, p.get_by_role("link", name=FLAG_LINK))
    expect(p.get_by_role("heading", level=1)).to_have_text(FLAG_LINK)
    return p


def _flag(context, who, reason, note="", label=None) -> None:
    p = _open_flag_form(context, who, label)
    p.get_by_label(reason, exact=True).check()
    if note:
        p.get_by_label(NOTE_LABEL).fill(note)
    ui.click_and_wait(p, p.get_by_role("button", name=SEND))


@given('{who:Person} flags the report as "{reason:Q}"')
@when('{who:Person} flags the report as "{reason:Q}"')
def step_flag(context, who, reason):
    _flag(context, who, reason)


@given('{who:Person} flags the report as "{reason:Q}" and adds "{note:Q}"')
@when('{who:Person} flags the report as "{reason:Q}" and adds "{note:Q}"')
def step_flag_with_note(context, who, reason, note):
    _flag(context, who, reason, note)


@given('{who:Person} flags the report "{label:Q}" as "{reason:Q}"')
@when('{who:Person} flags the report "{label:Q}" as "{reason:Q}"')
def step_flag_named(context, who, label, reason):
    _flag(context, who, reason, label=label)


@given("{names} each flag the report from a connection of their own")
@when("{names} each flag the report from a connection of their own")
@given('{names} each flag the report "{label:Q}" from a connection of their own')
def step_flag_from_own_connections(context, names, label=None):
    for who in split_list(names):
        _own_connection(context, who)
        _flag(context, who, "Prijevara ili traženje novca", label=label)
        expect(page(context, who).get_by_role("heading", level=1)).to_have_text(THANKS)


@when("{names} each flag the report from another /64 of one IPv6 /56")
def step_flag_from_one_slash_56(context, names):
    # 2001:db8:9:100::/56 holds the /64s 2001:db8:9:100:: to 2001:db8:9:1ff::.
    for number, who in enumerate(split_list(names), start=1):
        connections.move(person(context, who), f"2001:db8:9:1{number:02x}::7")
        _flag(context, who, "Prijevara ili traženje novca")
        expect(page(context, who).get_by_role("heading", level=1)).to_have_text(THANKS)


@when("{who:Person} sends the flag form without choosing a reason")
def step_flag_without_reason(context, who):
    p = _open_flag_form(context, who)
    ui.click_and_wait(p, p.get_by_role("button", name=SEND))


@then("{who:Person} is thanked for the flag")
def step_thanked(context, who):
    p = page(context, who)
    expect(p.get_by_role("heading", level=1)).to_have_text(THANKS)
    # The same address whatever was flagged: it names no report.
    assert p.url == context.base_url + "/sumnjiv-oglas/hvala/", p.url


def _gone(context, path: str) -> None:
    url = report(context).url + path
    response = web.get(url)
    assert response.status == 404, f"Expected 404 for {url}, got {response.status}"


@then("the report's poster page no longer exists")
def step_poster_gone(context):
    _gone(context, "plakat/")


@then("the report's contact form no longer exists")
def step_contact_gone(context):
    _gone(context, "kontakt/")


@then("the report's flag form no longer exists")
def step_flag_form_gone(context):
    _gone(context, "sumnjiv/")


@when('{who:Person} marks "{label:Q}" as resolved while it is being checked')
def step_resolve_in_review(context, who, label):
    p = page(context, who)
    p.goto(report(context, label).manage_url)
    ui.click_and_wait(p, p.get_by_role("button", name=RESOLVE_BUTTON))
    ui.click_and_wait(p, p.get_by_role("button", name="Kod kuće je"))


@when('{who:Person} closes "{label:Q}" without saying it is home while it is being checked')
def step_close_in_review(context, who, label):
    p = page(context, who)
    p.goto(report(context, label).manage_url)
    ui.click_and_wait(p, p.get_by_role("button", name=RESOLVE_BUTTON))
    ui.click_and_wait(p, p.get_by_role("button", name="Zatvori oglas"))


@then("{who:Person}'s manage page offers no way to mark the report resolved")
def step_no_resolve(context, who):
    p = page(context, who)
    p.goto(report(context).manage_url)
    expect(p.get_by_role("heading", level=1)).to_have_text("Upravljanje oglasom")
    expect(p.get_by_role("button", name=RESOLVE_BUTTON)).to_have_count(0)


# --- The moderators' list ----------------------------------------------------------------


def _rows(context, who):
    return page(context, who).locator("#result_list tbody tr")


@when("{who:Person} opens the flags waiting for a decision")
def step_open_flags(context, who):
    page(context, who).goto(context.base_url + FLAGS_ADMIN)


@when("{who:Person} opens the flags in every state")
def step_open_all_flags(context, who):
    p = page(context, who)
    p.goto(context.base_url + FLAGS_ADMIN)
    state = p.locator('#changelist-filter details[data-filter-title="stanje"]')
    ui.click_and_wait(p, state.get_by_role("link", name="Sve", exact=True))


@then("{who:Person} sees {n:N} flag in the list")
@then("{who:Person} sees {n:N} flags in the list")
def step_flag_count(context, who, n):
    expect(page(context, who).locator("#content h1")).to_have_count(1)
    expect(_rows(context, who)).to_have_count(n)


@then('the flag gives the reason "{reason:Q}" and the text "{note:Q}"')
def step_flag_row(context, reason, note):
    row = _rows(context, "the moderator").first
    expect(row.locator(".field-reason")).to_have_text(reason)
    expect(row.locator(".field-note")).to_have_text(note or "-")


@then('the flag is about the report "{label:Q}"')
def step_flag_report(context, label):
    row = _rows(context, "the moderator").first
    expect(row.locator(".field-report_link")).to_contain_text(report(context, label).public_id)


def _run_on_all(context, who, action: str) -> None:
    p = page(context, who)
    p.locator("#action-toggle").check()
    p.get_by_label("Akcija").select_option(label=action)
    ui.click_and_wait(p, p.get_by_role("button", name="Idi"))


@when("{who:Person} keeps the reports of all the listed flags")
def step_keep(context, who):
    _run_on_all(context, who, KEEP_REPORTS)


@when("{who:Person} hides the reports of all the listed flags")
def step_hide(context, who):
    _run_on_all(context, who, HIDE_REPORTS)
    admin.confirm_hiding(page(context, who))


@when("{who:Person} runs the hide action on all the listed flags")
def step_hide_unconfirmed(context, who):
    _run_on_all(context, who, HIDE_REPORTS)


@when('{who:Person} runs the hide action on the report "{label:Q}"')
def step_hide_report_unconfirmed(context, who, label):
    p = page(context, who)
    p.goto(context.base_url + "/admin/reports/report/")
    admin.run_action(p, report(context, label).public_id, admin.HIDE_REPORTS)


@then('{who:Person} is asked "{question:Q}" about the report "{label:Q}"')
def step_asked_about(context, who, question, label):
    p = page(context, who)
    expect(p.locator("#content h1")).to_have_text(question)
    listed = p.locator("#reports-to-hide li")
    expect(listed).to_have_count(1)
    expect(listed).to_contain_text(report(context, label).public_id)


@when('{who:Person} answers "{answer:Q}"')
def step_answer(context, who, answer):
    p = page(context, who)
    ui.click_and_wait(p, p.get_by_role("link", name=answer))


# --- The short address of a report being checked ---------------------------------

SHORT_ANSWERS = {
    "being checked": "Ovaj oglas privremeno provjeravamo. Pokušaj ponovno kasnije.",
    "not found": "Stranica nije pronađena",
}


@then("the start of the report's id typed as a short address answers:")
def step_short_answers(context):
    public_id = report(context).public_id
    for row in context.table:
        typed = public_id[: int(row["letters"])]
        typed = typed.upper() if row["case"] == "capital" else typed
        response = web.get(f"{context.base_url}/{typed}")
        assert response.status == 404, f"/{typed} answered {response.status}, not 404"
        for answer, text in SHORT_ANSWERS.items():
            assert (text in response.text) == (answer == row["answer"]), (
                f"/{typed} should answer {row['answer']!r}: {response.text[:1500]}"
            )
