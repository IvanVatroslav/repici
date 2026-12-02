from django.core.management.base import BaseCommand, CommandError

from adapters import vision
from jobs.queue import enqueue
from reports import matching
from reports.models import Photo


class Command(BaseCommand):
    help = (
        "Embed photos that have no embedding from the current model (new model or "
        "version, or jobs that were lost) and rematch their reports. Queues jobs for "
        "the worker unless --now is given."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--all", action="store_true", help="Embed every photo again, not only stale ones."
        )
        parser.add_argument(
            "--now", action="store_true", help="Embed in this process instead of queueing jobs."
        )

    def handle(self, *args, **options):
        if not vision.matching_enabled():
            raise CommandError("MATCHING_EMBEDDER is off; nothing to do.")
        name, version = vision.current_model()
        photos = Photo.objects.order_by("id")
        if options["all"]:
            photos.update(embedding=None, embedded_at=None)
        else:
            photos = photos.exclude(
                embedding_model=name, embedding_model_version=version, embedded_at__isnull=False
            )
        ids = list(photos.values_list("id", flat=True))
        for photo_id in ids:
            if options["now"]:
                matching.embed_photo(photo_id)
            else:
                enqueue("reports.embed_photo", photo_id=photo_id)
        done = "Embedded" if options["now"] else "Queued"
        self.stdout.write(f"{done} {len(ids)} photo(s) with {name} {version}")
