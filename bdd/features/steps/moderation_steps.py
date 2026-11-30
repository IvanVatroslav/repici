"""Steps for the moderators' administration (Django admin, at desktop size)."""

from behave import given, then, when
from playwright.sync_api import expect
from support import ui, web
from support.scenario import page, person, report, visitor


@when("the moderator signs in to the administration")
def step_admin_login(context):
    p = page(context, "the moderator")
    p.goto(context.base_url + "/admin/")
    p.get_by_label("Korisničko ime").fill(context.cfg.admin_user)
    p.get_by_label("Lozinka").fill(context.cfg.admin_password)
    ui.click_and_wait(p, p.get_by_role("button", name="Prijavi se"))
    expect(p.locator("#user-tools")).to_contain_text(context.cfg.admin_user)


def _run_action(p, row_text: str, action: str) -> None:
    row = p.locator("#result_list tbody tr").filter(has_text=row_text)
    expect(row).to_have_count(1)
    row.get_by_role("checkbox").check()
    p.get_by_label("Akcija").select_option(label=action)
    ui.click_and_wait(p, p.get_by_role("button", name="Idi"))


@when('{who:Person} hides the report "{label:Q}"')
def step_hide(context, who, label):
    p = page(context, who)
    p.goto(context.base_url + "/admin/reports/report/")
    _run_action(p, report(context, label).public_id, "Sakrij odabrane oglase (moderacija)")


@then("the report is in no list, not even the one with resolved and expired reports")
def step_in_no_list(context):
    p = visitor(context).page
    for url in ("/oglasi/", "/oglasi/?scope=all", "/"):
        p.goto(context.base_url + url)
        links = p.locator(f'.card a[href$="/oglas/{report(context).public_id}/"]')
        assert links.count() == 0, f"The hidden report is still listed on {url}"


@then("the report is not in the map data")
def step_not_in_map(context):
    data = web.get(context.base_url + "/oglasi/karta.geojson?scope=all").json()
    ids = [f["properties"]["id"] for f in data["features"]]
    assert report(context).public_id not in ids, "The hidden report is still in the map data"


@then('Ana\'s manage page says "{text:Q}"')
def step_ana_manage_says(context, text):
    p = page(context, "Ana")
    p.goto(report(context).manage_url)
    expect(p.locator("main")).to_contain_text(text)


def _write(context, who, message, label=None):
    someone = person(context, who)
    p = someone.page
    p.goto(report(context, label).url)
    p.get_by_label("Tvoja poruka").fill(message)
    p.get_by_label("Tvoja e-mail adresa").fill(someone.email)
    p.get_by_label("Tvoje ime").fill(someone.first_name)
    p.get_by_label("Slažem se da se moja poruka i adresa e-pošte spremaju").check()
    ui.click_and_wait(p, p.get_by_role("button", name="Pošalji poruku"))
    return p


@given('{who:Person} has written "{message:Q}" to the poster')
@given('{who:Person} has written "{message:Q}" to the poster of "{label:Q}"')
def step_has_written(context, who, message, label=None):
    p = _write(context, who, message, label)
    expect(p.get_by_role("heading", level=1)).to_have_text("Poruka je poslana")
    someone = person(context, who)
    email = context.mailbox.wait_for(someone.email, subject="Tvoj razgovor o oglasu")[-1]
    link = next(u for u in email.links if "/razgovor/" in u)
    context.conversations[someone.name] = link.rstrip("/").split("/")[-2]
    context.thread_links = {**getattr(context, "thread_links", {}), someone.name: link}


@when('{who:Person} writes "{message:Q}" to the poster of "{label:Q}"')
def step_write_to(context, who, message, label):
    p = _write(context, who, message, label)
    expect(p.get_by_role("heading", level=1)).to_have_text("Poruka je poslana")


@given(
    '{who:Person} has written "{message:Q}" to the poster and reported the conversation '
    'because "{reason:Q}"'
)
def step_written_and_flagged(context, who, message, reason):
    step_has_written(context, who, message)
    someone = person(context, who)
    email = context.mailbox.to(someone.email)[-1]
    p = someone.page
    p.goto(next(u for u in email.links if "/razgovor/" in u))
    p.get_by_text("Prijavi ovaj razgovor").click()
    p.get_by_label("Što nije u redu?").fill(reason)
    ui.click_and_wait(p, p.get_by_role("button", name="Prijavi moderatoru"))
    expect(p.locator(".messages")).to_contain_text("Moderator će pregledati")


@when('{who:Person} tries to write "{message:Q}" to the poster of "{label:Q}"')
def step_try_write_to(context, who, message, label):
    _write(context, who, message, label)


@then('{who:Person}\'s manage page of "{label:Q}" lists no conversations')
def step_manage_of_none(context, who, label):
    p = page(context, who)
    p.goto(report(context, label).manage_url)
    expect(p.locator("ul.conversations > li")).to_have_count(0)


@when("{who:Person} opens the conversations that were reported")
def step_open_flagged(context, who):
    p = page(context, who)
    p.goto(context.base_url + "/admin/messaging/conversation/")
    flt = p.locator('#changelist-filter details[data-filter-title="prijavio sudionik"]')
    ui.click_and_wait(p, flt.get_by_role("link", name="Da", exact=True))


@then("{who:Person} sees only Marko's conversation in the list")
def step_only_marko(context, who):
    rows = page(context, who).locator("#result_list tbody tr")
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text(context.conversations["Marko"])


@when("{who:Person} opens Marko's conversation")
def step_open_marko_admin(context, who):
    p = page(context, who)
    ui.click_and_wait(p, p.get_by_role("link", name=context.conversations["Marko"]))


@when("{who:Person} blocks the sender of Marko's conversation")
def step_block(context, who):
    p = page(context, who)
    p.goto(context.base_url + "/admin/messaging/conversation/")
    _run_action(p, context.conversations["Marko"], "Blokiraj pošiljatelja i zatvori razgovor")
