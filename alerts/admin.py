from django.contrib import admin

from .models import AlertSubscription


@admin.register(AlertSubscription)
class AlertSubscriptionAdmin(admin.ModelAdmin):
    """Read-only apart from deleting, for abuse handling and data-subject requests.

    Search by the address (as typed) or by the hash of its normalised form.
    """

    list_display = ("public_id", "email", "species", "radius_m", "created_at", "confirmed_at")
    list_filter = ("species", ("confirmed_at", admin.EmptyFieldListFilter), "created_at")
    search_fields = ("email", "email_hash", "public_id")
    readonly_fields = (
        "public_id",
        "email",
        "email_hash",
        "point",
        "radius_m",
        "species",
        "language",
        "consent_at",
        "created_at",
        "confirm_sent_at",
        "confirmed_at",
        "notify_due_at",
        "last_notified_at",
    )
    exclude = ("confirm_token_hash",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        # Staff with view permission can open a subscription; nobody edits one.
        return False
