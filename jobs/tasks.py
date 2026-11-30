from . import queue


@queue.periodic("jobs.purge_finished", every_seconds=24 * 3600)
def purge_finished_jobs() -> None:
    queue.purge_finished()
