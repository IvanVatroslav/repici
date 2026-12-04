"""Emails to owners of lost pets about found and spotted reports nearby, as people see them."""

from .mailbox import Email

# The part of every subject that all species share ("Netko je u blizini prijavio mačku").
SUBJECT = "Netko je u blizini prijavio"
SUBJECT_BY_SPECIES = {
    "cat": "Netko je u blizini prijavio mačku",
    "dog": "Netko je u blizini prijavio psa",
    "other": "Netko je u blizini prijavio životinju",
}
STOP_LINK = "/obavijesti/u-blizini/odjava/"
STOP_QUESTION = "Zaustaviti e-mailove o prijavama u blizini?"
STOP_BUTTON = "Da, zaustavi te e-mailove"
STOPPED = "Ti e-mailovi su zaustavljeni"


def stop_link(email: Email) -> str:
    return email.link_containing(STOP_LINK)
