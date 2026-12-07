"""Photo embeddings for look-alike matching.

This is the only module that knows which models turn a photo into a vector.
Application code calls ``get_embedder()`` and ``Embedder.embed(image,
species)``; nothing else imports onnxruntime or reads model files.

Three embedders, chosen with the ``MATCHING_EMBEDDER`` setting:

* ``onnx`` (default): detect the animal with RF-DETR Small, crop it (whole
  photo when nothing is found), embed the crop with open-noodle
  pet-recognition-base. Both are ONNX files run by onnxruntime on CPU. They
  are not in git: ``make models`` (``manage.py download_models``) downloads
  them from the pinned Hugging Face revisions in ``MODELS`` into
  ``VISION_MODELS_DIR`` and checks their SHA-256; loading checks it again.
* ``fake``: a tiny deterministic embedder (colour layout of the photo) for
  development without the weights. NOT FOR PRODUCTION: it says nothing about
  which animal is in a photo.
* ``off``: no embedding; photos are not queued for matching at all.

Sources and licences of the weights: THIRD_PARTY_NOTICES.md and
docs/DECISIONS.md ("Photo matching").
"""

import functools
import hashlib
import shutil
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from PIL import Image

DIMENSIONS = 512
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
# COCO ids in the detector's 91-class space.
COCO_CAT = 17
COCO_DOG = 18
DETECTION_MIN_SCORE = 0.4
CROP_MARGIN = 0.08  # of the box's size, on every side
# A detected box smaller than this on either side, in pixels, is not cropped to.
MIN_CROP_SIDE = 16
# The embedder's square input, in pixels.
EMBEDDER_INPUT_SIDE = 224
# The detector's input is NCHW: its height is at this index of the shape.
NCHW_HEIGHT_INDEX = 2
# An image array is height, width, channel; the models take channel, height, width.
HWC_TO_CHW = (2, 0, 1)
MAX_CHANNEL_VALUE = 255.0
# The fake embedder's grid of colour averages, and the shift that centres them on zero.
FAKE_GRID_SIDE = 8
FAKE_CENTRE = 0.5
# Model files are hashed and downloaded in pieces of this size.
CHUNK_BYTES = 1024 * 1024
DOWNLOAD_TIMEOUT_SECONDS = 60
BYTES_PER_MEGABYTE = 1e6


@dataclass(frozen=True)
class ModelFile:
    key: str
    filename: str
    url: str
    sha256: str
    size: int


# Pinned to a revision (commit) of each Hugging Face repository, so the file
# cannot change under the same name. Licences: Apache-2.0 for both (read on
# the model cards and, for RF-DETR, in the upstream repository).
MODELS = {
    "detector": ModelFile(
        key="detector",
        filename="rfdetr-small.onnx",
        url=(
            "https://huggingface.co/open-noodle/rfdetr-small/resolve/"
            "2273529e3faaf306659186df6da4333bc2a763dc/detection/model.onnx"
        ),
        sha256="31fe724f8d5dbff5d09eb4c2c44d2d4083c086c167aec54e11e694e652307f9b",
        size=114_448_791,
    ),
    "embedder": ModelFile(
        key="embedder",
        filename="pet-recognition-base.onnx",
        url=(
            "https://huggingface.co/open-noodle/pet-recognition-base/resolve/"
            "fa30eb7785ceb764d5c2840c4585fb89821be385/recognition/model.onnx"
        ),
        sha256="8691f5f6d0cebbd1602d21def63a34f7a58f78e08b3d4914cb81adcc2efd83f8",
        size=348_108_213,
    ),
}
ONNX_MODEL_NAME = "open-noodle/pet-recognition-base"
# Changes whenever the weights or the crop rules change; photos embedded with
# another version are embedded again (manage.py embed_photos).
ONNX_MODEL_VERSION = "fa30eb7+rfdetr-small-2273529+crop1"


class ModelsMissing(ImproperlyConfigured):
    """The weight files are not downloaded (or do not match their checksum)."""


def models_dir() -> Path:
    return Path(settings.VISION_MODELS_DIR)


def model_path(key: str) -> Path:
    return models_dir() / MODELS[key].filename


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def missing_models() -> list[str]:
    """File names that are absent or have the wrong size (cheap check, no hashing)."""
    missing = []
    for model in MODELS.values():
        path = models_dir() / model.filename
        if not path.is_file() or path.stat().st_size != model.size:
            missing.append(model.filename)
    return missing


def download_models(log=print) -> None:
    """Download every model file that is missing, verifying its SHA-256."""
    directory = models_dir()
    directory.mkdir(parents=True, exist_ok=True)
    for model in MODELS.values():
        target = directory / model.filename
        if target.is_file() and _sha256(target) == model.sha256:
            log(f"{model.filename}: present, checksum ok")
            continue
        partial = target.with_suffix(".part")
        megabytes = model.size / BYTES_PER_MEGABYTE
        log(f"{model.filename}: downloading {megabytes:.0f} MB from {model.url}")
        response = urllib.request.urlopen(model.url, timeout=DOWNLOAD_TIMEOUT_SECONDS)  # noqa: S310 (fixed https URL)
        with response, partial.open("wb") as out:
            shutil.copyfileobj(response, out, length=CHUNK_BYTES)
        actual = _sha256(partial)
        if actual != model.sha256:
            partial.unlink()
            raise ModelsMissing(
                f"{model.filename}: checksum {actual} does not match {model.sha256}; not saved"
            )
        partial.replace(target)
        log(f"{model.filename}: saved, checksum ok")


class Embedder:
    name: str
    version: str

    def embed(self, image: Image.Image, species: str) -> list[float]:
        """A unit-length vector of DIMENSIONS floats for the animal in ``image``."""
        raise NotImplementedError


def _unit(vector: np.ndarray) -> list[float]:
    vector = vector.astype(np.float32).reshape(-1)
    norm = float(np.linalg.norm(vector))
    if norm == 0:
        raise ValueError("zero embedding")
    return (vector / norm).tolist()


def _to_tensor(image: Image.Image, side: int) -> np.ndarray:
    """Plain square resize, scale to [0, 1], ImageNet normalisation, NCHW."""
    resized = image.convert("RGB").resize((side, side), Image.Resampling.BILINEAR)
    array = np.asarray(resized, dtype=np.float32) / MAX_CHANNEL_VALUE
    array = (array - IMAGENET_MEAN) / IMAGENET_STD
    return array.transpose(HWC_TO_CHW)[np.newaxis].astype(np.float32)


class OnnxPetEmbedder(Embedder):
    """RF-DETR Small crop, then pet-recognition-base embedding, on CPU."""

    name = ONNX_MODEL_NAME
    version = ONNX_MODEL_VERSION

    def __init__(self):
        import onnxruntime  # imported here so the app starts without it being used

        for key, model in MODELS.items():
            path = model_path(key)
            if not path.is_file():
                raise ModelsMissing(
                    f"Model file {path} is missing. Run `make models` "
                    "(manage.py download_models) or set MATCHING_EMBEDDER=off."
                )
            if _sha256(path) != model.sha256:
                raise ModelsMissing(
                    f"Model file {path} does not match its pinned SHA-256. "
                    "Delete it and run `make models` again."
                )
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = settings.VISION_THREADS
        providers = ["CPUExecutionProvider"]
        self._detector = onnxruntime.InferenceSession(
            str(model_path("detector")), options, providers=providers
        )
        self._embedder = onnxruntime.InferenceSession(
            str(model_path("embedder")), options, providers=providers
        )
        self._lock = threading.Lock()

    def detect(self, image: Image.Image, species: str) -> tuple[int, int, int, int] | None:
        """The best cat or dog box in pixels (left, top, right, bottom), or None."""
        side = self._detector.get_inputs()[0].shape[NCHW_HEIGHT_INDEX]
        boxes, logits = self._detector.run(None, {"input": _to_tensor(image, side)})
        scores = 1.0 / (1.0 + np.exp(-logits[0]))
        classes = {"cat": [COCO_CAT], "dog": [COCO_DOG]}.get(species, [COCO_CAT, COCO_DOG])
        best = scores[:, classes].max(axis=1)
        index = int(best.argmax())
        if best[index] < DETECTION_MIN_SCORE:
            return None
        cx, cy, w, h = (float(v) for v in boxes[0][index])
        w, h = w * (1 + 2 * CROP_MARGIN), h * (1 + 2 * CROP_MARGIN)
        width, height = image.size
        left = max(0, int((cx - w / 2) * width))
        top = max(0, int((cy - h / 2) * height))
        right = min(width, int((cx + w / 2) * width))
        bottom = min(height, int((cy + h / 2) * height))
        if right - left < MIN_CROP_SIDE or bottom - top < MIN_CROP_SIDE:
            return None
        return left, top, right, bottom

    def embed(self, image: Image.Image, species: str) -> list[float]:
        image = image.convert("RGB")
        with self._lock:
            box = self.detect(image, species)
            crop = image.crop(box) if box else image
            (vector,) = self._embedder.run(None, {"input": _to_tensor(crop, EMBEDDER_INPUT_SIDE)})
        return _unit(vector[0])


class FakeEmbedder(Embedder):
    """NOT FOR PRODUCTION. Deterministic stand-in when the weights are absent.

    The vector is the photo's colour layout (an 8 x 8 grid of RGB averages,
    repeated to 512 numbers), so identical photos match and plain colours
    differ. It knows nothing about animals.
    """

    name = "fake-colour-layout"
    version = "1"

    def embed(self, image: Image.Image, species: str) -> list[float]:
        small = image.convert("RGB").resize((FAKE_GRID_SIDE, FAKE_GRID_SIDE), Image.Resampling.BOX)
        values = np.asarray(small, dtype=np.float32).reshape(-1) / MAX_CHANNEL_VALUE - FAKE_CENTRE
        return _unit(np.resize(values, DIMENSIONS))


@functools.cache
def _build(kind: str) -> Embedder:
    if kind == "onnx":
        return OnnxPetEmbedder()
    if kind == "fake":
        return FakeEmbedder()
    raise ImproperlyConfigured(f"MATCHING_EMBEDDER must be onnx, fake or off, not {kind!r}")


def matching_enabled() -> bool:
    return settings.MATCHING_EMBEDDER != "off"


def get_embedder() -> Embedder:
    """The configured embedder, loaded once per process."""
    return _build(settings.MATCHING_EMBEDDER)


def current_model() -> tuple[str, str]:
    """(name, version) that stored embeddings must carry to be comparable."""
    if settings.MATCHING_EMBEDDER == "fake":
        return FakeEmbedder.name, FakeEmbedder.version
    return OnnxPetEmbedder.name, OnnxPetEmbedder.version
