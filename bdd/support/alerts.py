"""The alert sign-up page and the emails it leads to, as a person sees them."""

import re

from playwright.sync_api import Page

from . import ui
from .mailbox import Email

PATH = "/obavijesti/"
LINK_TEXT = "Javi mi kad se nešto pojavi u blizini"
CONFIRM_SUBJECT = "Potvrdi obavijesti"
ALERT_SUBJECT = "u blizini mjesta koje pratiš"
CONFIRM_LINK = "/obavijesti/potvrdi/"
STOP_LINK = "/obavijesti/odjava/"
ANIMALS = {"cats": "Mačke", "dogs": "Psi", "cats and dogs": "Mačke i psi"}
CONSENT = "Šalji mi e-mailove o novim oglasima u blizini ovog mjesta."
SUBMIT = "Šalji mi obavijesti"
CONFIRM_BUTTON = "Da, šalji mi obavijesti"
CONFIRMED = "Obavijesti su uključene"
COORDINATES = re.compile(r"^\s*(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)\s*$")


def fill_and_send(
    page: Page, *, animals: str, radius: str, point: tuple[float, float], email: str
) -> None:
    """On the open sign-up page: choose, mark the place, give the address, send."""
    ui.choose(page, ANIMALS[animals])
    ui.set_coordinates(page, *point)
    page.get_by_label("Koliko daleko od tog mjesta").select_option(label=radius)
    page.get_by_label("Tvoja e-mail adresa").fill(email)
    page.get_by_label(CONSENT).check()
    ui.click_and_wait(page, page.get_by_role("button", name=SUBMIT))


def confirm_link(email: Email) -> str:
    return email.link_containing(CONFIRM_LINK)


def stop_link(email: Email) -> str:
    return email.link_containing(STOP_LINK)
