"""behave hooks: one real browser for the run, a fresh site and fresh
browsers for every scenario, screenshots and HTML when a step fails."""

import contextlib
import json
import re
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from support import config as bdd_config  # noqa: E402
from support import (
    manage,  # noqa: E402
    reset,  # noqa: E402
    step_types,  # noqa: E402, F401 (registers the step parameter types)
)
from support.mailbox import Mailbox  # noqa: E402
from support.people import Cast  # noqa: E402

# The longest name an artifact file gets from a scenario's name.
ARTIFACT_NAME_CHARS = 80
# Timings are kept to the millisecond.
TIMING_DECIMALS = 3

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


def reset_site(context) -> None:
    """Empty the site; if that fails, stop the whole run (never go on with old data)."""
    cfg = context.cfg
    if cfg.reset_address is None:
        manage.run(cfg.manage, "reset_data")
        return
    try:
        reset.reset(cfg.reset_address)
    except reset.ResetFailed as exc:
        context.abort(reason=str(exc))
        raise


def before_scenario(context, scenario):
    context.scenario_started = time.monotonic()
    cfg = context.cfg
    context.base_url = cfg.base_url
    if "short_expiry" in scenario.effective_tags:
        context.base_url = cfg.short_expiry_url
    reset_site(context)
    context.reset_seconds = time.monotonic() - context.scenario_started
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
    return re.sub(r"[^A-Za-z0-9_-]+", "-", text).strip("-")[:ARTIFACT_NAME_CHARS]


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


def _record_timing(context, scenario) -> None:
    """Append the scenario's wall time and its steps' times to the timings file.

    The status is the steps' status; a failure in after_scenario (the
    Content-Security-Policy check) is in behave's own report only.
    """
    steps = [
        {
            "text": f"{step.keyword} {step.name}",
            "line": step.location.line,
            "status": step.status.name,
            "seconds": round(step.duration, TIMING_DECIMALS),
        }
        for step in scenario.all_steps
    ]
    record = {
        "file": scenario.location.filename,
        "line": scenario.location.line,
        "name": scenario.name,
        "status": scenario.status.name,
        "seconds": round(time.monotonic() - context.scenario_started, TIMING_DECIMALS),
        "reset_seconds": round(getattr(context, "reset_seconds", 0.0), TIMING_DECIMALS),
        "steps": steps,
    }
    bdd_config.TIMINGS.parent.mkdir(parents=True, exist_ok=True)
    with bdd_config.TIMINGS.open("a", encoding="utf-8") as out:
        out.write(json.dumps(record, ensure_ascii=False) + "\n")


def after_scenario(context, scenario):
    _record_timing(context, scenario)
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
