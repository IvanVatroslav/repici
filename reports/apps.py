from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class ReportsConfig(AppConfig):
    name = "reports"
    default_auto_field = "django.db.models.BigAutoField"
    verbose_name = _("Reports")

    def ready(self):
        from django.conf import settings
        from PIL import Image

        from . import checks  # noqa: F401 (registers the matching checks)

        # Pillow warns above this many pixels and errors at twice as many;
        # reports.images turns the warning into a validation error.
        Image.MAX_IMAGE_PIXELS = settings.PHOTO_MAX_PIXELS
