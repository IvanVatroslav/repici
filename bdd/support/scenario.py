"""Small helpers that steps share: who is acting, which report is meant."""

from .people import Person
from .ui import Report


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
    return report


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
    return [item.strip() for item in text.replace(" and ", ",").split(",") if item.strip()]
