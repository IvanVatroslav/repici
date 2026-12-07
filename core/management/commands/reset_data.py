"""Delete every report, conversation, alert subscription, curated place,
first-aid entry, job and photo.
Dev and BDD only.

The BDD suite (bdd/) resets the data before every scenario so each one starts
from an empty site. It refuses to run unless ALLOW_DATA_RESET=1 is set in the
environment, so it cannot wipe a real database by accident. Admin users are
kept; their sessions are not.

`reset_data` resets once. `reset_data --listen PORT` stays running and resets
each time a client on 127.0.0.1:PORT sends the line "reset", answering "ok"
when the reset is done (bdd/run.py starts it once per run, which saves the
second of process start a reset costs on Windows). If a reset fails it
answers "error ..." and exits, so no later scenario runs on data that was
not reset.
"""

import os
import socket
import time

from axes.utils import reset as reset_login_attempts
from django.contrib.admin.models import LogEntry
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, connection, transaction

from adapters.storage import private_storage
from alerts.models import AlertSubscription
from firstaid.models import FirstAidEntry, GuideEntry
from jobs.models import Job
from messaging.models import BlockedEmail, Conversation
from operations.models import OperatorNotice
from places.models import CuratedPlace
from reports.models import HomeTally, Report

# How often the reset looks again whether a running job has finished.
JOB_CHECK_SECONDS = 0.1

GUARD = "ALLOW_DATA_RESET"
WAIT_SECONDS = 30
RESET_REQUEST = b"reset"


def _delete_tree(storage, path: str) -> int:
    """Delete every stored file under ``path`` (works for any storage backend)."""
    try:
        dirs, files = storage.listdir(path)
    except (FileNotFoundError, NotADirectoryError):
        return 0
    count = 0
    for name in files:
        storage.delete(f"{path}/{name}")
        count += 1
    for name in dirs:
        count += _delete_tree(storage, f"{path}/{name}")
    return count


class JobStartedDuringReset(Exception):
    """A worker claimed a job queued after the reset locked the queue."""


def _delete_data() -> None:
    """Delete every row the reset empties, never a running job's.

    A job queued after the reset locked the queued rows is not locked, so a
    worker can claim it meanwhile; deleting its row would crash the worker
    at the job's final save. Under READ COMMITTED a DELETE that meets a row
    being claimed waits, then re-checks its WHERE on the claimed row, so the
    running job stays; and a job running then undoes the whole reset.
    """
    Conversation.objects.all().delete()
    AlertSubscription.objects.all().delete()
    BlockedEmail.objects.all().delete()
    Report.objects.all().delete()  # photos, contacts, match candidates
    HomeTally.objects.all().delete()  # outlives reports on purpose
    CuratedPlace.objects.all().delete()  # and their opening hours
    FirstAidEntry.objects.all().delete()
    GuideEntry.objects.all().delete()
    Job.objects.exclude(status=Job.Status.RUNNING).delete()
    if Job.objects.filter(status=Job.Status.RUNNING).exists():
        raise JobStartedDuringReset
    Session.objects.all().delete()
    LogEntry.objects.all().delete()
    # Its one row stays (operations/models.py); a pending email is forgotten.
    OperatorNotice.objects.update(notify_due_at=None, last_sent_at=None, last_event_at=None)


def reset_everything() -> int:
    """Delete the data; return how many stored files were deleted."""
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        try:
            with transaction.atomic():
                # Lock the queued jobs so no worker can claim one while we
                # delete, and wait for a job that is already running to
                # finish, so it cannot send an email about data from before
                # the reset.
                list(Job.objects.select_for_update().values_list("pk", flat=True))
                if not Job.objects.filter(status=Job.Status.RUNNING).exists():
                    _delete_data()
                    break
        except JobStartedDuringReset:
            pass  # rolled back; wait for that job like any running one
        if time.monotonic() > deadline:
            raise CommandError("A background job is still running; try again.")
        time.sleep(JOB_CHECK_SECONDS)
    cache.clear()  # rate-limit counters
    reset_login_attempts()  # admin login lockouts
    # Report photos, and message photos left behind by an interrupted
    # deletion (the signal removes them after commit).
    files = _delete_tree(default_storage, "reports")
    return files + _delete_tree(private_storage(), "messages")


class Command(BaseCommand):
    help = (
        "Delete all reports, conversations, alert subscriptions, curated places, jobs, "
        "rate-limit counters, admin login lockouts and photos. "
        f"Refuses to run unless {GUARD}=1. For development and the BDD suite only."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--listen",
            type=int,
            metavar="PORT",
            help="Stay running and reset whenever a client on 127.0.0.1:PORT sends 'reset'.",
        )

    def handle(self, *args, **options):
        if os.environ.get(GUARD) != "1":
            raise CommandError(
                f"Refusing to delete data: set {GUARD}=1 to confirm that the database "
                f"{connection.settings_dict.get('NAME')!r} may be wiped."
            )
        if options["listen"] is None:
            files = reset_everything()
            self.stdout.write(f"Data reset ({files} stored file(s) deleted)")
            return
        self.serve(options["listen"])

    def serve(self, port: int) -> None:
        with socket.create_server(("127.0.0.1", port)) as server:
            self.stdout.write(f"Resetting on request at 127.0.0.1:{port}")
            self.stdout.flush()
            while True:
                client, _address = server.accept()
                with client, client.makefile("rwb") as stream:
                    request = stream.readline().strip()
                    if request == b"":
                        continue  # a client that only checked the port is open
                    if request != RESET_REQUEST:
                        raise CommandError(f"Expected {RESET_REQUEST!r}, got {request!r}")
                    self.answer(stream)

    def answer(self, stream) -> None:
        """Reset and say so; on any failure say why, then stop serving."""
        close_old_connections()  # a connection the database dropped is opened again
        try:
            files = reset_everything()
        except Exception as exc:
            stream.write(f"error {type(exc).__name__}: {exc}\n".encode())
            stream.flush()
            raise
        stream.write(f"ok {files} stored file(s) deleted\n".encode())
        stream.flush()
