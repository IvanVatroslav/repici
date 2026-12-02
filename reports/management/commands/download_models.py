from django.core.management.base import BaseCommand, CommandError

from adapters import vision


class Command(BaseCommand):
    help = (
        "Download the matching models (RF-DETR Small, pet-recognition-base) into "
        "VISION_MODELS_DIR from their pinned sources and verify their SHA-256 (`make models`)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--check",
            action="store_true",
            help="Download nothing; fail if a model file is missing or has the wrong size.",
        )

    def handle(self, *args, check: bool = False, **options):
        if check:
            missing = vision.missing_models()
            if missing:
                raise CommandError(
                    f"Missing in {vision.models_dir()}: {', '.join(missing)}. Run `make models`."
                )
            self.stdout.write(f"All model files are in {vision.models_dir()}")
            return
        vision.download_models(log=self.stdout.write)
        self.stdout.write(self.style.SUCCESS(f"Models are in {vision.models_dir()}"))
