from django.contrib import admin

from .models import PosterContact


@admin.register(PosterContact)
class PosterContactAdmin(admin.ModelAdmin):
    """Visible to staff only, for abuse handling and data-subject requests."""

    list_display = ("report", "email", "consent_publish", "consent_contact", "created_at")
    search_fields = ("email", "report__public_id")
    readonly_fields = (
        "report",
        "owner_token_hash",
        "consent_publish_at",
        "consent_contact_at",
        "last_link_sent_at",
        "email_confirmed_at",
        "created_at",
        "updated_at",
    )
    raw_id_fields = ("report",)
