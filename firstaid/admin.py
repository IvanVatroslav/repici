"""Where staff keep the first-aid entries and a vet's reading of them (Django admin).

Publishing is refused without the date a vet read the entry: the model's
clean() runs on every save through this form, and a check constraint backs it.
"""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import FirstAidEntry


@admin.register(FirstAidEntry)
class FirstAidEntryAdmin(admin.ModelAdmin):
    list_display = (
        "name_hr",
        "slug",
        "kind",
        "animal",
        "urgency",
        "vet_read_on",
        "is_published",
        "has_english",
    )
    list_filter = ("is_published", "kind", "animal", "urgency")
    search_fields = ("slug", "name_hr", "name_en", "search_words_hr", "search_words_en")
    ordering = ("kind", "name_hr")
    fieldsets = (
        (None, {"fields": ("slug", "kind", "animal", "urgency")}),
        (
            _("Croatian"),
            {
                "fields": (
                    "name_hr",
                    "summary_hr",
                    "do_hr",
                    "dont_hr",
                    "how_fast_hr",
                    "tell_vet_hr",
                    "search_words_hr",
                )
            },
        ),
        (
            _("English"),
            {
                "fields": (
                    "name_en",
                    "summary_en",
                    "do_en",
                    "dont_en",
                    "how_fast_en",
                    "tell_vet_en",
                    "search_words_en",
                )
            },
        ),
        (
            _("Sources and review"),
            {"fields": ("sources", "editor_note", "vet_read_on", "is_published")},
        ),
    )

    @admin.display(description=_("English"), boolean=True)
    def has_english(self, obj):
        return obj.has_language("en")
