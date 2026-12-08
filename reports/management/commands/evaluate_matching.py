"""Measure how well the embedder finds the same animal: Recall@1, @5 and @10.

The folder holds one subfolder per animal, each with two or more photos of
that animal, ideally taken on different days (the hard, realistic case):

    evaluation/
        mrvica/  2026-03-01.jpg  2026-05-12.jpg  ...
        rex/     a.jpg  b.heic  ...

Every photo is used once as the question; the answer is the list of the
other animals ranked by their most similar photo. Recall@k is the share of
questions whose own animal is among the first k. Nothing is stored; the
database is not used. Photos are prepared like uploads (orientation,
size), so the numbers describe what the site would do.
"""

import itertools
import statistics
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageOps

from adapters import vision
from reports import images  # noqa: F401 (registers the HEIC opener)

SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
# Photos are compared two at a time; an animal needs two photos to be a
# question, and the test needs two animals.
PAIR = 2
MIN_PHOTOS_PER_ANIMAL = 2
MIN_ANIMALS = 2
# Recall is reported for the right animal among the first 1, 5 and 10.
RECALL_RANKS = (1, 5, 10)
LOW_PERCENTILE = 0.05
HIGH_PERCENTILE = 0.95


def _load(path: Path) -> Image.Image:
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    side = settings.PHOTO_STORED_MAX_SIDE
    img.thumbnail((side, side), Image.Resampling.LANCZOS)
    return img


def _percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


class Command(BaseCommand):
    help = "Print Recall@1/5/10 of the matching embedder on a folder of animals (see docstring)."

    def add_arguments(self, parser):
        parser.add_argument("folder", type=Path)
        parser.add_argument(
            "--species",
            choices=["cat", "dog", "other"],
            default="other",
            help="What the detector looks for (other: cats and dogs). Default: other.",
        )

    def handle(self, *args, folder: Path, species: str, **options):
        if not folder.is_dir():
            raise CommandError(f"{folder} is not a folder")
        if not vision.matching_enabled():
            raise CommandError("MATCHING_EMBEDDER is off")
        embedder = vision.get_embedder()
        animals: dict[str, list] = {}
        detected = total = 0
        for sub in sorted(p for p in folder.iterdir() if p.is_dir()):
            files = sorted(p for p in sub.iterdir() if p.suffix.lower() in SUFFIXES)
            vectors = []
            for path in files:
                img = _load(path)
                if hasattr(embedder, "detect"):
                    detected += embedder.detect(img, species) is not None
                total += 1
                vectors.append(embedder.embed(img, species))
            if vectors:
                animals[sub.name] = vectors
        usable = [name for name, vecs in animals.items() if len(vecs) >= MIN_PHOTOS_PER_ANIMAL]
        if len(animals) < MIN_ANIMALS or not usable:
            raise CommandError("Need at least two animals, and some with two or more photos")

        def similarity(a, b):
            return sum(x * y for x, y in zip(a, b, strict=True))

        ranks = []
        for name in usable:
            for i, question in enumerate(animals[name]):
                best = {}
                for other, vecs in animals.items():
                    pool = [v for j, v in enumerate(vecs) if not (other == name and j == i)]
                    if pool:
                        best[other] = max(similarity(question, v) for v in pool)
                ordered = sorted(best, key=best.get, reverse=True)
                ranks.append(ordered.index(name) + 1)

        same, different = [], []
        names = list(animals)
        for name in names:
            same += [similarity(a, b) for a, b in itertools.combinations(animals[name], PAIR)]
        for x, y in itertools.combinations(names, PAIR):
            different += [similarity(a, b) for a in animals[x] for b in animals[y]]

        model, version = vision.current_model()
        out = self.stdout.write
        out(f"Model: {model} {version}")
        out(f"Animals: {len(animals)} ({len(usable)} with 2+ photos), photos: {total}")
        if total and hasattr(embedder, "detect"):
            out(f"Animal detected (else whole photo): {detected}/{total}")
        for k in RECALL_RANKS:
            recall = sum(1 for r in ranks if r <= k) / len(ranks)
            out(f"Recall@{k}: {recall:.3f}  ({len(ranks)} questions)")
        threshold = settings.MATCH_MIN_VISUAL
        low = _percentile(same, LOW_PERCENTILE)
        out(
            f"Same animal, photo pairs: min {min(same):.3f}, "
            f"5th percentile {low:.3f}, median {statistics.median(same):.3f}"
        )
        if different:
            high = _percentile(different, HIGH_PERCENTILE)
            out(
                f"Different animals, photo pairs: median {statistics.median(different):.3f}, "
                f"95th percentile {high:.3f}, max {max(different):.3f}"
            )
        kept = sum(1 for s in same if s >= threshold) / len(same)
        out(f"Same-animal pairs at or above MATCH_MIN_VISUAL={threshold}: {kept:.1%}")
