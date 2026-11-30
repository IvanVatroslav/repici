from jobs.queue import periodic

from .retention import purge_old_contacts


@periodic("contacts.purge_old_contacts", every_seconds=24 * 3600)
def purge_old_contacts_daily() -> None:
    purge_old_contacts()
