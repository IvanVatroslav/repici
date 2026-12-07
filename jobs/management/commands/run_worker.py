import logging
import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from jobs import queue

logger = logging.getLogger(__name__)

# How long an idle worker waits before it looks for jobs again.
POLL_SECONDS = 2.0
# A periodic task not yet run in this process counts as last run this long ago, so it is due.
NEVER_RUN = -1e9


class Command(BaseCommand):
    help = "Run the background job worker (Postgres-backed queue) and periodic tasks."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Drain due jobs, then exit.")
        parser.add_argument(
            "--poll", type=float, default=POLL_SECONDS, help="Idle poll interval (s)."
        )

    def handle(self, *args, once=False, poll=POLL_SECONDS, **options):
        self._stop = False
        signal.signal(signal.SIGTERM, self._request_stop)
        signal.signal(signal.SIGINT, self._request_stop)
        # Per process: each worker runs every periodic task when it starts and
        # then on its own clock. Every periodic task is safe to run twice at
        # the same moment (docs/ARCHITECTURE.md, "Background jobs").
        last_run: dict[str, float] = {}
        self.stdout.write("Worker started")
        while not self._stop:
            if not once:
                # Drop broken or expired DB connections between long-running loops.
                close_old_connections()
            self._run_due_periodic(last_run)
            worked = False
            while not self._stop and queue.run_once():
                worked = True
                # Also between jobs, so a backlog (thousands of photos to
                # embed) never holds up expiry, retention or the sweeps.
                self._run_due_periodic(last_run)
            if once:
                break
            if not worked:
                time.sleep(poll)
        self.stdout.write("Worker stopped")

    def _run_due_periodic(self, last_run: dict[str, float]) -> None:
        """Run each periodic task whose interval has passed, and put back stale jobs."""
        now = time.monotonic()
        for p in queue.periodic_tasks():
            if now - last_run.get(p.name, NEVER_RUN) >= p.every_seconds:
                last_run[p.name] = now
                try:
                    p.func()
                except Exception:
                    # alert_source: emailed to OPERATOR_EMAIL (operations/error_alerts.py).
                    logger.exception(
                        "Periodic task %s failed",
                        p.name,
                        extra={"alert_source": f"periodic task {p.name}"},
                    )
        queue.requeue_stale()

    def _request_stop(self, *_):
        self._stop = True
