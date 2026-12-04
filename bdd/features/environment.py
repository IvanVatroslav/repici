"""behave hooks: one real browser for the run, a fresh site and fresh
browsers for every scenario, screenshots and HTML when a step fails."""

import contextlib
import re
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from support import config as bdd_config  # noqa: E402
from support import (
    manage,  # noqa: E402
    step_types,  # noqa: E402, F401 (registers the step parameter types)
)
from support.mailbox import Mailbox  # noqa: E402
from support.people import Cast  # noqa: E402

FAILURES = bdd_config.ARTIFACTS / "failures"


def before_all(context):
    context.config.setup_logging()
    cfg = bdd_config.load()
    context.cfg = cfg
    context.mailbox = Mailbox(cfg.mail_url)
    context.photo_dir = Path(tempfile.mkdtemp(prefix="pet-bdd-photos-"))
    context.playwright = sync_playwright().start()
    context.browser = context.playwright.chromium.launch(
        channel=cfg.browser_channel,
        headless=not cfg.headed,
        slow_mo=cfg.slow_mo,
        args=["--no-sandbox"],
    )


def before_feature(context, feature):
    if "short_expiry" in feature.tags and not context.cfg.short_expiry_url:
        feature.skip("BDD_SHORT_EXPIRY_URL is not set (an instance with a short expiry)")


def before_scenario(context, scenario):
    cfg = context.cfg
    context.base_url = cfg.base_url
    if "short_expiry" in scenario.effective_tags:
        context.base_url = cfg.short_expiry_url
    manage.run(cfg.manage, "reset_data")
    context.mailbox.clear()
    origins = [cfg.base_url] + ([cfg.short_expiry_url] if cfg.short_expiry_url else [])
    context.cast = Cast(context.browser, origins, cfg.timeout_ms)
    context.reports = {}
    context.report = None
    context.last_email = None
    context.conversations = {}
    if "matching" in scenario.effective_tags and cfg.models_missing:
        raise AssertionError(
            "The matching model files are not downloaded, so photo matching is off in the "
            "app under test. Run `make models` and then the suite again."
        )


def _safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", text).strip("-")[:80]


def after_step(context, step):
    cast = getattr(context, "cast", None)
    if cast is None:
        return
    for person in cast.people.values():
        page = person.page
        if page is None or page.is_closed():
            continue
        # A page in the middle of navigating has no content to record yet.
        with contextlib.suppress(PlaywrightError):
            person.seen.append((page.url, page.content()))
    if step.status == "failed":
        FAILURES.mkdir(parents=True, exist_ok=True)
        stem = _safe(f"{context.scenario.feature.name}-{context.scenario.name}")
        for person in cast.people.values():
            page = person.page
            if page is None or page.is_closed():
                continue
            who = _safe(person.name)
            try:
                page.screenshot(path=str(FAILURES / f"{stem}-{who}.png"), full_page=True)
                (FAILURES / f"{stem}-{who}.html").write_text(
                    f"<!-- {page.url} -->\n{page.content()}"
                )
            except Exception as exc:  # noqa: BLE001
                print(f"Could not save failure artifacts for {person.name}: {exc}")


def after_scenario(context, scenario):
    cast = getattr(context, "cast", None)
    if cast is None:
        return
    # Every scenario doubles as a check of the Content-Security-Policy: a
    # page that needed something the policy refuses fails its scenario.
    refused = {
        person.name: person.csp_violations
        for person in cast.people.values()
        if person.csp_violations
    }
    cast.close()
    assert not refused, f"A page broke the site's Content-Security-Policy: {refused}"


def after_all(context):
    browser = getattr(context, "browser", None)
    if browser is not None:
        browser.close()
    pw = getattr(context, "playwright", None)
    if pw is not None:
        pw.stop()
