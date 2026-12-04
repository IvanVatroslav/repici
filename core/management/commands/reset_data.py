"""Delete every report, conversation, alert subscription, curated place, job and photo.
Dev and BDD only.

The BDD suite (bdd/) runs this between scenarios so each one starts from an
empty site. It refuses to run unless ALLOW_DATA_RESET=1 is set in the
environment, so it cannot wipe a real database by accident. Admin users are
kept; their sessions are not.
"""

import os
import time

from axes.utils import reset as reset_login_attempts
from django.contrib.admin.models import LogEntry
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from alerts.models import AlertSubscription
from jobs.models import Job
from messaging.models import BlockedEmail, Conversation
from places.models import CuratedPlace
from reports.models import Report

GUARD = "ALLOW_DATA_RESET"
WAIT_SECONDS = 30


def _delete_tree(path: str) -> int:
    """Delete every stored file under ``path`` (works for any storage backend)."""
    try:
        dirs, files = default_storage.listdir(path)
    except (FileNotFoundError, NotADirectoryError):
        return 0
    count = 0
    for name in files:
        default_storage.delete(f"{path}/{name}")
        count += 1
    for name in dirs:
        count += _delete_tree(f"{path}/{name}")
    return count


class Command(BaseCommand):
    help = (
        "Delete all reports, conversations, alert subscriptions, curated places, jobs, "
        "rate-limit counters, admin login lockouts and photos. "
        f"Refuses to run unless {GUARD}=1. For development and the BDD suite only."
    )

    def handle(self, *args, **options):
        if os.environ.get(GUARD) != "1":
            raise CommandError(
                f"Refusing to delete data: set {GUARD}=1 to confirm that the database "
                f"{connection.settings_dict.get('NAME')!r} may be wiped."
            )
        deadline = time.monotonic() + WAIT_SECONDS
        while True:
            with transaction.atomic():
                # Lock the queue so no worker can claim a job while we delete,
                # and wait for a job that is already running to finish, so it
                # cannot send an email about data from before the reset.
                list(Job.objects.select_for_update().values_list("pk", flat=True))
                if not Job.objects.filter(status=Job.Status.RUNNING).exists():
                    Conversation.objects.all().delete()
                    AlertSubscription.objects.all().delete()
                    BlockedEmail.objects.all().delete()
                    Report.objects.all().delete()  # photos, contacts, match candidates
                    CuratedPlace.objects.all().delete()  # and their opening hours
                    Job.objects.all().delete()
                    Session.objects.all().delete()
                    LogEntry.objects.all().delete()
                    break
            if time.monotonic() > deadline:
                raise CommandError("A background job is still running; try again.")
            time.sleep(0.1)
        cache.clear()  # rate-limit counters
        reset_login_attempts()  # admin login lockouts
        files = _delete_tree("reports")
        self.stdout.write(f"Data reset ({files} stored file(s) deleted)")
