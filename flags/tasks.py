from jobs.queue import periodic

from .services import purge_old_flags


@periodic("flags.purge_old_flags", every_seconds=24 * 3600)
def purge_old_flags_daily() -> None:
    purge_old_flags()
