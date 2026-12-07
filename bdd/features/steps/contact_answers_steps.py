"""Steps that compare what the contact form gives back for different addresses:
the page, the status and the cookie of the browser that sent it."""

from urllib.parse import unquote

from behave import then, when
from support import ui
from support.scenario import person, report

# Django signs a cookie as value:time:signature; the value is what is left
# after the last two parts.
SIGNED_PARTS_AFTER_VALUE = 2

SENT_HEADING = "Provjeri e-mail"
STARTED_COOKIE = "started_conversations"


def _send_with_address(context, who, message, owner):
    """``who``'s own browser, ``owner``'s address. Returns the answer's heading."""
    p = person(context, who).page
    ui.send_contact_form(p, report(context).url, message, email=person(context, owner).email)
    return p.get_by_role("heading", level=1).inner_text()


@when('{who:Person} writes "{message:Q}" to the poster with {owner:Person}\'s address')
def step_write_with_address(context, who, message, owner):
    heading = _send_with_address(context, who, message, owner)
    assert heading == SENT_HEADING, f"{who} was shown {heading!r}"


@when('{who:Person} writes "{message:Q}" to the poster {n:N} times with {owner:Person}\'s address')
def step_write_many_with_address(context, who, message, n, owner):
    for attempt in range(1, n + 1):
        heading = _send_with_address(context, who, f"{message} ({attempt})", owner)
        assert heading == SENT_HEADING, f"Send {attempt} of {n}: {who} was shown {heading!r}"


@when('{who:Person} tries to write "{message:Q}" to the poster with {owner:Person}\'s address')
def step_try_with_address(context, who, message, owner):
    _send_with_address(context, who, message, owner)


def _first_entry(context, who) -> str:
    """The first entry of the browser's "started" cookie (the latest send)."""
    cookies = person(context, who).browser_context.cookies()
    value = next(c["value"] for c in cookies if c["name"] == STARTED_COOKIE)
    # Django quotes the value and escapes the comma; signed as value:time:signature.
    value = value.strip('"').replace("\\054", ",")
    payload = unquote(value).rsplit(":", SIGNED_PARTS_AFTER_VALUE)[0]
    entries = payload.split("|")[-1]
    return entries.split(",")[0]


@then("{one:Person}'s and {other:Person}'s browsers were given different entries")
def step_different_entries(context, one, other):
    first, second = _first_entry(context, one), _first_entry(context, other)
    assert first and second and first != second, (
        f"Both browsers hold the entry {first!r}: the cookie tells that nothing was started"
    )
