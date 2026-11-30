import logging
import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from jobs import queue

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Run the background job worker (Postgres-backed queue) and periodic tasks."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Drain due jobs, then exit.")
        parser.add_argument("--poll", type=float, default=2.0, help="Idle poll interval (s).")

    def handle(self, *args, once=False, poll=2.0, **options):
        self._stop = False
        signal.signal(signal.SIGTERM, self._request_stop)
        signal.signal(signal.SIGINT, self._request_stop)
        last_run: dict[str, float] = {}
        self.stdout.write("Worker started")
        while not self._stop:
            if not once:
                # Drop broken or expired DB connections between long-running loops.
                close_old_connections()
            now = time.monotonic()
            for p in queue.periodic_tasks():
                if now - last_run.get(p.name, -1e9) >= p.every_seconds:
                    last_run[p.name] = now
                    try:
                        p.func()
                    except Exception:
                        logger.exception("Periodic task %s failed", p.name)
            queue.requeue_stale()
            worked = False
            while not self._stop and queue.run_once():
                worked = True
            if once:
                break
            if not worked:
                time.sleep(poll)
        self.stdout.write("Worker stopped")

    def _request_stop(self, *_):
        self._stop = True
