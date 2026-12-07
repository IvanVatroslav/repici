"""Moderation of conversations. Staff can read message bodies (the privacy
page says so) and see both participants' addresses, for abuse handling."""

from django import forms
from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from . import risk, services
from .models import (
    BlockedEmail,
    ClosedBy,
    Conversation,
    Message,
    Participant,
    Role,
    email_hash,
)


class ParticipantInline(admin.TabularInline):
    model = Participant
    extra = 0
    can_delete = False
    fields = ("role", "address_display", "first_name", "verified", "last_seen_at", "created_at")
    readonly_fields = fields

    @admin.display(description=_("Email"))
    def address_display(self, obj):
        return obj.address or "-"

    @admin.display(description=_("Verified"), boolean=True)
    def verified(self, obj):
        return obj.is_verified

    def has_add_permission(self, request, obj=None):
        return False


@admin.display(description=_("Photo"))
def photo_preview(message):
    """A message's photo, through the view that checks rights (staff included).

    The stored file has no address of its own to link to: it is private.
    """
    if not message.pk or not message.photo:
        return "-"
    address = reverse("messaging:message_photo", args=[message.conversation.public_id, message.pk])
    return format_html(
        '<a href="{0}" target="_blank" rel="noopener"><img src="{0}" alt="{1}" width="240"></a>',
        address,
        _("Photo sent with the message"),
    )


ROWS_PER_PAGE = 50
# Characters of a message and hex digits of an address hash shown in a list.
BODY_SHOWN = 80
HASH_SHOWN = 16

RISK_LABELS = {
    "money": _("money"),
    "payment": _("payment services"),
    "giftcard": _("gift cards"),
    "code": _("codes"),
}
WARNING_SIGN_LABELS = {
    risk.PHONE: _("a phone number from the person who wrote"),
    risk.OTHER_APP: _("another app, from the person who wrote"),
    risk.SPECIAL_TARIFF: _("a special-tariff number"),
}


@admin.display(description=_("Warnings on the page"))
def page_warnings(message):
    """What the recipient's conversation page warns about this message.

    The stored categories (messaging/safety.py, kept when the message was
    written), and the signs the page checks when it is built, by the same
    call (messaging/views.py, ``risk.warning_signs``).
    """
    if not message.pk:
        return "-"
    # A category without a label (added to safety.py later) is shown as stored.
    labels = [str(RISK_LABELS.get(c, c)) for c in message.risk_categories]
    signs = risk.warning_signs(message.body, message.author_role == Role.SENDER)
    labels += [str(WARNING_SIGN_LABELS[s]) for s in signs]
    return ", ".join(labels) or "-"


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    can_delete = False
    fields = (
        "created_at",
        "author_role",
        "body",
        photo_preview,
        page_warnings,
        "via_contact_form",
        "held",
    )
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = (
        "public_id",
        "report",
        "status",
        "is_flagged",
        "has_risky",
        "message_count",
        "created_at",
        "last_message_at",
    )
    list_filter = ("is_flagged", "status", "has_risky", "closed_by", "created_at")
    search_fields = (
        "public_id",
        "report__public_id",
        "messages__body",
        "participants__email",
        "flag_reason",
        "other_side_flag_reason",
    )
    # "Reported" changes only through the actions, so held messages are never
    # left behind (messaging.services.clear_reports).
    readonly_fields = (
        "is_flagged",
        "public_id",
        "report",
        "sender_key",
        "status",
        "closed_at",
        "closed_by",
        "report_gone_at",
        "flagged_at",
        "flagged_by",
        "flag_reason",
        "other_side_flagged_at",
        "other_side_flag_reason",
        "has_risky",
        "created_at",
        "last_message_at",
    )
    fields = readonly_fields
    inlines = [ParticipantInline, MessageInline]
    actions = ["close_conversations", "block_senders", "clear_flags"]
    date_hierarchy = "created_at"
    list_per_page = ROWS_PER_PAGE

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("report").distinct()

    def has_add_permission(self, request):
        return False

    @admin.display(description=_("Messages"))
    def message_count(self, obj):
        return obj.messages.count()

    @admin.action(description=_("Close selected conversations"))
    def close_conversations(self, request, queryset):
        for conversation in queryset:
            conversation.close(ClosedBy.ADMIN)
        self.message_user(request, _("Conversations closed."), messages.SUCCESS)

    @admin.action(description=_("Block the sender and close the conversation"))
    def block_senders(self, request, queryset):
        for conversation in queryset:
            services.block_sender(conversation, note=f"admin: {request.user}")
        self.message_user(request, _("Senders blocked and conversations closed."), messages.SUCCESS)

    @admin.action(description=_("Clear the reported flag and pass on held messages"))
    def clear_flags(self, request, queryset):
        services.clear_reports(queryset)
        self.message_user(request, _("Reports cleared."), messages.SUCCESS)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "author_role", "short_body", "is_risky", "created_at")
    list_filter = ("is_risky", "author_role", "via_contact_form", "created_at")
    search_fields = ("body", "conversation__public_id")
    # The raw "photo" field (the stored name) is left out: only the preview.
    fields = readonly_fields = [
        "conversation",
        "author_role",
        "body",
        photo_preview,
        page_warnings,
        "is_risky",
        "via_contact_form",
        "held",
        "created_at",
    ]
    list_select_related = ("conversation",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description=_("Message"))
    def short_body(self, obj):
        return obj.body[:BODY_SHOWN]


class BlockedEmailForm(forms.ModelForm):
    email = forms.EmailField(
        label=_("Email address"),
        required=False,
        help_text=_("Only a hash of the normalised address is stored."),
    )

    class Meta:
        model = BlockedEmail
        fields = ("email", "note")

    def clean(self):
        cleaned = super().clean()
        if not self.instance.pk and not cleaned.get("email"):
            self.add_error("email", _("Enter the address to block."))
        if cleaned.get("email"):
            digest = email_hash(cleaned["email"])
            if BlockedEmail.objects.filter(email_hash=digest).exclude(pk=self.instance.pk).exists():
                self.add_error("email", _("This address is already blocked."))
            self.instance.email_hash = digest
        return cleaned


@admin.register(BlockedEmail)
class BlockedEmailAdmin(admin.ModelAdmin):
    form = BlockedEmailForm
    list_display = ("short_hash", "note", "created_at")
    search_fields = ("note", "email_hash")
    readonly_fields = ("email_hash", "created_at")

    def get_search_results(self, request, queryset, search_term):
        # Searching for an address finds its hash.
        if "@" in search_term:
            return queryset.filter(email_hash=email_hash(search_term)), False
        return super().get_search_results(request, queryset, search_term)

    @admin.display(description=_("Hash"))
    def short_hash(self, obj):
        return f"{obj.email_hash[:HASH_SHOWN]}…"
