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
   production default), which places.feature uses the same way, and so is
   the support page (no DONATION_* set), which about.feature uses, and the
   first-aid section (FIRST_AID_VISIBLE=0), which firstaid.feature uses;
6. the reset helper (`manage.py reset_data --listen`), which empties the
   site whenever behave asks before a scenario;
7. behave, with the addresses of all of the above in its environment.

The exit code is behave's. If one of the processes above exits while behave
runs (a worker that crashed), the run stops at once with one line naming it
and exits 1. Logs of every process are in bdd/artifacts/logs/,
behave's JSON report and the timings in bdd/artifacts/ (bdd/results.py).

Shards: unless the arguments name feature files or scenarios, the suite runs
in BDD_SHARDS (default 4) such environments at once, each this script run
again with a share of the feature files, database BDD_DB_NAME_<n> and the
folder bdd/artifacts/shard-<n>/ (bdd/shards.py). BDD_SHARDS=1 is one
environment, as above.

Several checkouts can run the suite at once on one machine: give each its own
BDD_DB_NAME. The five ports are free ones picked at start, unless the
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
import re
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from http import HTTPStatus
from pathlib import Path

import results  # bdd/results.py and bdd/shards.py, next to this file
import shards

MAX_PORT = 65535
# How long one probe of a starting server may take, and how often it is probed.
PROBE_TIMEOUT_S = 2
PROBE_POLL_S = 0.2
SECRET_KEY_BYTES = 50
# How long a stopped process may take to exit, and the shortest wait for one.
STOP_TIMEOUT_S = 10
STOP_WAIT_MIN_S = 0.1
# How long the mail catcher and each app may take to start.
MAIL_START_S = 30
APP_START_S = 60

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
    # Required when DJANGO_DEBUG is off; plainly not a real mailbox.
    "CONTACT_EMAIL": "kontakt@bdd.example.test",
    # The moderator's address in bdd/support/people.py. The interval is short
    # so a scenario sees grouping and a decision taken before it ends.
    "OPERATOR_EMAIL": "operater@bdd.example.test",
    "OPERATOR_EMAIL_INTERVAL_SECONDS": "20",
    "MESSAGE_NOTIFY_INTERVAL_SECONDS": "8",
    "CONTACT_START_IP_LIMIT": "3",
    "CONTACT_START_EMAIL_LIMIT": "2",
    # Below the limit per connection, so limits.feature can tell them apart.
    "CONTACT_START_REPORT_LIMIT": "2",
    "MESSAGE_RATE_LIMIT": "8",
    "POST_RATE_LIMIT": "5",
    "ALERT_MIN_INTERVAL_SECONDS": "15",
    "ALERT_SIGNUP_IP_LIMIT": "5",
    "ALERT_SIGNUP_EMAIL_LIMIT": "2",
    "FLAG_IP_LIMIT": "3",
    # Small, so one scenario reaches the ceiling (flags.feature).
    "FLAG_HOLDS_PER_HOUR": "2",
    "UPLOAD_POST_RATE_LIMIT": "12",
    # One trusted proxy, as in production: every browser sends X-Forwarded-For
    # (bdd/support/connections.py), everybody with the same address unless a
    # scenario puts a person on a connection of their own. A request without
    # it is refused where its address is needed (security.feature).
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
    # The first-aid section too (firstaid.feature).
    "FIRST_AID_VISIBLE": "1",
    # The support page (/podrzi/) is hidden unless these are set; set here
    # with made-up values (a bank code no Lithuanian bank has), unset on the
    # second instance (about.feature).
    "DONATION_URL": "https://example.org/repici/doniraj",
    "DONATION_IBAN": "LT529999900000004242",
    "DONATION_RECIPIENT": "Ivo Izmišljeni",
    # The count of pets home shows from 5 by default; 2 here, so a scenario
    # can reach it and stay under it (discovery.feature).
    "HOME_COUNT_SHOWN_FROM": "2",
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
SHARDS_VARIABLE = "BDD_SHARDS"  # environments at once, bdd/shards.py
DEFAULT_SHARDS = 4
SHARD_PORT_STEP = 10  # shard n's fixed ports are shard 1's plus 10 * (n - 1)
# Set for the shards of a sharded run only.
STATIC_COLLECTED_VARIABLE = "BDD_STATIC_COLLECTED"
WITHOUT_MODELS_VARIABLE = "BDD_SHARD_WITHOUT_MODELS"
DURATIONS_FILE = "scenario-seconds.json"  # kept across runs, to split evenly
CONNECTIONS_PER_SHARD = 10  # one shard held at most 4 (README), with room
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
    if not wanted.isdigit() or not 0 < int(wanted) <= MAX_PORT:
        raise SystemExit(f"{variable} must be a port number, got {wanted!r}")
    return int(wanted)


def wait_http(url: str, timeout: float, procs: list) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for name, proc in procs:
            if proc.poll() is not None:
                raise RuntimeError(f"{name} exited early; see {LOGS}/{name}.log")
        try:
            with urllib.request.urlopen(url, timeout=PROBE_TIMEOUT_S) as response:
                if response.status < HTTPStatus.INTERNAL_SERVER_ERROR:
                    return
        except urllib.error.HTTPError as exc:
            if exc.code < HTTPStatus.INTERNAL_SERVER_ERROR:
                return
        except OSError:
            pass
        time.sleep(PROBE_POLL_S)
    raise RuntimeError(f"{url} did not answer within {timeout:.0f} s")


def wait_port(port: int, timeout: float, procs: list) -> None:
    """Wait until something accepts connections on 127.0.0.1:port."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for name, proc in procs:
            if proc.poll() is not None:
                raise RuntimeError(f"{name} exited early; see {LOGS}/{name}.log")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=PROBE_TIMEOUT_S):
                return
        except OSError:
            time.sleep(PROBE_POLL_S)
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
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(SECRET_KEY_BYTES),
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
    return subprocess.Popen(
        cmd, cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT, **shards.NEW_PROCESS_GROUP
    )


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
            shards.kill_tree_windows(proc.pid)
    for _name, proc in procs:
        proc.wait(timeout=STOP_TIMEOUT_S)


def stop(procs: list) -> None:
    if WINDOWS:
        stop_windows(procs)
        return
    for _name, proc in procs:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
    deadline = time.monotonic() + STOP_TIMEOUT_S
    for _name, proc in procs:
        try:
            proc.wait(timeout=max(STOP_WAIT_MIN_S, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()


def names_a_format(args: list[str]) -> bool:
    return any(a in ("-f", "--format") or a.startswith(("-f", "--format=")) for a in args)


def wait_for_behave(behave: subprocess.Popen, watched: list) -> int:
    """behave's exit code; if a watched process exits first, say which, stop behave, 1."""
    while behave.poll() is None:
        for name, proc in watched:
            if proc.poll() is not None:
                log(
                    f"FAILED: the {name} process exited (code {proc.returncode}) during the "
                    f"run; stopping behave; see {LOGS}/{name}.log"
                )
                if WINDOWS:
                    shards.kill_tree_windows(behave.pid)
                else:
                    behave.terminate()
                behave.wait()
                return 1
        time.sleep(1)
    return behave.returncode


def run_behave(env: dict, args: list[str], watched: list = ()) -> int:
    """Run behave; its JSON report and the timings go to the artifacts folder.
    A process in ``watched`` that exits stops the run at once (wait_for_behave)."""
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
    with subprocess.Popen(cmd, cwd=BDD, env={**env, "BDD_ARTIFACTS_DIR": str(ARTIFACTS)}) as behave:
        code = wait_for_behave(behave, list(watched))
    records = results.read_timings([ARTIFACTS / results.TIMINGS])
    log(results.slowest_report(records))
    durations = ARTIFACTS / DURATIONS_FILE
    shards.save_durations(durations, shards.read_durations(durations), records)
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
    # Message photos: a folder of its own for this run, outside MEDIA_ROOT,
    # as in production (adapters/storage.py).
    private_media_root = tempfile.mkdtemp(prefix="pet-bdd-private-")

    app_env = app_environment()
    app_env.update(
        {
            "DATABASE_URL": bdd_url,
            "SITE_URL": base_url,
            "EMAIL_PORT": str(smtp_port),
            "MEDIA_ROOT": media_root,
            "PRIVATE_MEDIA_ROOT": private_media_root,
        }
    )

    if os.environ.get(WITHOUT_MODELS_VARIABLE) == "1":
        log("no @matching scenario runs in this shard, so matching is off here")
        have_models = False
    else:
        have_models = models_present(app_env)
    if not have_models:
        app_env["MATCHING_EMBEDDER"] = "off"

    log("migrate, createcachetable, collectstatic, admin user")
    manage(app_env, "migrate", "--noinput")
    manage(app_env, "createcachetable")
    if os.environ.get(STATIC_COLLECTED_VARIABLE) != "1":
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
            "FIRST_AID_VISIBLE": "0",
            "DONATION_URL": "",
            "DONATION_IBAN": "",
            "DONATION_RECIPIENT": "",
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
        wait_http(f"{mail_url}/health", MAIL_START_S, procs)
        wait_http(f"{base_url}/", APP_START_S, procs)
        wait_http(f"{short_url}/", APP_START_S, procs)
        wait_port(reset_port, APP_START_S, procs)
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
        code = run_behave(behave_env, args, procs)
        if reset_helper.poll() is not None:
            log(f"FAILED: the reset helper stopped during the run; see {LOGS}/reset-helper.log")
            code = code or 1
    finally:
        log("stopping web, worker and mail catcher")
        stop(procs)
    return code


def shard_count() -> int:
    wanted = os.environ.get(SHARDS_VARIABLE, "").strip() or str(DEFAULT_SHARDS)
    if not wanted.isdigit() or int(wanted) < 1:
        raise SystemExit(f"{SHARDS_VARIABLE} must be a whole number of 1 or more, got {wanted!r}")
    return int(wanted)


def names_paths(args: list[str]) -> bool:
    """Whether the arguments name feature files or scenarios (then one environment runs them)."""
    return any(
        not arg.startswith("-") and (BDD / re.sub(r":\d+$", "", arg)).exists() for arg in args
    )


def shard_environment(shard: shards.Shard) -> dict:
    """The environment of one shard's bdd/run.py: a database, ports and folders of its own."""
    env = {
        **os.environ,
        SHARDS_VARIABLE: "1",
        DB_NAME_VARIABLE: f"{os.environ.get(DB_NAME_VARIABLE, DEFAULT_DB_NAME)}_{shard.number}",
        "BDD_ARTIFACTS_DIR": str(shard.folder),
        STATIC_COLLECTED_VARIABLE: "1",
        # A connection per request, not one kept per server thread: four shards
        # of two servers with 8 threads each would otherwise hold over 70.
        "DATABASE_CONN_MAX_AGE": "0",
    }
    if os.environ.get("BDD_DATABASE_URL"):
        parts = urllib.parse.urlsplit(os.environ["BDD_DATABASE_URL"])
        env["BDD_DATABASE_URL"] = urllib.parse.urlunsplit(
            parts._replace(path=f"{parts.path}_{shard.number}")
        )
    for variable in PORT_VARIABLES.values():
        wanted = os.environ.get(variable, "").strip()
        if wanted not in ("", "0"):
            if not wanted.isdigit():
                raise SystemExit(f"{variable} must be a port number, got {wanted!r}")
            env[variable] = str(int(wanted) + SHARD_PORT_STEP * (shard.number - 1))
    if not shard.uses_models:
        env[WITHOUT_MODELS_VARIABLE] = "1"
    return env


def check_connections(count: int) -> None:
    """Refuse to start shards the database server has no room for, rather
    than fail half way with "too many clients"."""
    import psycopg  # the app's own driver, already installed

    _bdd_url, maintenance_url = database_urls()
    with psycopg.connect(maintenance_url, autocommit=True) as conn:
        limit = int(conn.execute("SHOW max_connections").fetchone()[0])
        reserved = int(conn.execute("SHOW superuser_reserved_connections").fetchone()[0])
        in_use = conn.execute("SELECT count(*) FROM pg_stat_activity").fetchone()[0]
    needed = count * CONNECTIONS_PER_SHARD
    if needed > limit - reserved:
        fits = max(1, (limit - reserved) // CONNECTIONS_PER_SHARD)
        raise SystemExit(
            f"{count} shards need up to {needed} database connections, but the server allows "
            f"{limit - reserved} (max_connections {limit}). Raise max_connections (README, "
            f"'BDD scenarios') or set {SHARDS_VARIABLE} to {fits}."
        )
    if needed > limit - reserved - in_use:
        raise SystemExit(
            f"{count} shards need up to {needed} database connections, but only "
            f"{limit - reserved - in_use} of the server's {limit} are free now ({in_use} in use). "
            f"Wait for other runs to end or set {SHARDS_VARIABLE} lower."
        )
    log(f"database connections: up to {needed} needed, {limit - reserved - in_use} free")


def sharded(args: list[str], count: int) -> int:
    """Run the selected scenarios in up to ``count`` separate environments at once."""
    started = time.monotonic()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    for old in ARTIFACTS.glob("shard-*"):
        shutil.rmtree(old)
    by_file, left_out = shards.plan_scenarios(PYTHON, BDD, args, ARTIFACTS / "plan.json")
    if not by_file:
        raise SystemExit(f"behave selects no scenario with the arguments {args}")
    known = shards.read_durations(ARTIFACTS / DURATIONS_FILE)
    plan = [
        shards.Shard(
            number=number,
            features=group["features"],
            planned_seconds=group["seconds"],
            scenarios=group["scenarios"],
            uses_models=group["uses_models"],
            folder=ARTIFACTS / f"shard-{number}",
        )
        for number, group in enumerate(shards.deal(by_file, known, count), start=1)
    ]
    check_connections(len(plan))
    LOGS.mkdir(parents=True, exist_ok=True)
    log("collectstatic, once for every shard")
    # The settings refuse to load with DJANGO_DEBUG=0 and no folder for
    # message photos; collectstatic never writes one.
    static_env = {**app_environment(), "PRIVATE_MEDIA_ROOT": tempfile.mkdtemp(prefix="pet-bdd-")}
    manage(static_env, "collectstatic", "--noinput")
    for shard in plan:
        models = ", the model files loaded" if shard.uses_models else ""
        log(
            f"shard {shard.number}: {shard.scenarios} scenarios, about "
            f"{shard.planned_seconds:.0f} s{models}: {' '.join(shard.features)}"
        )
    commands = {s.number: [PYTHON, str(BDD / "run.py"), *args, *s.features] for s in plan}
    envs = {s.number: shard_environment(s) for s in plan}
    crashed = shards.run_all(plan, commands, envs, ROOT, log)
    records = results.read_timings([s.folder / results.TIMINGS for s in plan])
    log(results.slowest_report(records))
    shards.save_durations(ARTIFACTS / DURATIONS_FILE, known, records)
    text, passed = shards.summary(plan, crashed, left_out, started)
    log(text)
    return 0 if passed else 1


def describe_checkout() -> str:
    """Which tree this run tests, so a log always says what was tested."""

    def git(*args: str) -> str:
        done = subprocess.run(
            ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=False
        )
        return done.stdout.strip() if done.returncode == 0 else ""

    commit = git("rev-parse", "--short", "HEAD")
    if not commit:
        return f"testing {ROOT} (not a git checkout)"
    changed = git("status", "--porcelain", "--untracked-files=no").splitlines()
    state = f"{len(changed)} tracked file(s) modified" if changed else "no tracked file modified"
    return f"testing {ROOT} at {commit} ({git('branch', '--show-current') or 'detached'}), {state}"


def main() -> int:
    args = sys.argv[1:]
    started = time.monotonic()
    log(describe_checkout())
    shards.install_sigterm_exit()
    if os.environ.get("BDD_BASE_URL"):
        code = external(args)
    elif shard_count() > 1 and not names_paths(args):
        return sharded(args, shard_count())
    else:
        code = local(args)
    log(f"behave exit code: {code}, the whole run took {time.monotonic() - started:.0f} s")
    return code


if __name__ == "__main__":
    sys.exit(main())
