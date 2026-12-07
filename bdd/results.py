"""What a run of the BDD suite produced, read back by bdd/run.py.

Two files per run (per shard when the suite runs in shards), both in the
run's artifacts folder:

- behave.json, behave's own JSON report: every scenario with its location,
  tags and final status. The pass/fail summary comes from here.
- timings.jsonl, written by the after_scenario hook (features/environment.py):
  one line per finished scenario with its wall time (hooks and the data
  reset included) and the time of each of its steps.
"""

import json
from dataclasses import dataclass
from pathlib import Path

# How many of the slowest steps and scenarios the report lists.
SLOWEST_STEPS = 20
SLOWEST_SCENARIOS = 10

BEHAVE_JSON = "behave.json"
TIMINGS = "timings.jsonl"


@dataclass(frozen=True)
class ScenarioResult:
    location: str  # features/x.feature:12
    name: str
    status: str


def read_behave_json(path: Path) -> list[ScenarioResult]:
    """Every scenario behave reported, with its final status."""
    features = json.loads(path.read_text(encoding="utf-8"))
    return [
        ScenarioResult(element["location"], element["name"], element["status"])
        for feature in features
        for element in feature.get("elements", [])
        if element["type"] == "scenario"
    ]


def read_timings(paths: list[Path]) -> list[dict]:
    records = []
    for path in paths:
        if path.exists():
            with path.open(encoding="utf-8") as lines:
                records.extend(json.loads(line) for line in lines if line.strip())
    return records


def slowest_report(
    records: list[dict], steps: int = SLOWEST_STEPS, scenarios: int = SLOWEST_SCENARIOS
) -> str:
    """The slowest steps and scenarios, as lines to print."""
    every_step = [
        (step["seconds"], f"{record['file']}:{step['line']}", step["text"])
        for record in records
        for step in record["steps"]
    ]
    every_step.sort(reverse=True)
    by_scenario = sorted(
        ((r["seconds"], f"{r['file']}:{r['line']}", r["name"]) for r in records), reverse=True
    )
    total = sum(r["seconds"] for r in records)
    resets = sum(r["reset_seconds"] for r in records)
    lines = [
        f"{len(records)} scenarios timed, {total:.0f} s in scenarios "
        f"({resets:.0f} s of it resetting the data before each one)",
        f"The {steps} slowest steps:",
    ]
    lines += [f"  {s:7.2f} s  {where}  {text}" for s, where, text in every_step[:steps]]
    lines.append(f"The {scenarios} slowest scenarios (hooks and the reset included):")
    lines += [f"  {s:7.2f} s  {where}  {name}" for s, where, name in by_scenario[:scenarios]]
    return "\n".join(lines)
