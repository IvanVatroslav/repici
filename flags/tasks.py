from core.dates import SECONDS_PER_DAY
from jobs.queue import periodic

from .services import purge_old_flags


@periodic("flags.purge_old_flags", every_seconds=SECONDS_PER_DAY)
def purge_old_flags_daily() -> None:
    purge_old_flags()
