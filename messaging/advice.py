"""Which safety advice a reader gets, chosen by their side of a report.

The owner of a lost animal is the one scammers ask for money, so "never
pay" is for owners. A finder, a person who posted a sighting or an alert
subscriber is never asked to pay; for them the risk is the other way round
(being offered money, or handing an animal to the wrong person). On a
report of an animal no longer alive both sides keep only money and "never
pass on a code": nobody can photograph that animal today or hand it over.
Pure: the conversation page, the contact form and every email that carries
the advice ask here.
"""

from django.utils.translation import gettext_lazy as _

from reports.models import ReportType
from reports.wording import FOUND_DEAD, SPOTTED_DEAD

from .models import Role

NEVER_PAY = _("Never pay anyone to get your pet back, not even for transport, food or a vet.")
NO_SMS_CODES = _(
    "Never pass on a code you received by SMS, whoever asks and whatever the reason. "
    "Scammers use it to take over your accounts."
)
FRESH_PHOTO = _(
    "Ask for a fresh photo of the animal, taken today, for example next to an object you name. "
    "Meet in a public place."
)
CHECK_CLAIMANT = _(
    "Before you hand the animal over, ask for older photos or the pet's booklet, and ask about "
    "something your photos do not show."
)
NO_MONEY = _("Do not ask for or accept money for returning an animal.")
NEVER_PAY_FOR_NEWS = _("Never pay anyone for news of your pet, whatever reason they give.")
NO_MONEY_FOR_NEWS = _("Do not ask for or accept money for what you tell the owner.")

# Who reads the advice.
OWNER = "owner"  # looking for their own animal
FINDER_WITH_ANIMAL = "finder_with_animal"  # posted a found report: someone may claim it
HELPER = "helper"  # wrote about a lost report, posted a sighting, or gets alerts
UNKNOWN = "unknown"  # the report is gone, or the page does not say which
GRIEVING_OWNER = "grieving_owner"  # wrote about an animal found or seen no longer alive
FINDER_OF_DEAD = "finder_of_dead"  # posted that report

LINES = {
    OWNER: (NEVER_PAY, NO_SMS_CODES, FRESH_PHOTO),
    FINDER_WITH_ANIMAL: (CHECK_CLAIMANT, NO_MONEY, NO_SMS_CODES),
    HELPER: (NO_MONEY, NO_SMS_CODES),
    UNKNOWN: (NO_SMS_CODES,),
    GRIEVING_OWNER: (NEVER_PAY_FOR_NEWS, NO_SMS_CODES),
    FINDER_OF_DEAD: (NO_MONEY_FOR_NEWS, NO_SMS_CODES),
}

# Keyed by the report's kind (Report.kind): its type, or found_dead and spotted_dead.
POSTER_SIDE = {
    ReportType.LOST: OWNER,
    ReportType.FOUND: FINDER_WITH_ANIMAL,
    ReportType.SPOTTED: HELPER,
    FOUND_DEAD: FINDER_OF_DEAD,
    SPOTTED_DEAD: FINDER_OF_DEAD,
}
# The person who writes about a found or spotted report is most likely its owner.
SENDER_SIDE = {
    ReportType.LOST: HELPER,
    ReportType.FOUND: OWNER,
    ReportType.SPOTTED: OWNER,
    FOUND_DEAD: GRIEVING_OWNER,
    SPOTTED_DEAD: GRIEVING_OWNER,
}


def reader(role: str, report_kind: str | None) -> str:
    """Who reads the advice: ``role`` in a conversation about a report of
    ``report_kind`` (``Report.kind``; None when the report is gone)."""
    if report_kind is None:
        return UNKNOWN
    if role == Role.POSTER:
        return POSTER_SIDE[report_kind]
    if role == Role.SENDER:
        return SENDER_SIDE[report_kind]
    raise ValueError(f"Unknown conversation role {role!r}")


def safety_lines(role: str, report_kind: str | None) -> tuple:
    """The safety advice, line by line, for ``role`` about a ``report_kind`` report."""
    return LINES[reader(role, report_kind)]
