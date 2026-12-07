"""Steps for discovery.feature: the sitemap, the robots file, noindex and
the count of pets back home."""

import re
from http import HTTPStatus

from behave import then
from support import web
from support.scenario import page, person, report

NOINDEX = "noindex"


def _sitemap_locations(context) -> list[str]:
    response = web.get(f"{context.base_url}/sitemap.xml")
    assert response.status == HTTPStatus.OK, f"/sitemap.xml answered {response.status}"
    return re.findall(r"<loc>([^<]+)</loc>", response.text)


def _paths(locations: list[str]) -> set[str]:
    # The sitemap's addresses start with SITE_URL, the instance's own address.
    return {re.sub(r"^https?://[^/]+", "", loc) for loc in locations}


@then('the sitemap lists the report "{label:Q}"')
def step_sitemap_lists(context, label):
    path = f"/oglas/{report(context, label).public_id}/"
    paths = _paths(_sitemap_locations(context))
    assert path in paths, f"{path} is missing from the sitemap: {sorted(paths)}"


@then('the sitemap does not list the report "{label:Q}"')
def step_sitemap_not_lists(context, label):
    public_id = report(context, label).public_id
    listed = [loc for loc in _sitemap_locations(context) if public_id in loc]
    assert not listed, f"The sitemap lists {listed}"


@then("the sitemap lists these pages:")
def step_sitemap_pages(context):
    locations = _sitemap_locations(context)
    wrong_host = [loc for loc in locations if not loc.startswith(context.base_url + "/")]
    assert not wrong_host, f"Addresses not on {context.base_url}: {wrong_host}"
    paths = _paths(locations)
    missing = [row["address"] for row in context.table if row["address"] not in paths]
    assert not missing, f"Missing from the sitemap: {missing}; it lists {sorted(paths)}"


@then("the robots file names the sitemap and keeps crawlers out of the administration")
def step_robots(context):
    response = web.get(f"{context.base_url}/robots.txt")
    assert response.status == HTTPStatus.OK, f"/robots.txt answered {response.status}"
    lines = [line.strip() for line in response.text.splitlines()]
    assert f"Sitemap: {context.base_url}/sitemap.xml" in lines, response.text
    assert "Disallow: /admin/" in lines, response.text
    # Only the admin: a page a crawler may not read never shows it its noindex.
    disallowed = [line for line in lines if line.startswith("Disallow:")]
    assert disallowed == ["Disallow: /admin/"], response.text


def _robots_header(url: str) -> str | None:
    response = web.get(url)
    assert response.status == HTTPStatus.OK, f"{url} answered {response.status}"
    return response.headers.get("x-robots-tag")


@then('search engines may index the report page of "{label:Q}"')
def step_indexable(context, label):
    url = report(context, label).url
    assert _robots_header(url) is None, f"{url} asks search engines not to index it"


@then('search engines are asked not to index the report page of "{label:Q}"')
def step_not_indexable(context, label):
    url = report(context, label).url
    assert _robots_header(url) == NOINDEX, f"{url} may be indexed"


@then("search engines are asked not to index {who:Person}'s manage page")
def step_manage_not_indexable(context, who):
    someone = person(context, who)
    url = report(context).manage_url
    # Fetched with the owner's cookie, so it is the manage page and not the refusal.
    response = page(context, who).request.get(url)
    assert response.status == HTTPStatus.OK, (
        f"{someone.name}'s manage page answered {response.status}"
    )
    assert "Upravljanje oglasom" in response.text(), f"{url} is not the manage page"
    robots = response.headers.get("x-robots-tag")
    assert robots == NOINDEX, f"{url} sends X-Robots-Tag {robots!r}"


@then("search engines may index the list of reports, but not a filtered one")
def step_list_indexable(context):
    assert _robots_header(f"{context.base_url}/oglasi/") is None, "/oglasi/ says noindex"
    filtered = f"{context.base_url}/oglasi/?type=lost"
    assert _robots_header(filtered) == NOINDEX, f"{filtered} may be indexed"


@then('the about page says "{text:Q}"')
def step_about_says(context, text):
    response = web.get(f"{context.base_url}/o-nama/")
    assert text in response.text, f"The about page does not say {text!r}"


@then('the home page says "{text:Q}"')
def step_home_says(context, text):
    response = web.get(f"{context.base_url}/")
    assert text in response.text, f"The home page does not say {text!r}"


@then("neither the about page nor the home page counts pets back home")
def step_no_count(context):
    for path in ("/o-nama/", "/"):
        response = web.get(f"{context.base_url}{path}")
        assert response.status == HTTPStatus.OK, f"{path} answered {response.status}"
        assert "kod kuće, kako" not in response.text, f"{path} shows a count of pets back home"
