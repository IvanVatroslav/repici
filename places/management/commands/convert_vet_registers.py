"""Turn the Ministry of Agriculture's register files into draft places.

    python manage.py convert_vet_registers <folder> [--out PATH] [--drafts PATH]

The folder holds the six XLSX files of the data.gov.hr dataset
"Veterinarstvo" (places/data/REGISTER.md); only the downloads listed in
places/registers.py are read, by their SHA-256. Writes the places known
only from the register to ``--out`` (places/data/register-drafts.json), in
the format ``load_places --file`` reads, and adds the register as a further
source to the Zagreb drafts in ``--drafts`` (places/data/drafts.json) that
are the same place, filling a missing point. Running it again on the same
files writes the same files.

Nothing is loaded into the database and nothing is published: run
``load_places --file`` afterwards, and publish in the admin.
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from places import registers

DATA = Path(__file__).resolve().parents[2] / "data"
JSON_INDENT = 2


def _write_json(path: Path, records: list[dict]) -> None:
    """The Zagreb drafts' own layout, two spaces deep."""
    text = json.dumps(records, ensure_ascii=False, indent=JSON_INDENT)
    path.write_text(text + "\n", encoding="utf-8")


def _write_one_per_line(path: Path, records: list[dict]) -> None:
    """One place per line: hundreds of places stay a few hundred lines, and a
    new download changes the lines of the places that changed."""
    lines = ",\n".join(json.dumps(record, ensure_ascii=False) for record in records)
    path.write_text(f"[\n{lines}\n]\n", encoding="utf-8")


class Command(BaseCommand):
    help = "Write draft places from the Ministry of Agriculture's register files."

    def add_arguments(self, parser):
        parser.add_argument("folder", type=Path, help="The folder with the register files.")
        parser.add_argument("--out", type=Path, default=DATA / "register-drafts.json")
        parser.add_argument("--drafts", type=Path, default=DATA / "drafts.json")

    def _rows(self, folder: Path) -> list[registers.RegisterRow]:
        rows = []
        for file_name in registers.DOWNLOADS:
            path = folder / file_name
            try:
                data = path.read_bytes()
                registers.check_download(file_name, data)
                rows += registers.register_rows(file_name, data)
            except OSError as error:
                raise CommandError(f"Cannot read {path}: {error}") from error
            except registers.RegisterError as error:
                raise CommandError(f"{path}: {error}") from error
        return rows

    def handle(self, *args, folder: Path, out: Path, drafts: Path, **options):
        rows = self._rows(folder)
        try:
            zagreb_drafts = json.loads(drafts.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise CommandError(f"Cannot read the drafts file {drafts}: {error}") from error
        try:
            result, updated = registers.convert(rows, zagreb_drafts, settings.PLACES_AREA_BBOX)
        except (registers.RegisterError, ValueError) as error:
            raise CommandError(str(error)) from error
        _write_one_per_line(out, result.records)
        _write_json(drafts, updated)
        self._report(result)

    def _report(self, result: registers.Conversion) -> None:
        write = self.stdout.write
        for file_name, count in result.rows_read.items():
            write(f"Read {count} rows of {file_name}.")
        write(f"Wrote {len(result.records)} records; {result.merged_rows} rows merged into others.")
        reasons: dict[str, int] = {}
        for _label, reason in result.dropped:
            reasons[reason] = reasons.get(reason, 0) + 1
        for reason, count in sorted(reasons.items()):
            write(f"Left out {count} rows: {reason}.")
        for label, reason in result.dropped:
            if reason.startswith("no "):
                write(f"  {label}: {reason}")
        write(f"Points left out: {len(result.points_dropped)}.")
        for line in result.points_dropped:
            write(f"  {line}")
        write(f"Zagreb drafts that are register rows: {len(result.drafts_matched)}.")
        for key, labels in result.drafts_matched.items():
            write(f"  {key}: {'; '.join(labels)}")
        write(f"Conflicts, neither added nor attached: {len(result.conflicts)}.")
        for conflict in result.conflicts:
            write(f"  {conflict}")
