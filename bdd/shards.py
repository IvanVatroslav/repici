"""Running the BDD suite in shards: several complete, separate environments
at once, each running a share of the feature files (bdd/run.py, BDD_SHARDS).

Planning: behave's dry run lists the scenarios the arguments select; each
feature file weighs the seconds its scenarios took in earlier runs
(DURATIONS, kept across runs), and the files are dealt out, heaviest first,
to the shard with the least work so far. Files with @matching scenarios all
go to the first shard, the only one whose worker loads the model files.

Running: each shard is `bdd/run.py` with its own database, ports, mail
catcher, media folder and artifacts folder, started in a process group of
its own. Ctrl-C, or a shard that ends without behave's report, stops every
shard by the process IDs started here (with their process trees).
"""

import json
import os
import re
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import results

# How long a shard may take to exit once told to stop.
SHARD_STOP_TIMEOUT_S = 60
# The exit code a shell reports for a process ended by SIGTERM (128 + 15).
SIGTERM_EXIT_CODE = 143

WINDOWS = os.name == "nt"
# Seconds a scenario never timed before is assumed to take.
UNKNOWN_SCENARIO_SECONDS = 8.0
PROGRESS_EVERY_SECONDS = 15
MODELS_TAG = "matching"
# Popen options that make the new process lead a process group of its own,
# so it can be stopped with every process it starts.
NEW_PROCESS_GROUP = (
    {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    if WINDOWS
    else {"start_new_session": True}
)


@dataclass
class Shard:
    number: int
    features: list[str]
    planned_seconds: float
    scenarios: int
    uses_models: bool
    folder: Path
    process: subprocess.Popen | None = None
    log_file: object = None
    started: float = 0.0
    finished: float | None = None
    exit_code: int | None = None
    outcome: list = field(default_factory=list)


def plan_scenarios(
    python: str, bdd_dir: Path, args: list[str], out: Path
) -> tuple[dict[str, list], int]:
    """(feature file -> [(scenario name, tags)] of the scenarios these
    arguments run, how many scenarios they leave out by their tags)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        python,
        "-m",
        "behave",
        "--dry-run",
        "--format=json",
        f"--outfile={out}",
        "--format=null",
        *args,
    ]
    out.unlink(missing_ok=True)
    dry_run = subprocess.run(
        cmd, cwd=bdd_dir, capture_output=True, text=True, encoding="utf-8", check=False
    )
    if not out.exists():
        raise SystemExit(f"behave's dry run did not list the scenarios: {' '.join(cmd)}")
    # behave's JSON leaves out what the tags leave out; its summary counts them.
    counted = re.search(r"^\d+ scenarios? passed, .*?(\d+) skipped", dry_run.stdout, re.M)
    if counted is None:
        raise SystemExit(f"behave's dry run printed no summary:\n{dry_run.stdout}")
    by_file: dict[str, list] = {}
    for feature in json.loads(out.read_text(encoding="utf-8")):
        file = feature["location"].rsplit(":", 1)[0]
        for element in feature.get("elements", []):
            if element["type"] == "scenario" and element["status"] != "skipped":
                tags = set(feature.get("tags", [])) | set(element.get("tags", []))
                by_file.setdefault(file, []).append((element["name"], tags))
    return by_file, int(counted.group(1))


def read_durations(path: Path) -> dict[str, float]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_durations(path: Path, known: dict[str, float], records: list[dict]) -> None:
    """Remember each scenario's latest time, keyed by file and name."""
    merged = {**known, **{f"{r['file']}::{r['name']}": r["seconds"] for r in records}}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(merged, ensure_ascii=False, indent=0, sort_keys=True), "utf-8")


def deal(by_file: dict[str, list], durations: dict[str, float], count: int) -> list[dict]:
    """Split the feature files into at most ``count`` groups of about equal time."""

    def seconds(file: str) -> float:
        return sum(
            durations.get(f"{file}::{name}", UNKNOWN_SCENARIO_SECONDS) for name, _ in by_file[file]
        )

    groups = [
        {"features": [], "seconds": 0.0, "scenarios": 0, "uses_models": False} for _ in range(count)
    ]
    with_models = [f for f in by_file if any(MODELS_TAG in tags for _, tags in by_file[f])]
    rest = sorted((f for f in by_file if f not in with_models), key=seconds, reverse=True)
    for file in [*with_models, *rest]:
        group = groups[0] if file in with_models else min(groups, key=lambda g: g["seconds"])
        group["features"].append(file)
        group["seconds"] += seconds(file)
        group["scenarios"] += len(by_file[file])
        group["uses_models"] |= file in with_models
    return [g for g in groups if g["features"]]


def kill_tree_windows(pid: int) -> None:
    """End a process and every process it started, on Windows."""
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, check=False)


def _kill(shard: Shard) -> None:
    """Stop a shard's run.py and every process it started (its process tree)."""
    proc = shard.process
    if proc is None or proc.poll() is not None:
        return
    if WINDOWS:
        kill_tree_windows(proc.pid)
    else:
        # run.py turns SIGTERM into a normal exit, which stops its processes.
        os.killpg(proc.pid, signal.SIGTERM)
    try:
        proc.wait(timeout=SHARD_STOP_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def _start(shard: Shard, command: list[str], env: dict, cwd: Path) -> None:
    shard.folder.mkdir(parents=True, exist_ok=True)
    shard.log_file = open(shard.folder / "run.log", "w", encoding="utf-8")  # noqa: SIM115
    shard.started = time.monotonic()
    shard.process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdout=shard.log_file,
        stderr=subprocess.STDOUT,
        **NEW_PROCESS_GROUP,
    )


def _progress_line(shards: list[Shard], started: float) -> str:
    parts = []
    for shard in shards:
        records = results.read_timings([shard.folder / results.TIMINGS])
        failed = sum(1 for r in records if r["status"] not in ("passed", "skipped"))
        state = "" if shard.finished is None else " done"
        note = f" ({failed} failed)" if failed else ""
        parts.append(f"shard {shard.number}: {len(records)}/{shard.scenarios}{note}{state}")
    return f"{time.monotonic() - started:5.0f} s  " + "  ".join(parts)


def _finished_with_report(shard: Shard) -> bool:
    report = shard.folder / results.BEHAVE_JSON
    if not report.exists():
        return False
    try:
        shard.outcome = results.read_behave_json(report)
    except json.JSONDecodeError:
        return False
    return True


def run_all(shards: list[Shard], commands: dict, envs: dict, cwd: Path, log) -> list[Shard]:
    """Start every shard, report progress, stop them all if one crashes or on Ctrl-C.

    Returns the shards that crashed (ended without behave's report).
    """
    started = time.monotonic()
    crashed: list[Shard] = []
    try:
        for shard in shards:
            _start(shard, commands[shard.number], envs[shard.number], cwd)
        last_line, last_print = "", 0.0
        while any(s.finished is None for s in shards):
            time.sleep(1)
            for shard in shards:
                if shard.finished is None and shard.process.poll() is not None:
                    shard.finished = time.monotonic()
                    shard.exit_code = shard.process.returncode
                    shard.log_file.close()
                    if not _finished_with_report(shard):
                        crashed.append(shard)
            if crashed:
                names = ", ".join(f"shard {s.number}" for s in crashed)
                log(f"FAILED: {names} ended without behave's report; stopping every shard")
                break
            line = _progress_line(shards, started)
            if line != last_line and time.monotonic() - last_print >= PROGRESS_EVERY_SECONDS:
                log(line)
                last_line, last_print = line, time.monotonic()
    except KeyboardInterrupt:
        log("interrupted: stopping every shard and the processes it started")
        raise
    finally:
        for shard in shards:
            _kill(shard)
            if shard.log_file is not None and not shard.log_file.closed:
                shard.log_file.close()
    return crashed


def _failure_lines(shard: Shard) -> list[str]:
    """The lines where the shard's run.py said why it failed (a process that exited)."""
    log_path = shard.folder / "run.log"
    if not log_path.exists():
        return []
    text = log_path.read_text(encoding="utf-8", errors="replace")
    return [line for line in text.splitlines() if line.startswith("[bdd] FAILED:")]


def summary(
    shards: list[Shard], crashed: list[Shard], left_out: int, started: float
) -> tuple[str, bool]:
    """The combined summary, and whether the whole run passed. ``left_out``
    are the scenarios the tags leave out, which behave counts as skipped."""
    counts: dict[str, int] = {}
    failing = []
    lines = []
    for shard in shards:
        took = (shard.finished or time.monotonic()) - shard.started
        for result in shard.outcome:
            counts[result.status] = counts.get(result.status, 0) + 1
            if result.status not in ("passed", "skipped"):
                failing.append(f"  {result.location}  {result.name}  ({result.status})")
        state = f"exit code {shard.exit_code}"
        if shard in crashed:
            state = "crashed"
        elif shard.exit_code is None:
            state = "stopped before it finished"
        lines.append(
            f"shard {shard.number}: {len(shard.outcome)} scenarios, {took:.0f} s, {state}, "
            f"log {shard.folder / 'run.log'}"
        )
    passed = counts.get("passed", 0)
    other = sum(counts.values()) - passed - counts.get("skipped", 0)
    skipped = counts.get("skipped", 0) + left_out
    ok = not crashed and not failing and all(s.exit_code == 0 for s in shards)
    lines.append(
        f"{passed} scenarios passed, {other} failed, {skipped} skipped, "
        f"in {time.monotonic() - started:.0f} s ({len(shards)} shards)"
    )
    if failing:
        lines.append("Failing scenarios:")
        lines += failing
    for shard in crashed:
        lines.append(f"shard {shard.number} did not finish; see {shard.folder / 'run.log'}")
        lines += [f"  {line}" for line in _failure_lines(shard)]
    lines.append("PASSED" if ok else "FAILED")
    return "\n".join(lines), ok


def install_sigterm_exit() -> None:
    """Make SIGTERM a normal exit (finally blocks run), so a stopped shard
    stops its own processes. Windows stops shards by process tree instead."""
    if not WINDOWS:
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(SIGTERM_EXIT_CODE))
