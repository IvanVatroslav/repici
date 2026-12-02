"""Steps that check that private details never reach public pages."""

from behave import given, then, when
from playwright.sync_api import expect
from support import photos, reminders, ui, web
from support.geo import distance_m, public_point
from support.places import PLACES
from support.scenario import person, remember_report, report, visitor


def _private_strings(context) -> dict[str, str]:
    d = context.private
    digits = "".join(c for c in d["phone"] if c.isdigit())
    lat, lng = d["exact"]
    return {
        "email": d["email"],
        "email name": d["email"].split("@")[0],
        "phone as typed": d["phone"],
        "phone digits": digits,
        "phone without area code": digits[3:],
        "phone end": d["phone"].split(" ", 1)[1],
        "phone international": "385" + digits[1:],
        "microchip": d["microchip"],
        "secret mark": d["secret mark"],
        "part of the secret mark": "u obliku srca",
        "exact latitude": f"{lat:.6f}",
        "exact longitude": f"{lng:.6f}",
        "exact latitude, 5 decimals": f"{lat:.6f}"[:-1],
        "exact longitude, 5 decimals": f"{lng:.6f}"[:-1],
    }


def _leaks(context, text: str) -> list[str]:
    return [name for name, value in _private_strings(context).items() if value in text]


@given("Ana has posted a lost cat report with these private details:")
def step_post_private(context):
    details = {row["detail"]: row["value"] for row in context.table}
    lat, lng = (float(v) for v in details["exact pin"].split(","))
    details["exact"] = (lat, lng)
    context.private = details
    ana = person(context, "Ana")
    ana.email = details["email"]
    ana.phone = details["phone"]
    posted = ui.post_report(
        ana.page,
        context.photo_dir,
        context.base_url,
        kind="lost",
        species="cat",
        poster="Ana",
        name="Mrkva",
        email=details["email"],
        phone=details["phone"],
        microchip=details["microchip"],
        secret_mark=details["secret mark"],
        exact=(lat, lng),
        area="Donji grad",
        photos=(details["photo"],),
    )
    remember_report(context, posted)


def _public_url(context, name: str) -> str:
    base = context.base_url
    maksimir = PLACES["Maksimir"]
    return {
        "the home page": f"{base}/",
        "the list of reports": f"{base}/oglasi/",
        "the list of reports near Maksimir": (
            f"{base}/oglasi/?lat={maksimir[0]}&lng={maksimir[1]}&km=25"
        ),
        "the list including resolved reports": f"{base}/oglasi/?scope=all",
        "the map page": f"{base}/oglasi/karta/",
        "the report page": report(context).url,
        "the contact page": f"{report(context).url}kontakt/",
        "the poster page": f"{report(context).url}plakat/",
        "the privacy page": f"{base}/privatnost/",
    }[name]


@when("a visitor opens {public_page}")
def step_visitor_opens(context, public_page):
    url = _public_url(context, public_page)
    p = visitor(context).page
    p.goto(url)
    if public_page == "the map page":
        # Open the report's popup too, so its text is part of the page.
        marker = p.locator("#reports-map path.leaflet-interactive").first
        marker.click()
        expect(p.locator(".leaflet-popup-content")).to_be_visible()
    context.checked_url = url


@then("none of the private details appear on the page or in its source")
def step_no_leaks_on_page(context):
    p = visitor(context).page
    rendered = p.content() + "\n" + ui.visible_text(p)
    source = web.get(p.url)
    assert source.status == 200, f"{p.url} answered {source.status}"
    leaks = {
        "the page as shown": _leaks(context, rendered),
        "the page source": _leaks(context, source.text),
    }
    leaks = {where: what for where, what in leaks.items() if what}
    assert not leaks, f"Private details leak on {p.url}: {leaks}"


@when("a visitor downloads the map data")
def step_geojson(context):
    context.geojson = web.get(context.base_url + "/oglasi/karta.geojson?scope=all")
    assert context.geojson.status == 200


@then("none of the private details appear in it")
def step_no_leaks_geojson(context):
    leaks = _leaks(context, context.geojson.text)
    assert not leaks, f"Private details leak in the map data: {leaks}"


@then("the report's public place is within {meters:N} m of the exact pin")
def step_public_near(context, meters):
    context.public_point = public_point(context.base_url, report(context).public_id)
    d = distance_m(context.public_point, context.private["exact"])
    assert d <= meters, f"The public place is {d:.0f} m from the exact pin (limit {meters} m)"


@then("it is not the exact pin")
def step_not_exact(context):
    d = distance_m(context.public_point, context.private["exact"])
    assert d > 1, f"The public place is the exact pin ({d:.2f} m away)"


@then("the circle on the report page is drawn around the same public place")
def step_circle_same(context):
    p = visitor(context).page
    p.goto(report(context).url)
    detail_map = p.locator("#detail-map")
    lat = float(detail_map.get_attribute("data-lat"))
    lng = float(detail_map.get_attribute("data-lng"))
    d = distance_m((lat, lng), context.public_point)
    assert d < 1, f"The report page's circle is {d:.1f} m away from the public place"


@when("a visitor downloads the report's photo and its thumbnail")
def step_download_photos(context):
    urls = report(context).photo_urls
    assert len(urls) == 2, f"Expected a photo and a thumbnail, got {urls}"
    context.downloads = {}
    for url in urls:
        response = web.get(url)
        assert response.status == 200, f"{url} answered {response.status}"
        context.downloads[url] = response.body


@then("neither file contains EXIF data or GPS coordinates")
def step_no_exif(context):
    for url, data in context.downloads.items():
        info = photos.describe(data)
        assert info["exif_tags"] == 0 and not info["gps"] and not info["has_exif_block"], (
            f"The served file {url} still carries metadata: {info}"
        )


@then("none of the private details appear in the reminder")
def step_no_leaks_in_reminder(context):
    email = context.last_email
    assert email is not None and email.subject.startswith(reminders.SUBJECT)
    leaks = _leaks(context, email.text)
    assert not leaks, f"Private details leak in the reminder email: {leaks}"


@when('a visitor follows the "{which:Q}" link in Ana\'s reminder')
def step_visitor_reminder_link(context, which):
    url = reminders.link(context.last_email, which, report(context).public_id)
    p = visitor(context).page
    ui.goto_checked(p, url, reminders.PAGE_TITLE[which])
    context.checked_url = url
