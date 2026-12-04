"""Run the BDD suite against the live app.

    python bdd/run.py [behave arguments...]      (what `make bdd` calls)

Local mode (default): this script builds a complete, production-like
environment, runs behave against it and tears everything down again:

1. a fresh database (BDD_DB_NAME, default pet_bdd) with PostGIS and pgvector,
   created on the server named by DATABASE_URL (or BDD_DATABASE_URL);
2. `migrate`, `createcachetable`, `collectstatic` and an admin user;
3. a local SMTP catcher (bdd/mailcatcher.py) with an HTTP API;
4. the web app under gunicorn (on Windows, where gunicorn cannot run, under
   waitress) with DJANGO_DEBUG=0, sending email over SMTP to the catcher,
   and the background worker in queue mode;
5. a second gunicorn on the same database whose reports expire after about
   26 seconds (REPORT_EXPIRY_DAYS=0.0003) and whose lost reports queue their
   reminder emails 10, 18, 19 and 20 seconds after posting instead of days
   (NUDGE_DELAYS_SECONDS), for the @short_expiry scenarios. Owners do not
   see look-alikes there (MATCHES_VISIBLE_TO_OWNERS=0, the production
   default), which the @matching scenarios use to check the switch, and
   fundraiser links and donation IBANs are off there (FUNDRAISING=0, the
   production default), which links.feature uses to check that switch, and
   the vets and shelters pages are off there (PLACES_VISIBLE=0, the
   production default), which places.feature uses the same way;
6. behave, with the addresses of all of the above in its environment.

The exit code is behave's. Logs of every process are in bdd/artifacts/logs/.

Several checkouts can run the suite at once on one machine: give each its own
BDD_DB_NAME. The four ports are free ones picked at start, unless the
variables in PORT_VARIABLES below name them.

External mode: set BDD_BASE_URL (and BDD_MAIL_URL, the HTTP API of a mail
catcher that the target instance sends to) to run the suite against an
instance that is already running, for example a staging site. Nothing is
started then. Scenarios that need to reset data or run management commands
use BDD_MANAGE (a command prefix such as "python manage.py", run with the
environment of this process); without it they are skipped. Scenarios tagged
@short_expiry need BDD_SHORT_EXPIRY_URL and are skipped without it.
"""

import os
import secrets
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import results  # bdd/results.py, next to this file

ROOT = Path(__file__).resolve().parent.parent
BDD = ROOT / "bdd"
ARTIFACTS = Path(os.environ.get("BDD_ARTIFACTS_DIR") or BDD / "artifacts")
LOGS = ARTIFACTS / "logs"
PYTHON = sys.executable
WINDOWS = os.name == "nt"

# Settings for the instance under test. Limits are small so the limit
# scenarios stay quick; the notification and alert intervals are short so
# grouped emails can be observed. Everything else uses the app's defaults.
APP_SETTINGS = {
    "DJANGO_DEBUG": "0",
    "JOBS_RUN_INLINE": "0",
    "SITE_NAME": "Repići",
    "DJANGO_SECURE_COOKIES": "0",  # plain http on 127.0.0.1
    # Required when DJANGO_DEBUG is off; plain http here. NUM_PROXIES, also
    # required, is set further down.
    "DJANGO_SSL_REDIRECT": "0",
    "DJANGO_HSTS_SECONDS": "0",
    "DJANGO_BEHIND_TLS_PROXY": "0",
    "SERVE_MEDIA": "1",  # no separate file server here; gunicorn serves photos
    "STORAGE_BACKEND": "filesystem",
    "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    "EMAIL_HOST": "127.0.0.1",
    "EMAIL_USE_TLS": "0",
    "EMAIL_HOST_USER": "",
    "EMAIL_HOST_PASSWORD": "",
    "DEFAULT_FROM_EMAIL": "noreply@bdd.example.test",
    "MESSAGE_NOTIFY_INTERVAL_SECONDS": "8",
    "CONTACT_START_IP_LIMIT": "3",
    "CONTACT_START_EMAIL_LIMIT": "2",
    "MESSAGE_RATE_LIMIT": "8",
    "POST_RATE_LIMIT": "5",
    "ALERT_MIN_INTERVAL_SECONDS": "15",
    "ALERT_SIGNUP_IP_LIMIT": "5",
    "ALERT_SIGNUP_EMAIL_LIMIT": "2",
    "FLAG_IP_LIMIT": "3",
    # One trusted proxy, as in production, so a scenario can put a person on a
    # connection of their own with X-Forwarded-For (flags.feature). Without
    # that header everybody shares 127.0.0.1, as before.
    "NUM_PROXIES": "1",
    # The cache's default lifetime for entries (Django's is 300 s). Short, so
    # a counter that relied on it would visibly vanish (limits.feature).
    "CACHE_DEFAULT_TIMEOUT": "2",
    # Admin sign-in: locked after 3 wrong passwords, for 8 seconds, so a
    # scenario can wait the lockout out (security.feature).
    "ADMIN_LOGIN_FAILURE_LIMIT": "3",
    "ADMIN_LOGIN_COOLOFF_SECONDS": "8",
    "LOG_LEVEL": "WARNING",
    # The real models (`make models`); without them matching is off and the
    # @matching scenarios fail, saying so (see models_present below).
    "MATCHING_EMBEDDER": "onnx",
    "MATCHES_VISIBLE_TO_OWNERS": "1",
    # Fundraiser links and IBANs are off by default; on here, off on the second instance.
    "FUNDRAISING": "1",
    # The vets and shelters pages are off by default too; the same pattern.
    "PLACES_VISIBLE": "1",
}
SHORT_EXPIRY_DAYS = "0.0003"  # about 26 seconds
# Reminders on the short-expiry instance: all four before the report expires,
# and the gap after the first one long enough to act on it in a scenario.
SHORT_NUDGE_DELAYS = "10,18,19,20"
# The one place for the database name and the ports. Each can be set in the
# environment, so that two checkouts never share a database or a port.
DB_NAME_VARIABLE = "BDD_DB_NAME"
DEFAULT_DB_NAME = "pet_bdd"
# What listens -> the variable that fixes its port. Unset, empty or 0 (the
# default) means any free port, picked when the suite starts.
PORT_VARIABLES = {
    "web": "BDD_WEB_PORT",
    "short_expiry_web": "BDD_SHORT_EXPIRY_PORT",
    "smtp": "BDD_SMTP_PORT",
    "mail_api": "BDD_MAIL_PORT",
    "reset": "BDD_RESET_PORT",
}
ADMIN_USER = "moderator"
ADMIN_PASSWORD = "bdd-moderator-password-42"  # noqa: S105 (local throwaway instance)


def log(msg: str) -> None:
    print(f"[bdd] {msg}", flush=True)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def port_for(listener: str) -> int:
    """The port named in the environment for this listener, else a free one."""
    variable = PORT_VARIABLES[listener]
    wanted = os.environ.get(variable, "").strip()
    if wanted in ("", "0"):
        return free_port()
    if not wanted.isdigit() or not 0 < int(wanted) < 65536:
        raise SystemExit(f"{variable} must be a port number, got {wanted!r}")
    return int(wanted)


def wait_http(url: str, timeout: float, procs: list) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for name, proc in procs:
            if proc.poll() is not None:
                raise RuntimeError(f"{name} exited early; see {LOGS}/{name}.log")
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status < 500:
                    return
        except urllib.error.HTTPError as exc:
            if exc.code < 500:
                return
        except OSError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"{url} did not answer within {timeout:.0f} s")


def wait_port(port: int, timeout: float, procs: list) -> None:
    """Wait until something accepts connections on 127.0.0.1:port."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for name, proc in procs:
            if proc.poll() is not None:
                raise RuntimeError(f"{name} exited early; see {LOGS}/{name}.log")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2):
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"Nothing listened on port {port} within {timeout:.0f} s")


def database_urls() -> tuple[str, str]:
    """(URL of the BDD database, URL of the server's maintenance database)."""
    base = os.environ.get("BDD_DATABASE_URL") or os.environ.get(
        "DATABASE_URL", "postgis://pet:pet@localhost:5432/pet"
    )
    parts = urllib.parse.urlsplit(base)
    name = os.environ.get(DB_NAME_VARIABLE, DEFAULT_DB_NAME)
    if not name.replace("_", "").isalnum():
        raise SystemExit(f"{DB_NAME_VARIABLE} must be a plain identifier, got {name!r}")
    if os.environ.get("BDD_DATABASE_URL") is None:
        parts = parts._replace(path=f"/{name}")
    bdd_url = urllib.parse.urlunsplit(parts)
    maintenance = urllib.parse.urlunsplit(parts._replace(path="/postgres", scheme="postgresql"))
    return bdd_url, maintenance


def create_database(bdd_url: str, maintenance_url: str) -> None:
    """Drop and create the BDD database with the extensions the app needs."""
    import psycopg  # the app's own driver, already installed

    name = urllib.parse.urlsplit(bdd_url).path.lstrip("/")
    with psycopg.connect(maintenance_url, autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{name}"')
    target = urllib.parse.urlunsplit(urllib.parse.urlsplit(bdd_url)._replace(scheme="postgresql"))
    with psycopg.connect(target, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    log(f"created database {name} with postgis and vector")


def app_environment() -> dict:
    """The app's environment without the parts that differ per run."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("BDD_")}
    env.update(APP_SETTINGS)
    env.update(
        {
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
            "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost",
            "PYTHONUNBUFFERED": "1",
        }
    )
    return env


def models_present(env: dict) -> bool:
    """Whether the matching model files are downloaded (`make models`)."""
    result = subprocess.run(
        [PYTHON, "manage.py", "download_models", "--check"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        log("WARNING: " + (result.stderr.strip().splitlines() or ["model files missing"])[-1])
        log("matching is switched off; the @matching scenarios will fail until `make models`")
    return result.returncode == 0


def manage(env: dict, *args: str) -> None:
    name = "manage-" + args[0]
    with open(LOGS / f"{name}.log", "a") as out:
        subprocess.run(
            [PYTHON, "manage.py", *args],
            cwd=ROOT,
            env=env,
            stdout=out,
            stderr=subprocess.STDOUT,
            check=True,
        )


def start(name: str, cmd: list[str], env: dict) -> subprocess.Popen:
    out = open(LOGS / f"{name}.log", "w")  # noqa: SIM115 (closed with the process)
    # Each process leads its own group, so stop() can end it with its children.
    group = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if WINDOWS
        else {"start_new_session": True}
    )
    return subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT, **group)


def web_server(port: int) -> list[str]:
    bind = f"127.0.0.1:{port}"
    if WINDOWS:  # gunicorn needs fork(); waitress is a WSGI server that runs here
        return [
            PYTHON,
            "-m",
            "waitress",
            f"--listen={bind}",
            "--threads=8",
            # waitress drops X-Forwarded-For unless told not to; gunicorn passes
            # it on. The scenarios need it (NUM_PROXIES above).
            "--no-clear-untrusted-proxy-headers",
            "core.wsgi:application",
        ]
    return [PYTHON, "-m", "gunicorn", "core.wsgi:application", "--workers", "2", "--bind", bind]


def stop_windows(procs: list) -> None:
    for _name, proc in procs:
        if proc.poll() is None:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False
            )
    for _name, proc in procs:
        proc.wait(timeout=10)


def stop(procs: list) -> None:
    if WINDOWS:
        stop_windows(procs)
        return
    for _name, proc in procs:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
    deadline = time.monotonic() + 10
    for _name, proc in procs:
        try:
            proc.wait(timeout=max(0.1, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()


def names_a_format(args: list[str]) -> bool:
    return any(a in ("-f", "--format") or a.startswith(("-f", "--format=")) for a in args)


def run_behave(env: dict, args: list[str]) -> int:
    """Run behave; its JSON report and the timings go to the artifacts folder."""
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    for old in (ARTIFACTS / results.BEHAVE_JSON, ARTIFACTS / results.TIMINGS):
        old.unlink(missing_ok=True)
    # behave pairs --outfile with --format in order: the JSON report goes to
    # the file, the next format (the caller's, else pretty) to the console.
    shown = [] if names_a_format(args) else ["--format=pretty"]
    cmd = [
        PYTHON,
        "-m",
        "behave",
        "--format=json",
        f"--outfile={ARTIFACTS / results.BEHAVE_JSON}",
        *shown,
        *args,
    ]
    log("running: " + shlex.join(cmd))
    code = subprocess.run(
        cmd, cwd=BDD, env={**env, "BDD_ARTIFACTS_DIR": str(ARTIFACTS)}, check=False
    ).returncode
    log(results.slowest_report(results.read_timings([ARTIFACTS / results.TIMINGS])))
    return code


def external(args: list[str]) -> int:
    env = dict(os.environ)
    if not env.get("BDD_MAIL_URL"):
        raise SystemExit("BDD_BASE_URL is set, so BDD_MAIL_URL must point at the mail catcher API")
    log(f"external mode: {env['BDD_BASE_URL']} (nothing is started)")
    return run_behave(env, args)


def local(args: list[str]) -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    for old in LOGS.glob("*.log"):
        old.unlink()
    bdd_url, maintenance_url = database_urls()
    create_database(bdd_url, maintenance_url)

    web_port, short_port, smtp_port, mail_port, reset_port = (
        port_for(name) for name in PORT_VARIABLES
    )
    base_url = f"http://127.0.0.1:{web_port}"
    short_url = f"http://127.0.0.1:{short_port}"
    mail_url = f"http://127.0.0.1:{mail_port}"
    media_root = tempfile.mkdtemp(prefix="pet-bdd-media-")

    app_env = app_environment()
    app_env.update(
        {
            "DATABASE_URL": bdd_url,
            "SITE_URL": base_url,
            "EMAIL_PORT": str(smtp_port),
            "MEDIA_ROOT": media_root,
        }
    )

    have_models = models_present(app_env)
    if not have_models:
        app_env["MATCHING_EMBEDDER"] = "off"

    log("migrate, createcachetable, collectstatic, admin user")
    manage(app_env, "migrate", "--noinput")
    manage(app_env, "createcachetable")
    manage(app_env, "collectstatic", "--noinput")
    manage(
        {
            **app_env,
            "DJANGO_SUPERUSER_USERNAME": ADMIN_USER,
            "DJANGO_SUPERUSER_PASSWORD": ADMIN_PASSWORD,
            "DJANGO_SUPERUSER_EMAIL": "moderator@bdd.example.test",
        },
        "createsuperuser",
        "--noinput",
    )

    procs = []
    try:
        procs.append(
            (
                "mailcatcher",
                start(
                    "mailcatcher",
                    [
                        PYTHON,
                        str(BDD / "mailcatcher.py"),
                        "--smtp-port",
                        str(smtp_port),
                        "--http-port",
                        str(mail_port),
                    ],
                    app_env,
                ),
            )
        )
        procs.append(("web", start("web", web_server(web_port), app_env)))
        short_env = {
            **app_env,
            "REPORT_EXPIRY_DAYS": SHORT_EXPIRY_DAYS,
            "NUDGE_DELAYS_SECONDS": SHORT_NUDGE_DELAYS,
            "MATCHES_VISIBLE_TO_OWNERS": "0",
            "FUNDRAISING": "0",
            "PLACES_VISIBLE": "0",
            "SITE_URL": short_url,
        }
        procs.append(
            (
                "web-short-expiry",
                start("web-short-expiry", web_server(short_port), short_env),
            )
        )
        procs.append(
            (
                "worker",
                start("worker", [PYTHON, "manage.py", "run_worker", "--poll", "0.3"], app_env),
            )
        )
        # Resets the data before each scenario when behave asks; one process for
        # the run instead of a new one per scenario. Both app instances share
        # the database, so one reset empties both.
        reset_helper = start(
            "reset-helper",
            [PYTHON, "manage.py", "reset_data", "--listen", str(reset_port)],
            {**app_env, "ALLOW_DATA_RESET": "1"},
        )
        procs.append(("reset-helper", reset_helper))
        wait_http(f"{mail_url}/health", 30, procs)
        wait_http(f"{base_url}/", 60, procs)
        wait_http(f"{short_url}/", 60, procs)
        wait_port(reset_port, 60, procs)
        log(f"app {base_url}, short-expiry app {short_url}, mail API {mail_url}")

        behave_env = {
            **app_env,
            # For the management commands some steps run (run_worker --once).
            "ALLOW_DATA_RESET": "1",
            "BDD_RESET_ADDRESS": f"127.0.0.1:{reset_port}",
            "BDD_BASE_URL": base_url,
            "BDD_SHORT_EXPIRY_URL": short_url,
            "BDD_MAIL_URL": mail_url,
            "BDD_MANAGE": shlex.join([PYTHON, str(ROOT / "manage.py")]),
            "BDD_ADMIN_USER": ADMIN_USER,
            "BDD_ADMIN_PASSWORD": ADMIN_PASSWORD,
            "BDD_MODELS_MISSING": "" if have_models else "1",
        }
        for key in ("BDD_BROWSER_CHANNEL", "BDD_HEADED", "BDD_SLOWMO"):
            if key in os.environ:
                behave_env[key] = os.environ[key]
        code = run_behave(behave_env, args)
        if reset_helper.poll() is not None:
            log(f"FAILED: the reset helper stopped during the run; see {LOGS}/reset-helper.log")
            code = code or 1
    finally:
        log("stopping web, worker and mail catcher")
        stop(procs)
    return code


def main() -> int:
    args = sys.argv[1:]
    started = time.monotonic()
    code = external(args) if os.environ.get("BDD_BASE_URL") else local(args)
    log(f"behave exit code: {code}, the whole run took {time.monotonic() - started:.0f} s")
    return code


if __name__ == "__main__":
    sys.exit(main())
