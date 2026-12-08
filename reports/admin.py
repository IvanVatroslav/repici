from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.gis.db import models as gis_models
from django.db.models import Q
from django.db.models.functions import Lower
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext_lazy as _

from contacts.models import PosterContact
from flags import screening
from flags import services as flag_services
from flags.admin import ReportFlagInline, hide_after_confirming
from messaging.services import close_for_hidden_reports

from . import home_count, photo_names, services
from .models import NOT_PUBLIC_STATUSES, MatchCandidate, Outcome, Photo, Report, Status

# Widths of a photo's thumbnail in a list and in a report's photo rows, in pixels.
LIST_THUMB_WIDTH = 80
INLINE_THUMB_WIDTH = 120
# The pin's text box, in rows and columns.
PIN_ROWS = 2
PIN_COLUMNS = 60
ROWS_PER_PAGE = 50


def _thumb(photo, size=LIST_THUMB_WIDTH):
    if not photo or not photo.thumbnail:
        return _("no photo")
    # No style attribute: the Content-Security-Policy refuses inline styles.
    return format_html('<img src="{}" alt="" width="{}">', photo.thumbnail.url, size)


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
        return format_html(
            '<a href="{}" target="_blank">{}</a>', obj.image.url, _thumb(obj, INLINE_THUMB_WIDTH)
        )

    def has_add_permission(self, request, obj=None):
        return False


class LanguageFilter(admin.SimpleListFilter):
    """The languages by name: the field keeps only the code ("hr")."""

    title = _("language")
    parameter_name = "language"

    def lookups(self, request, model_admin):
        return settings.LANGUAGES

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(language=self.value())
        return queryset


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
        "same_photo",
    )
    list_display_links = ("cover", "public_id")
    list_filter = ("status", "report_type", "species", "created_at", LanguageFilter)
    search_fields = (
        "public_id",
        "name",
        "description",
        "area_name",
        "microchip_number",
        "video_url",
        "fundraiser_url",
        "donation_iban",
        "donation_holder",
    )
    date_hierarchy = "created_at"
    readonly_fields = (
        "public_id",
        "public_location",
        "created_at",
        "updated_at",
        "extension_count",
        "hidden_at",
        "same_photo",
    )
    # The pin as text: Django's map widget needs a CDN and an inline script.
    formfield_overrides = {
        gis_models.PointField: {
            "widget": forms.Textarea(attrs={"rows": PIN_ROWS, "cols": PIN_COLUMNS})
        }
    }
    inlines = [PhotoInline, ReportFlagInline]
    actions = ["hide_reports", "unhide_reports", "mark_resolved", "clear_links"]
    list_per_page = ROWS_PER_PAGE

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("photos")

    def get_search_results(self, request, queryset, search_term):
        # The poster's address is kept in contacts, apart from the report:
        # a whole address finds its reports, case ignored, through the
        # lower(email) index. The list never shows the address.
        if "@" not in search_term:
            return super().get_search_results(request, queryset, search_term)
        posted = (
            PosterContact.objects.alias(address=Lower("email"))
            .filter(address=search_term.strip().lower())
            .values("report_id")
        )
        return queryset.filter(pk__in=posted), False

    def save_model(self, request, obj, form, change):
        previous = form.initial.get("status")
        kept = (
            change
            and "status" in form.changed_data
            and previous in NOT_PUBLIC_STATUSES
            and obj.status == Status.ACTIVE
        )
        reactivated = (
            change
            and "status" in form.changed_data
            and previous == Status.RESOLVED
            and obj.status == Status.ACTIVE
        )
        if "status" in form.changed_data and obj.status == Status.HIDDEN:
            obj.hidden_at = timezone.now()  # as flags/services.hide_reports does
        if kept or reactivated:
            # "Aktivan" on a hidden or checked report is the restore action:
            # flags/services.keep_reports decides what it becomes. On a
            # resolved one it is the owner's reactivation, the one code path
            # that also clears resolved_at (services._reactivate).
            obj.status = previous
        super().save_model(request, obj, form, change)
        if reactivated and not services.reactivate_for_moderator(obj):
            self.message_user(
                request,
                _(
                    "It stays resolved: its contact details were deleted, "
                    "so nobody could be reached about it."
                ),
                messages.WARNING,
            )
        if kept:
            flag_services.keep_reports([obj])
            obj.refresh_from_db(fields=["status", "taken_down_at", "updated_at"])
            if obj.status != Status.ACTIVE:
                self.message_user(
                    request,
                    _("Its owner had marked it resolved, so it is resolved now."),
                    messages.WARNING,
                )
        if "status" in form.changed_data and obj.status == Status.HIDDEN:
            # Hidden by hand on the report's page: the same as the hide action.
            close_for_hidden_reports([obj.pk])
            services.tell_owner(obj.pk, services.HIDDEN)
            photo_names.renew_after_commit([obj.pk])
        # Whatever the moderator saved (a status set by hand included).
        home_count.settle([obj.pk])

    def delete_model(self, request, obj):
        obj.delete_with_files()

    def delete_queryset(self, request, queryset):
        for report in queryset:
            report.delete_with_files()

    @admin.display(description=_("Photo"))
    def cover(self, obj):
        photos = list(obj.photos.all())
        return _thumb(photos[0] if photos else None)

    @admin.display(description=_("Same photo as"))
    def same_photo(self, obj):
        """Other reports with a photo of the same bytes (sha256) or the same
        dHash, as links: twenty copies of one fake show as one group.

        The same relation as the site's "same photo" flag
        (flags.screening.photo_twin), which names only the first public
        twin of a new report; this lists every one, in any status, for
        reports posted before that rule too."""
        photos = list(obj.photos.all())
        if not photos:
            return "-"
        same = Q(photos__sha256__in={p.sha256 for p in photos}) | Q(
            photos__phash__in={p.phash for p in photos if p.phash != screening.BLANK_PHASH}
        )
        others = (
            Report.objects.filter(same)
            .exclude(pk=obj.pk)
            .distinct()
            .only("public_id", "created_at")
            .order_by("-created_at")
        )
        links = format_html_join(
            ", ",
            '<a href="{}">{}</a>',
            ((reverse("admin:reports_report_change", args=[r.pk]), r.public_id) for r in others),
        )
        return links or "-"

    @admin.action(description=_("Hide selected reports (moderation)"))
    def hide_reports(self, request, queryset):
        # Also marks the reports' open flags as accepted (flags/services.py).
        return hide_after_confirming(self, request, queryset, queryset)

    @admin.action(
        description=_("Put selected hidden or checked reports back and dismiss their flags")
    )
    def unhide_reports(self, request, queryset):
        n = flag_services.keep_reports(queryset.filter(status__in=NOT_PUBLIC_STATUSES))
        self.message_user(request, _("%(n)d report(s) restored.") % {"n": n}, messages.SUCCESS)

    @admin.action(description=_("Remove the video, fundraiser link and IBAN of selected reports"))
    def clear_links(self, request, queryset):
        # All four fields are also editable (and can be emptied) on each report's page.
        n = queryset.exclude(
            video_url="", fundraiser_url="", donation_iban="", donation_holder=""
        ).update(video_url="", fundraiser_url="", donation_iban="", donation_holder="")
        self.message_user(
            request,
            _("Video, fundraiser link and IBAN removed from %(n)d report(s).") % {"n": n},
            messages.SUCCESS,
        )

    @admin.action(description=_("Mark selected reports as resolved"))
    def mark_resolved(self, request, queryset):
        """Only public reports that have not ended: "resolved" is public, so
        on a hidden or checked report it would put it back on the site."""

        def close(locked) -> bool:
            if locked.effective_status not in (Status.ACTIVE, Status.EXPIRED):
                return False
            locked.resolve(Outcome.CLOSED)
            return True

        done = sum(services.change_status(report, close) for report in queryset)
        if done:
            self.message_user(
                request, _("%(n)d report(s) marked as resolved.") % {"n": done}, messages.SUCCESS
            )
        skipped = queryset.count() - done
        if skipped:
            self.message_user(
                request,
                _(
                    "%(n)d report(s) skipped: hidden, being checked or already resolved. "
                    "Put a hidden or checked report back first if it should be resolved."
                )
                % {"n": skipped},
                messages.WARNING,
            )


@admin.register(MatchCandidate)
class MatchCandidateAdmin(admin.ModelAdmin):
    """Look-alike candidates with their scores, for the developer (staff only).

    Read-only: candidates are written by the matching jobs, and dismissals
    are made by the lost report's owner. Scores never appear anywhere else.
    """

    list_display = (
        "id",
        "photo_a_preview",
        "report_a",
        "photo_b_preview",
        "report_b",
        "score_final",
        "score_visual",
        "score_attributes",
        "score_geo",
        "score_time",
        "status",
        "scorer_version",
        "updated_at",
    )
    list_filter = ("status", "scorer_version", "report_a__species")
    search_fields = ("report_a__public_id", "report_b__public_id")
    ordering = ("-final_score",)
    list_select_related = ("report_a", "report_b", "photo_a", "photo_b")
    list_per_page = ROWS_PER_PAGE

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description=_("Photo A"))
    def photo_a_preview(self, obj):
        return _thumb(obj.photo_a)

    @admin.display(description=_("Photo B"))
    def photo_b_preview(self, obj):
        return _thumb(obj.photo_b)

    @staticmethod
    def _score(value):
        return _("no photo") if value is None else f"{value:.3f}"

    @admin.display(description=_("final"), ordering="final_score")
    def score_final(self, obj):
        return self._score(obj.final_score)

    @admin.display(description=_("photos"), ordering="visual_score")
    def score_visual(self, obj):
        return self._score(obj.visual_score)

    @admin.display(description=_("details"), ordering="attribute_score")
    def score_attributes(self, obj):
        return self._score(obj.attribute_score)

    @admin.display(description=_("distance"), ordering="geo_score")
    def score_geo(self, obj):
        return self._score(obj.geo_score)

    @admin.display(description=_("time"), ordering="time_score")
    def score_time(self, obj):
        return self._score(obj.time_score)
