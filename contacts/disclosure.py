"""The one piece of contact data a public page may show: an opted-in phone.

A poster may tick "show my number on the report and the poster". Only then,
and only while the report is active, the report page and the printed poster
show the number. This function is the only way public code
(reports/views_public.py) reaches ``PosterContact``, and it returns a
``PublicPhone`` with nothing but the formatted number, or None.
"""

from reports.models import Report, Status
from reports.public import PublicPhone

from . import phones
from .models import PosterContact


def public_phone(report: Report) -> PublicPhone | None:
    if report.effective_status != Status.ACTIVE:
        return None
    contact = (
        PosterContact.objects.filter(report_id=report.pk, phone_public=True)
        .only("phone", "phone_public")
        .first()
    )
    number = phones.parse(contact.phone) if contact else None
    if number is None:
        return None
    return PublicPhone(display=phones.display(number), href=phones.tel_href(number))
