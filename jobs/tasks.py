from core.dates import SECONDS_PER_DAY

from . import queue


@queue.periodic("jobs.purge_finished", every_seconds=SECONDS_PER_DAY)
def purge_finished_jobs() -> None:
    queue.purge_finished()
