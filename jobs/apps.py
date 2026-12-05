from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules
from django.utils.translation import gettext_lazy as _


class JobsConfig(AppConfig):
    name = "jobs"
    default_auto_field = "django.db.models.BigAutoField"
    verbose_name = _("Background jobs")

    def ready(self):
        # Import every installed app's tasks.py so tasks register themselves.
        autodiscover_modules("tasks")
