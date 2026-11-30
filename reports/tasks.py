"""Background tasks for reports (registered with the Postgres job queue)."""

from django.conf import settings
from django.urls import reverse
from django.utils import translation

from adapters.email import send_templated
from contacts.models import PosterContact
from jobs.queue import periodic, task

from .ownership import owner_url
from .services import expire_due_reports


def _absolute(path: str) -> str:
    return f"{settings.SITE_URL}{path}"


@task("reports.send_owner_link")
def send_owner_link(report_id: int, reason: str = "created") -> None:
    contact = PosterContact.objects.select_related("report").filter(report_id=report_id).first()
    if contact is None:
        return  # report deleted in the meantime
    report = contact.report
    token = contact.rotate_token()
    with translation.override(report.language or settings.LANGUAGE_CODE):
        send_templated(
            contact.email,
            "emails/owner_link_subject.txt",
            "emails/owner_link.txt",
            {
                "reason": reason,
                "report": report,
                "manage_url": _absolute(owner_url("manage", report.public_id, token)),
                "public_url": _absolute(reverse("reports:detail", args=[report.public_id])),
                "expiry_days": settings.REPORT_EXPIRY_DAYS,
            },
        )


@task("reports.send_owner_links_for_email")
def send_owner_links_for_email(email: str) -> None:
    contacts = list(
        PosterContact.objects.select_related("report")
        .filter(email__iexact=email.strip())
        .order_by("-report__created_at")[:20]
    )
    if not contacts:
        return  # do not reveal whether an address is known
    links = []
    for contact in contacts:
        token = contact.rotate_token()
        links.append(
            {
                "report": contact.report,
                "manage_url": _absolute(owner_url("manage", contact.report.public_id, token)),
            }
        )
    with translation.override(settings.LANGUAGE_CODE):
        send_templated(
            contacts[0].email,
            "emails/owner_links_subject.txt",
            "emails/owner_links.txt",
            {"links": links},
        )


@periodic("reports.expire_due", every_seconds=3600)
def expire_due() -> None:
    expire_due_reports()
