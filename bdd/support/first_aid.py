"""First aid and the food guide: entries as they are published, and their addresses.

Scenarios fill both lists through the app's own loaders (`manage.py
load_first_aid --file`, `manage.py load_guide --file`), never through the
database. First-aid entries are copied from the repository's drafts
(firstaid/data/drafts.json, a data file, not the app's code); guide entries
from the test file firstaid/tests/data/guide-sample.json, whose every line
says it is a test. A file publishes an entry only with the day its lines
were compared with its sources; a vet's reading is entered in the
administration (``enter_vet_reading``), as staff would.
"""

import json
import re
import tempfile
from datetime import date, timedelta
from http import HTTPStatus
from pathlib import Path

from playwright.sync_api import expect

from . import admin, manage, ui, web

ROOT = Path(__file__).resolve().parents[2]
DRAFTS = ROOT / "firstaid" / "data" / "drafts.json"
GUIDE_SAMPLE = ROOT / "firstaid" / "tests" / "data" / "guide-sample.json"
LIST_PATH = "/prva-pomoc/"
GUIDE_PATH = "/sto-smije/"
ADMIN_LIST_PATH = "/admin/firstaid/firstaidentry/"
GUIDE_ADMIN_LIST_PATH = "/admin/firstaid/guideentry/"
VET_DATE_LABEL = "Veterinar pročitao:"
CHECKED_DATE_LABEL = "Uspoređeno s izvorima:"
FROM_SOURCES = "Sastavljeno iz navedenih izvora. Veterinar ovo nije pročitao."
FROM_SOURCES_EN = "Put together from the sources below. No vet has read this."


def status(url: str) -> int:
    return web.get(url).status


def sitemap_paths(base: str) -> set[str]:
    """The paths /sitemap.xml lists, without the site's address."""
    response = web.get(f"{base}/sitemap.xml")
    assert response.status == HTTPStatus.OK, f"/sitemap.xml answered {response.status}"
    return {
        re.sub(r"^https?://[^/]+", "", loc)
        for loc in re.findall(r"<loc>([^<]+)</loc>", response.text)
    }


def sitemap_source(base: str) -> str:
    return web.get(f"{base}/sitemap.xml").text


def entry_path(slug: str) -> str:
    return f"{LIST_PATH}{slug}/"


def guide_path(slug: str) -> str:
    return f"{GUIDE_PATH}{slug}/"


def drafts() -> dict[str, dict]:
    return {record["slug"]: record for record in json.loads(DRAFTS.read_text(encoding="utf-8"))}


def guide_samples() -> dict[str, dict]:
    return {
        record["slug"]: record for record in json.loads(GUIDE_SAMPLE.read_text(encoding="utf-8"))
    }


def yesterday() -> date:
    """A reading's date can never be in the future."""
    return date.today() - timedelta(days=1)


def run_loader(context, command: str, records: list[dict], *options: str) -> str:
    """Run the app's loader on these records; its output. Fails the step if it fails."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False)
    try:
        return manage.run(context.cfg.manage, command, "--file", file.name, *options)
    finally:
        Path(file.name).unlink()


def load(context, records: list[dict], *options: str) -> None:
    run_loader(context, "load_first_aid", records, *options)


def load_guide(context, records: list[dict], *options: str) -> None:
    run_loader(context, "load_guide", records, *options)


def checked(record: dict, **changes) -> dict:
    """The record as someone compared its lines with its sources yesterday."""
    return {**record, "sources_checked_on": yesterday().isoformat(), **changes}


def without_english(record: dict) -> dict:
    return {**record, "en": {}}


def enter_vet_reading(p, cfg, base_url: str, admin_list_path: str, name: str) -> None:
    """Yesterday as the day a vet read the entry, ticked published and saved,
    in the administration, as staff do (a file never says a vet read anything)."""
    p.goto(base_url + admin_list_path)
    if p.get_by_label("Korisničko ime").count():
        admin.sign_in(p, base_url, cfg.admin_user, cfg.admin_password)
        p.goto(base_url + admin_list_path)
    ui.click_and_wait(p, p.locator("#result_list").get_by_role("link", name=name, exact=True))
    p.get_by_label(VET_DATE_LABEL, exact=True).fill(yesterday().isoformat())
    p.get_by_label("Objavljeno", exact=True).check()
    ui.click_and_wait(p, p.locator("input[name=_continue]"))
    expect(p.locator(".errornote")).to_have_count(0)
