"""Add the first-aid entries of a data file that the database does not have yet.

    python manage.py load_first_aid [--file PATH] [--replace-drafts]

Safe to run again: an entry whose address (slug) is already in the database
is left exactly as it is, so nothing edited in the admin is ever
overwritten. ``--replace-drafts`` replaces only entries that are
unpublished and still as the loader added them, so corrected drafts can be
loaded again; what it leaves alone is in firstaid/loading.py. A record
with ``sources_checked_on`` is added published as compared with its
sources; a file never sets a vet's date (firstaid/loading.py).

A management command, not a data migration: the codebase's data migrations
only fill in columns of existing rows, and drafts that the editor deletes
should not come back on the next deploy.
"""

from pathlib import Path

from django.core.management.base import BaseCommand

from firstaid.loading import FIRST_AID_FILE, first_aid_entry_from, load, read_records


class Command(BaseCommand):
    help = "Add the first-aid entries of a data file that are not in the database yet."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file", type=Path, default=FIRST_AID_FILE, help="The data file (JSON)."
        )
        parser.add_argument(
            "--replace-drafts",
            action="store_true",
            help="Also replace unpublished entries unchanged since the file added them.",
        )

    def handle(self, *args, file: Path, replace_drafts: bool, **options):
        loaded = load(
            read_records(file), first_aid_entry_from, file=file, replace_drafts=replace_drafts
        )
        self.stdout.write(loaded.summary("first-aid entries"))
