"""System checks for look-alike matching settings (`manage.py check`)."""

from django.conf import settings
from django.core.checks import Error, Warning, register

from adapters import vision


@register()
def matching_settings(app_configs, **kwargs):
    problems = []
    kind = settings.MATCHING_EMBEDDER
    if kind not in ("onnx", "fake", "off"):
        problems.append(Error("MATCHING_EMBEDDER must be onnx, fake or off.", id="reports.E001"))
    if kind == "fake" and not settings.DEBUG:
        problems.append(
            Warning(
                "MATCHING_EMBEDDER=fake compares colours, not animals. Never use it in production.",
                id="reports.W001",
            )
        )
    if kind == "onnx" and vision.missing_models():
        problems.append(
            Warning(
                f"Matching model files are missing in {vision.models_dir()}: "
                f"{', '.join(vision.missing_models())}. Photos cannot be embedded until "
                "`make models` (manage.py download_models) has run, or set MATCHING_EMBEDDER=off.",
                id="reports.W002",
            )
        )
    return problems
