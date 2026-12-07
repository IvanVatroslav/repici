from core.dates import SECONDS_PER_DAY
from jobs.queue import periodic

from .retention import purge_old_contacts


@periodic("contacts.purge_old_contacts", every_seconds=SECONDS_PER_DAY)
def purge_old_contacts_daily() -> None:
    purge_old_contacts()
