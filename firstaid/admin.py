"""Where staff keep the first-aid entries, the food guide and how each was checked (Django admin).

Publishing is refused without the sources and either the date a vet read
the entry or the date its lines were compared with its sources: the
model's clean() runs on every save through these forms, and a check
constraint backs it. Any save here clears ``loaded_from_file``, so the
loader's --replace-drafts never overwrites what someone edited.
"""

from django.contrib import admin
from django.utils.html import format_html_join
from django.utils.translation import gettext_lazy as _

from .models import FirstAidEntry, GuideEntry

REVIEW_FIELDS = (
    "sources",
    "editor_note",
    "vet_read_on",
    "sources_checked_on",
    "is_published",
    "loaded_from_file",
    "claims_list",
)


class CuratedTextAdmin(admin.ModelAdmin):
    readonly_fields = ("loaded_from_file", "claims_list")

    def save_model(self, request, obj, form, change):
        obj.loaded_from_file = False
        super().save_model(request, obj, form, change)

    @admin.display(description=_("English"), boolean=True)
    def has_english(self, obj):
        return obj.has_language("en")

    @admin.display(description=_("claims for checking"))
    def claims_list(self, obj):
        """Each claim on its own line: the field, the line and the page it rests on.
        No words copied from the page are kept (they are other people's text)."""
        return (
            format_html_join(
                "\n",
                "<p>{} {}: <a href='{}' target='_blank' rel='noopener noreferrer'>{}</a></p>",
                (
                    (
                        claim.get("field", ""),
                        claim.get("line", ""),
                        claim.get("source", ""),
                        claim.get("source", ""),
                    )
                    for claim in obj.claims
                ),
            )
            or "-"
        )


@admin.register(FirstAidEntry)
class FirstAidEntryAdmin(CuratedTextAdmin):
    list_display = (
        "name_hr",
        "slug",
        "kind",
        "animal",
        "urgency",
        "vet_read_on",
        "sources_checked_on",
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
        (_("Sources and review"), {"fields": REVIEW_FIELDS}),
    )


@admin.register(GuideEntry)
class GuideEntryAdmin(CuratedTextAdmin):
    list_display = (
        "name_hr",
        "slug",
        "verdict",
        "animal",
        "vet_read_on",
        "sources_checked_on",
        "is_published",
        "has_english",
    )
    list_filter = ("is_published", "verdict", "animal")
    search_fields = ("slug", "name_hr", "name_en", "search_words_hr", "search_words_en")
    ordering = ("verdict", "name_hr")
    fieldsets = (
        (None, {"fields": ("slug", "verdict", "animal", "see_also")}),
        (
            _("Croatian"),
            {
                "fields": (
                    "name_hr",
                    "summary_hr",
                    "why_hr",
                    "instead_hr",
                    "if_eaten_hr",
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
                    "why_en",
                    "instead_en",
                    "if_eaten_en",
                    "search_words_en",
                )
            },
        ),
        (_("Sources and review"), {"fields": REVIEW_FIELDS}),
    )
