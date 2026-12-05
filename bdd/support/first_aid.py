"""First aid: the drafts as a vet would publish them, and the section's addresses.

Scenarios fill the list through the app's own loader (`manage.py
load_first_aid --file`), never through the database: they copy entries
from the repository's drafts (firstaid/data/drafts.json, a data file, not
the app's code), mark them read by a vet yesterday and published, and
change what a scenario needs changed.
"""

import json
import tempfile
from datetime import date, timedelta
from pathlib import Path

from . import manage

DRAFTS = Path(__file__).resolve().parents[2] / "firstaid" / "data" / "drafts.json"
LIST_PATH = "/prva-pomoc/"
ADMIN_LIST_PATH = "/admin/firstaid/firstaidentry/"


def entry_path(slug: str) -> str:
    return f"{LIST_PATH}{slug}/"


def drafts() -> dict[str, dict]:
    return {record["slug"]: record for record in json.loads(DRAFTS.read_text(encoding="utf-8"))}


def vet_read_on() -> date:
    """Yesterday: a vet's date can never be in the future."""
    return date.today() - timedelta(days=1)


def load(context, records: list[dict]) -> None:
    """Run the app's loader on these records."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False)
    try:
        manage.run(context.cfg.manage, "load_first_aid", "--file", file.name)
    finally:
        Path(file.name).unlink()


def published(record: dict, **changes) -> dict:
    """The draft as a vet published it, with ``changes`` applied."""
    return {**record, "published": True, "vet_read_on": vet_read_on().isoformat(), **changes}


def without_english(record: dict) -> dict:
    return {**record, "en": {}}
