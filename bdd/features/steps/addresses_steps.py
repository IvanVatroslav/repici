"""Steps for addresses with a malformed id in them."""

from http import HTTPStatus

from behave import then
from support import web


@then('a visitor asking for "{path:Q}" is shown the page that is not there')
def step_malformed_address(context, path):
    response = web.get(context.base_url + path)
    assert response.status == HTTPStatus.NOT_FOUND, f"{path} answered {response.status}"
    assert "Stranica nije pronađena" in response.text, f"{path} did not show the 404 page"
