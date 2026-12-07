"""Steps for the spam limits, report expiry and the retention clean-up."""

import os
import re
import time
from http import HTTPStatus
from urllib.parse import urljoin

from behave import then, when
from playwright.sync_api import expect
from support import manage, photos, ui, web
from support.scenario import page, person, report, visitor

# The replies before these were message 1.
NEXT_MESSAGE_NUMBER = 2
# How long a step waits for a report's short active period to pass.
EXPIRY_WAIT_S = 120

RETENTION_SETTINGS = {
    "conversations": "MESSAGE_RETENTION_DAYS",
    "contact details": "CONTACT_RETENTION_DAYS",
    "flags": "FLAG_RETENTION_DAYS",
}


@when("{who:Person} tries to post another report")
def step_try_post(context, who):
    someone = person(context, who)
    ui.open_form(someone.page, context.base_url, "lost")
    ui.fill_complete_form(
        someone.page,
        context.photo_dir,
        kind="lost",
        name="Još jedna",
        description="Još jedan oglas.",
        email=someone.email,
    )
    ui.publish(someone.page)


@when("more time passes than the cache keeps an entry by default")
def step_cache_default_passes(context):
    # Waiting is the point here: the test instance's cache drops an entry
    # this many seconds after it was written unless given its own lifetime
    # (CACHE_DEFAULT_TIMEOUT in bdd/run.py). There is no condition to poll.
    time.sleep(int(os.environ.get("CACHE_DEFAULT_TIMEOUT", "300")) + 1)


@when("{who:Person} sends {n:N} posting forms with a photo that are refused")
def step_refused_photo_forms(context, who, n):
    # Straight from the person's browser (its cookies and connection): a
    # form with a valid photo and nothing else, which the site decodes and
    # then refuses. Typing each one in would only make the scenario slow.
    p = page(context, who)
    url = context.base_url + "/prijava/nestao/"
    p.goto(url)
    token = p.locator("input[name=csrfmiddlewaretoken]").first.input_value()
    photo = photos.make("red-1.jpg", context.photo_dir).read_bytes()
    for i in range(n):
        response = p.request.post(
            url,
            multipart={
                "csrfmiddlewaretoken": token,
                "photos": {"name": "red-1.jpg", "mimeType": "image/jpeg", "buffer": photo},
            },
        )
        assert response.status == HTTPStatus.BAD_REQUEST, (
            f"Form {i + 1} with a photo answered {response.status}"
        )


def _send_photo_forms(context, who, path: str, n: int, *, with_token: bool, expected: int):
    p = page(context, who)
    p.goto(context.base_url + "/prijava/nestao/")
    token = p.locator("input[name=csrfmiddlewaretoken]").first.input_value()
    photo = photos.make("red-1.jpg", context.photo_dir).read_bytes()
    fields = {"photos": {"name": "red-1.jpg", "mimeType": "image/jpeg", "buffer": photo}}
    if with_token:
        fields["csrfmiddlewaretoken"] = token
    for i in range(n):
        response = p.request.post(context.base_url + path, multipart=fields, max_redirects=0)
        assert response.status == expected, (
            f"Form {i + 1} with a photo to {path} answered {response.status}, not {expected}"
        )


@when("{who:Person} sends {n:N} posting forms with a photo but without the security token")
def step_photo_forms_no_token(context, who, n):
    _send_photo_forms(
        context, who, "/prijava/nestao/", n, with_token=False, expected=HTTPStatus.FORBIDDEN
    )


@when("{who:Person} sends {n:N} forms with a photo to an address that does not exist")
def step_photo_forms_nowhere(context, who, n):
    _send_photo_forms(
        context, who, "/nema-ove-stranice/", n, with_token=True, expected=HTTPStatus.NOT_FOUND
    )


@when('{who:Person} sends {n:N} forms with a photo to "Pošalji mi moje poveznice"')
def step_photo_forms_link_request(context, who, n):
    # No address in the form: the page shows the form again with its error.
    _send_photo_forms(
        context, who, "/izgubljena-poveznica/", n, with_token=True, expected=HTTPStatus.OK
    )


@then("the list shows {n:N} report")
@then("the list shows {n:N} reports")
def step_list_count(context, n):
    p = visitor(context).page
    p.goto(context.base_url + "/oglasi/")
    expect(p.locator(".card")).to_have_count(n)


@when("{who:Person} replies {n:N} more times")
def step_reply_n(context, who, n):
    p = page(context, who)
    for i in range(NEXT_MESSAGE_NUMBER, n + NEXT_MESSAGE_NUMBER):
        p.get_by_label("Tvoj odgovor").fill(f"Poruka {i}")
        ui.click_and_wait(p, p.get_by_role("button", name="Pošalji", exact=True))
        expect(p.locator(".messages")).to_contain_text("Poruka je poslana.")


# --- Expiry -----------------------------------------------------------------------------


@when("the report's active period has passed")
def step_wait_expired(context):
    p = visitor(context).page
    deadline = time.monotonic() + EXPIRY_WAIT_S
    badges = p.locator(".report-detail .badges")
    while True:
        p.goto(report(context).url)
        if "Istekao" in badges.inner_text():
            return
        if time.monotonic() > deadline:
            raise AssertionError("The report did not expire within 120 s on the short-expiry site")
        time.sleep(1)


@then("a visitor sees the report has expired")
def step_expired(context):
    p = visitor(context).page
    p.goto(report(context).url)
    expect(p.locator(".report-detail .badges")).to_contain_text("Istekao")
    expect(p.locator("main")).to_contain_text("Ovaj oglas je istekao.")


@when("{who:Person} extends the report")
def step_extend(context, who):
    p = page(context, who)
    ui.click_and_wait(p, p.get_by_role("button", name="Produlji za još"))
    expect(p.locator(".messages")).to_contain_text("Oglas je aktivan još")


# --- Retention ---------------------------------------------------------------------------


@when('{who:Person} marks "{label:Q}" as resolved')
def step_mark_resolved(context, who, label):
    p = page(context, who)
    p.goto(report(context, label).manage_url)
    ui.click_and_wait(p, p.get_by_role("button", name="Označi oglas kao riješen"))
    ui.click_and_wait(p, p.get_by_role("button", name="Kod kuće je"))
    expect(p.locator(".messages")).to_contain_text("Drago nam je da je kod kuće!")


@when("the daily clean-up runs with {what} kept for {days:N} days after a report ends")
def step_cleanup(context, what, days):
    # run_worker --once runs every periodic job (expiry and both retention
    # clean-ups) once, then drains the queue. The retention period is given
    # to this one run through the app's own setting.
    manage.run(
        context.cfg.manage, "run_worker", "--once", env={RETENTION_SETTINGS[what]: str(days)}
    )


@when("the hourly clean-up runs with sign-in attempts kept for {days:N} days")
def step_cleanup_sign_ins(context, days):
    manage.run(
        context.cfg.manage,
        "run_worker",
        "--once",
        env={"AXES_LOG_RETENTION_DAYS": str(days)},
    )


@when("the worker's periodic clean-ups run")
def step_periodic_cleanups(context):
    # Among them the hourly removal of expired rate-limit counters.
    manage.run(context.cfg.manage, "run_worker", "--once")


def _thread_link(context, name):
    return context.thread_links[name]


@then("Marko's conversation link no longer opens the conversation")
def step_marko_link_dead(context):
    p = person(context, "Marko").page
    p.goto(_thread_link(context, "Marko"))
    expect(p.get_by_role("heading", level=1)).to_have_text("Ne možemo otvoriti ovaj razgovor")
    assert "Vidio sam Mrkvu." not in ui.visible_text(p)


@then('Ivo\'s conversation about the active report "{label:Q}" still opens')
def step_ivo_link_ok(context, label):
    p = person(context, "Ivo").page
    p.goto(_thread_link(context, "Ivo"))
    expect(p.get_by_role("heading", level=1)).to_contain_text("Razgovor")
    expect(p.locator(".thread")).to_contain_text("Vidio sam Crnku.")


@then('a visitor sees that "{label:Q}" is resolved')
def step_visitor_resolved(context, label):
    p = visitor(context).page
    p.goto(report(context, label).url)
    expect(p.locator(".report-detail .badges")).to_contain_text(re.compile("Kod kuće|Zatvoren"))


@then('{who:Person}\'s manage page of "{label:Q}" offers no way to extend the report')
def step_no_extend(context, who, label):
    p = page(context, who)
    p.goto(report(context, label).manage_url)
    expect(p.get_by_role("heading", level=1)).to_have_text("Upravljanje oglasom")
    expect(p.get_by_role("button", name="Produlji")).to_have_count(0)


@then('{who:Person}\'s edit page of "{label:Q}" shows no microchip number')
def step_no_chip(context, who, label):
    p = page(context, who)
    p.goto(report(context, label).manage_url + "uredi/")
    expect(p.get_by_label("Broj čipa")).to_have_value("")


@then("{who:Person} can download the photo in his conversation")
def step_can_download_message_photo(context, who):
    p = page(context, who)
    image = p.locator("article.msg .msg-photo img")
    expect(image).to_have_count(1)
    context.message_photo_url = urljoin(p.url, image.get_attribute("src"))
    response = p.request.get(context.message_photo_url)
    assert response.status == HTTPStatus.OK, f"{who}'s own photo link answered {response.status}"


@then("{who:Person} can no longer download that photo")
def step_cannot_download_message_photo(context, who):
    response = page(context, who).request.get(context.message_photo_url)
    assert response.status == HTTPStatus.NOT_FOUND, (
        f"{context.message_photo_url} answered {response.status} after the clean-up"
    )


@then('the photo files of "{label:Q}" are no longer served')
def step_report_photos_gone(context, label):
    urls = report(context, label).photo_urls
    assert urls, f"No photo addresses were noted for {label}"
    for url in urls:
        status = web.get(url).status
        assert status == HTTPStatus.NOT_FOUND, f"{url} answered {status} after the clean-up"
