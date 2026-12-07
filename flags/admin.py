"""The moderators' list of flags, where moderators decide about them. The
person who runs the site is emailed only counts and a link here
(operations/notice.py)."""

from django.contrib import admin, messages
from django.contrib.admin import helpers
from django.db.models import Count, Q
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from reports.models import Report

from . import services
from .models import FlagStatus, ReportFlag

ROWS_PER_PAGE = 50


def hide_after_confirming(model_admin, request, queryset, reports):
    """Hide ``reports`` once the moderator said yes on a page of their own,
    in the manner of the admin's delete confirmation; until then show it.

    ``queryset`` is what the action was run on (reports or flags), so the
    page can send the same selection back. Used by every hide action.
    """
    if request.POST.get("post") == "yes":
        n = services.hide_reports(reports)
        model_admin.message_user(request, _("%(n)d report(s) hidden.") % {"n": n}, messages.SUCCESS)
        return None
    return TemplateResponse(
        request,
        "admin/hide_reports_confirmation.html",
        {
            **model_admin.admin_site.each_context(request),
            "title": _("Hide these reports?"),
            "subtitle": None,
            "opts": model_admin.model._meta,
            "reports": list(reports),
            "queryset": queryset,
            "action": request.POST["action"],
            "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
            "media": model_admin.media,
        },
    )


class StateFilter(admin.SimpleListFilter):
    """Open flags unless the moderator asks for others: open is the work to do."""

    title = _("state")
    parameter_name = "state"
    EVERY = "all"

    def lookups(self, request, model_admin):
        return [*FlagStatus.choices, (self.EVERY, _("All"))]

    def choices(self, changelist):
        for value, label in self.lookup_choices:
            yield {
                "selected": (self.value() or FlagStatus.OPEN) == value,
                "query_string": changelist.get_query_string({self.parameter_name: value}),
                "display": label,
            }

    def queryset(self, request, queryset):
        state = self.value() or FlagStatus.OPEN
        return queryset if state == self.EVERY else queryset.filter(status=state)


class ReportFlagInline(admin.TabularInline):
    """A report's flags on its own admin page (reports/admin.py)."""

    model = ReportFlag
    extra = 0
    can_delete = False
    fields = ("created_at", "reason", "note", "status", "decided_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ReportFlag)
class ReportFlagAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "report_link",
        "report_status",
        "reason",
        "note",
        "open_flags",
        "status",
    )
    list_display_links = ("created_at",)
    list_filter = (StateFilter, "reason", "report__status")
    search_fields = ("report__public_id", "report__name", "note")
    readonly_fields = ("report", "reason", "note", "status", "created_at", "decided_at")
    fields = readonly_fields
    actions = ["hide_reports", "keep_reports"]
    list_per_page = ROWS_PER_PAGE

    def get_queryset(self, request):
        open_flags = Count("report__flags", filter=Q(report__flags__status=FlagStatus.OPEN))
        return (
            super().get_queryset(request).select_related("report").annotate(open_flags=open_flags)
        )

    def has_add_permission(self, request):
        return False

    @admin.display(description=_("report"), ordering="report")
    def report_link(self, obj):
        url = reverse("admin:reports_report_change", args=[obj.report_id])
        return format_html('<a href="{}">{}</a>', url, obj.report)

    @admin.display(description=_("report status"), ordering="report__status")
    def report_status(self, obj):
        return obj.report.get_status_display()

    @admin.display(description=_("open flags on the report"), ordering="open_flags")
    def open_flags(self, obj):
        return obj.open_flags

    @staticmethod
    def _reports(queryset):
        return Report.objects.filter(pk__in=queryset.values("report_id"))

    @admin.action(description=_("Hide the reports of the selected flags"))
    def hide_reports(self, request, queryset):
        return hide_after_confirming(self, request, queryset, self._reports(queryset))

    @admin.action(description=_("Dismiss the flags and keep the reports"))
    def keep_reports(self, request, queryset):
        n = services.keep_reports(self._reports(queryset))
        self.message_user(
            request,
            _("Flags dismissed. %(n)d report(s) are public again.") % {"n": n},
            messages.SUCCESS,
        )
