"""The verdict of the health address (operations/views.py) for an uptime checker."""

from datetime import timedelta

# The worker records a heartbeat every minute (operations/tasks.py). A job
# runs for at most EMAIL_TIMEOUT or one photo's embedding before periodic
# tasks run again, so ten minutes of silence means no worker runs them.
WORKER_SILENT_AFTER = timedelta(minutes=10)

HEALTHY = (200, "ok")
DATABASE_DOWN = (503, "database")
WORKER_SILENT = (503, "worker")


def verdict(database_answers: bool, since_heartbeat: timedelta | None) -> tuple[int, str]:
    """The status code and the one word answered, from whether the database
    answered and how long ago a worker last ran its periodic tasks (None:
    never)."""
    if not database_answers:
        return DATABASE_DOWN
    if since_heartbeat is None or since_heartbeat > WORKER_SILENT_AFTER:
        return WORKER_SILENT
    return HEALTHY
