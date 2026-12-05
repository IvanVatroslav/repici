"""Where the app under test is, read from the environment (see bdd/run.py)."""

import os
import shlex
from dataclasses import dataclass
from pathlib import Path

BDD_DIR = Path(__file__).resolve().parent.parent
# Screenshots, timings and the tour. bdd/run.py gives each shard its own folder.
ARTIFACTS = Path(os.environ.get("BDD_ARTIFACTS_DIR") or BDD_DIR / "artifacts")
# One JSON line per finished scenario: its wall time and its steps' times.
TIMINGS = ARTIFACTS / "timings.jsonl"


@dataclass(frozen=True)
class Config:
    base_url: str
    short_expiry_url: str | None
    mail_url: str
    manage: list[str]
    # host:port of the app's reset helper (`reset_data --listen`) that
    # bdd/run.py starts; None against an outside instance, which is reset
    # with `BDD_MANAGE reset_data` instead.
    reset_address: str | None
    admin_user: str
    admin_password: str
    browser_channel: str | None
    headed: bool
    slow_mo: float
    timeout_ms: int
    models_missing: bool


def load() -> Config:
    base = os.environ.get("BDD_BASE_URL")
    mail = os.environ.get("BDD_MAIL_URL")
    manage = os.environ.get("BDD_MANAGE")
    missing = [
        name
        for name, value in (("BDD_BASE_URL", base), ("BDD_MAIL_URL", mail), ("BDD_MANAGE", manage))
        if not value
    ]
    if missing:
        raise SystemExit(
            f"Missing {', '.join(missing)}. Run the suite with `make bdd` (bdd/run.py), "
            "or set them to point at a running instance (see README)."
        )
    channel = os.environ.get("BDD_BROWSER_CHANNEL", "chrome")
    return Config(
        base_url=base.rstrip("/"),
        short_expiry_url=(os.environ.get("BDD_SHORT_EXPIRY_URL") or "").rstrip("/") or None,
        mail_url=mail.rstrip("/"),
        manage=shlex.split(manage),
        reset_address=os.environ.get("BDD_RESET_ADDRESS") or None,
        admin_user=os.environ.get("BDD_ADMIN_USER", "moderator"),
        admin_password=os.environ.get("BDD_ADMIN_PASSWORD", ""),
        # "chrome" uses the installed Google Chrome; "chromium" (or empty) uses
        # the Chromium that `playwright install chromium` downloads.
        browser_channel=None if channel in ("", "chromium") else channel,
        headed=os.environ.get("BDD_HEADED") == "1",
        slow_mo=float(os.environ.get("BDD_SLOWMO", "0") or 0),
        timeout_ms=int(os.environ.get("BDD_TIMEOUT_MS", "10000")),
        models_missing=os.environ.get("BDD_MODELS_MISSING") == "1",
    )
