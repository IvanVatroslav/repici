"""Small helpers that steps share: who is acting, which report is meant."""

import csv

from . import ui
from .people import Person
from .ui import Report

# A report's short address is the first six characters of its public id
# (mirrors reports.codes.PRINTED_LENGTH).
PRINTED_CODE_LENGTH = 6


def person(context, who: str) -> Person:
    """The person named in a step; "she"/"he" means the last person named."""
    if who in ("she", "he"):
        who = getattr(context, "last_person", None)
        if who is None:
            raise AssertionError("A step says she/he before naming anybody")
    else:
        context.last_person = who
    return context.cast.get(who)


def visitor(context) -> Person:
    """An anonymous visitor, without changing who "she"/"he" refers to."""
    return context.cast.get("a stranger")


def page(context, who: str):
    return person(context, who).page


def remember_report(context, report: Report) -> Report:
    context.report = report
    context.reports[report.label] = report
    context.reports_by_poster = getattr(context, "reports_by_poster", {})
    context.reports_by_poster[report.poster] = report
    return report


def post_as(context, who: str, kind: str, species: str, **fields) -> Report:
    """Post a report through the form as this person, with their email (and
    their phone, if they have one), and remember it."""
    someone = person(context, who)
    fields.setdefault("email", someone.email)
    if someone.phone:
        fields.setdefault("phone", someone.phone)
    posted = ui.post_report(
        someone.page,
        context.photo_dir,
        context.base_url,
        kind=kind,
        species=species,
        poster=someone.name,
        **fields,
    )
    return remember_report(context, posted)


def own_report(context, who: str) -> Report:
    """The scenario's report if this person posted it, else the one they posted last.

    Labels can repeat when several people post reports without a name, so
    "his report" or "her report" is resolved by who posted it.
    """
    name = person(context, who).name
    current = report(context)
    posted = getattr(context, "reports_by_poster", {})
    if current.poster == name or name not in posted:
        return current
    return posted[name]


def report(context, label: str | None = None) -> Report:
    if label is None:
        if context.report is None:
            raise AssertionError("No report has been posted in this scenario yet")
        return context.report
    if label not in context.reports:
        raise AssertionError(f"No report called {label!r}; known: {list(context.reports)}")
    return context.reports[label]


def share_image_url(context, label: str | None = None) -> str:
    """The report's 1080x1350 share image."""
    return f"{report(context, label).url}slika.jpg"


def split_list(text: str) -> list[str]:
    """Items separated by commas or " and ". An item with a comma of its own
    is written in double quotes: Mrkva, "Pronađen pas · Jarun, Trešnjevka - jug"."""
    row = next(csv.reader([text.replace(" and ", ",")], skipinitialspace=True))
    return [item.strip() for item in row if item.strip()]
