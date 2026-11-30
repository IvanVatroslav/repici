from django.contrib import admin, messages
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .models import MatchCandidate, Photo, Report, Status


def _thumb(photo, size=80):
    if not photo or not photo.thumbnail:
        return "-"
    return format_html(
        '<img src="{}" alt="" style="width:{}px;height:{}px;object-fit:cover;border-radius:4px">',
        photo.thumbnail.url,
        size,
        size,
    )


class PhotoInline(admin.TabularInline):
    model = Photo
    extra = 0
    # Photos are removed together with their report (see delete_model below),
    # so storage files are never orphaned by deleting a single row here.
    can_delete = False
    fields = ("preview", "position", "width", "height", "phash", "sha256", "embedding_model")
    readonly_fields = fields

    @admin.display(description=_("Photo"))
    def preview(self, obj):
        return format_html('<a href="{}" target="_blank">{}</a>', obj.image.url, _thumb(obj, 120))

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = (
        "cover",
        "public_id",
        "report_type",
        "species",
        "status",
        "name",
        "area_name",
        "event_at",
        "created_at",
        "expires_at",
    )
    list_display_links = ("cover", "public_id")
    list_filter = ("status", "report_type", "species", "created_at", "language")
    search_fields = ("public_id", "name", "description", "area_name", "microchip_number")
    date_hierarchy = "created_at"
    readonly_fields = (
        "public_id",
        "public_location",
        "created_at",
        "updated_at",
        "extension_count",
    )
    inlines = [PhotoInline]
    actions = ["hide_reports", "unhide_reports", "mark_resolved"]
    list_per_page = 50

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("photos")

    def delete_model(self, request, obj):
        obj.delete_with_files()

    def delete_queryset(self, request, queryset):
        for report in queryset:
            report.delete_with_files()

    @admin.display(description=_("Photo"))
    def cover(self, obj):
        photos = list(obj.photos.all())
        return _thumb(photos[0] if photos else None)

    @admin.action(description=_("Hide selected reports (moderation)"))
    def hide_reports(self, request, queryset):
        n = queryset.update(status=Status.HIDDEN)
        self.message_user(request, _("%(n)d report(s) hidden.") % {"n": n}, messages.SUCCESS)

    @admin.action(description=_("Make selected hidden reports active again"))
    def unhide_reports(self, request, queryset):
        n = queryset.filter(status=Status.HIDDEN).update(status=Status.ACTIVE)
        self.message_user(request, _("%(n)d report(s) restored.") % {"n": n}, messages.SUCCESS)

    @admin.action(description=_("Mark selected reports as resolved"))
    def mark_resolved(self, request, queryset):
        for report in queryset:
            report.resolve()


@admin.register(MatchCandidate)
class MatchCandidateAdmin(admin.ModelAdmin):
    list_display = ("id", "report_a", "report_b", "final_score", "status", "created_at")
    list_filter = ("status",)
    raw_id_fields = ("report_a", "report_b", "photo_a", "photo_b")
