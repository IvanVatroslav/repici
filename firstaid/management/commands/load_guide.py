"""Add the food guide's entries of a data file that the database does not have yet.

    python manage.py load_guide [--file PATH] [--replace-drafts]

The same rules as load_first_aid (firstaid/loading.py). The default file
is firstaid/data/guide-drafts.json.
"""

from pathlib import Path

from django.core.management.base import BaseCommand

from firstaid.loading import GUIDE_FILE, guide_entry_from, load, read_records


class Command(BaseCommand):
    help = "Add the food guide's entries of a data file that are not in the database yet."

    def add_arguments(self, parser):
        parser.add_argument("--file", type=Path, default=GUIDE_FILE, help="The data file (JSON).")
        parser.add_argument(
            "--replace-drafts",
            action="store_true",
            help="Also replace unpublished entries unchanged since the file added them.",
        )

    def handle(self, *args, file: Path, replace_drafts: bool, **options):
        loaded = load(
            read_records(file), guide_entry_from, file=file, replace_drafts=replace_drafts
        )
        self.stdout.write(loaded.summary("guide entries"))
