"""Run the project's own management commands as subprocesses (setup only)."""

import os
import subprocess

# How long one manage.py command may run.
COMMAND_TIMEOUT_S = 120


def run(command: list[str], *args: str, env: dict | None = None) -> str:
    result = subprocess.run(
        [*command, *args],
        env={**os.environ, **(env or {})},
        capture_output=True,
        text=True,
        timeout=COMMAND_TIMEOUT_S,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"Management command {' '.join(args)} failed ({result.returncode}):\n"
            f"{result.stdout}\n{result.stderr}"
        )
    return result.stdout
