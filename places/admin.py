"""Where staff keep the list of vets and shelters (Django admin).

Drafts loaded from the places' own websites (``load_places``) wait here
unpublished, with their sources, until someone phones the place, corrects
what differs and publishes it.
"""

from collections import Counter
from datetime import timedelta
from urllib.parse import urlencode

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from firstaid.models import lines
from reports.geo import LATITUDE_LIMIT, LONGITUDE_LIMIT, make_point

from .models import CuratedHours, CuratedPlace, KnownFrom, is_in_places_area

WEEK = 7
CHECKED_BY_PHONE = "phone"
# Short reasons for the two rules of publishing (CuratedPlace._missing_for_publishing).
SKIP_REASONS = {
    "no_point": _("no point on the map"),
    "not_checked": _("neither a phone check nor sources that were read"),
}
# A plain link: nothing loads from OpenStreetMap until staff follow it.
OPENSTREETMAP_URL = "https://www.openstreetmap.org/"
OPENSTREETMAP_ZOOM = 18


def openstreetmap_url(latitude: float, longitude: float) -> str:
    """The point marked on openstreetmap.org, zoomed in to the street."""
    query = urlencode({"mlat": f"{latitude:.6f}", "mlon": f"{longitude:.6f}"})
    return f"{OPENSTREETMAP_URL}?{query}#map={OPENSTREETMAP_ZOOM}/{latitude:.6f}/{longitude:.6f}"


class CuratedPlaceForm(forms.ModelForm):
    """The place with its point as two numbers: quicker to copy from a map
    than a map widget is to aim, and the admin loads nothing from elsewhere.
    Both empty is a draft without its point."""

    latitude = forms.FloatField(
        label=_("Latitude"),
        required=False,
        min_value=-LATITUDE_LIMIT,
        max_value=LATITUDE_LIMIT,
        widget=forms.NumberInput(attrs={"step": "any"}),
    )
    longitude = forms.FloatField(
        label=_("Longitude"),
        required=False,
        min_value=-LONGITUDE_LIMIT,
        max_value=LONGITUDE_LIMIT,
        widget=forms.NumberInput(attrs={"step": "any"}),
    )

    class Meta:
        model = CuratedPlace
        # Everything staff edit except the point, which the two numbers set,
        # and the sources of a draft, which are shown read-only.
        fields = (
            "name",
            "kind",
            "address",
            "county",
            "phone",
            "website",
            "is_round_the_clock",
            "holiday_rule",
            "hours_note",
            "note",
            "last_checked",
            "checked_by",
            "is_published",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.location is not None:
            self.fields["latitude"].initial = self.instance.location.y
            self.fields["longitude"].initial = self.instance.location.x

    def clean(self):
        cleaned = super().clean()
        if "latitude" in self.errors or "longitude" in self.errors:
            return cleaned
        latitude, longitude = cleaned.get("latitude"), cleaned.get("longitude")
        # Set here, before the model is validated, because the form leaves
        # the location field out.
        if latitude is None and longitude is None:
            self.instance.location = None
            return cleaned
        if latitude is None or longitude is None:
            missing = "latitude" if latitude is None else "longitude"
            self.add_error(missing, _("Fill in both coordinates, or neither."))
            return cleaned
        if not is_in_places_area(latitude, longitude):
            self.add_error("latitude", _("The place is outside the area this site covers."))
            return cleaned
        self.instance.location = make_point(latitude, longitude)
        return cleaned

    def add_error(self, field, error):
        # The model names the point "location"; this form edits it as
        # latitude and longitude, so its errors go there.
        error_dict = getattr(error, "error_dict", None)
        if field is None and error_dict and "location" in error_dict:
            error_dict["latitude"] = error_dict.pop("location")
        super().add_error(field, error)


class CuratedHoursInline(admin.TabularInline):
    model = CuratedHours

    def get_extra(self, request, obj=None, **kwargs):
        # A new place gets a row for each day of the week; empty rows are ignored.
        return 1 if obj else WEEK


class KnownHowFilter(admin.SimpleListFilter):
    """How a place is known, as its public line says it."""

    title = _("how it is known")
    parameter_name = "known"

    def lookups(self, request, model_admin):
        return (
            (CHECKED_BY_PHONE, _("Checked by phone")),
            (KnownFrom.WEBSITE, _("Its own website, not phoned")),
            (KnownFrom.REGISTER, _("The register only, not phoned")),
        )

    def queryset(self, request, queryset):
        if self.value() == CHECKED_BY_PHONE:
            return queryset.filter(last_checked__isnull=False)
        if self.value() in KnownFrom.values:
            return queryset.filter(last_checked__isnull=True, known_from=self.value())
        return queryset


def skip_reasons(error: ValidationError) -> list[str]:
    """Why a place cannot be published, one short reason per problem."""
    reasons = []
    for field, errors in error.error_dict.items():
        for each in errors:
            if each.code in SKIP_REASONS:
                reasons.append(str(SKIP_REASONS[each.code]))
                continue
            message = " ".join(str(text) for text in each.messages)
            if field == NON_FIELD_ERRORS:
                reasons.append(message)
                continue
            reasons.append(f"{CuratedPlace._meta.get_field(field).verbose_name}: {message}")
    return reasons


@admin.register(CuratedPlace)
class CuratedPlaceAdmin(admin.ModelAdmin):
    form = CuratedPlaceForm
    inlines = [CuratedHoursInline]
    actions = ["publish_selected"]
    list_display = (
        "name",
        "kind",
        "county",
        "phone",
        "is_round_the_clock",
        "is_published",
        "last_call",
        "check_state",
        "source_read_on",
    )
    list_filter = ("is_published", "county", KnownHowFilter, "kind", "is_round_the_clock")
    search_fields = ("name", "address", "phone", "checked_by")
    ordering = ("last_checked", "name")
    readonly_fields = (
        "point_link",
        "source_links",
        "source_read_on",
        "known_from",
        "source_note",
        "import_key",
    )
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "name",
                    "kind",
                    "address",
                    "county",
                    "latitude",
                    "longitude",
                    "point_link",
                )
            },
        ),
        (_("Contact"), {"fields": ("phone", "website")}),
        (
            _("Opening hours"),
            {"fields": ("is_round_the_clock", "holiday_rule", "hours_note", "note")},
        ),
        (_("Check"), {"fields": ("last_checked", "checked_by", "is_published")}),
        (
            _("Where the draft came from (internal)"),
            {
                "fields": (
                    "source_links",
                    "source_read_on",
                    "known_from",
                    "source_note",
                    "import_key",
                )
            },
        ),
    )

    @admin.action(description=_("Publish the selected places"))
    def publish_selected(self, request, queryset):
        """Publishes each selected place that passes the checks of saving it
        by hand (``clean``), and says how many it skipped and why."""
        published, already, skipped = 0, 0, 0
        reasons: Counter[str] = Counter()
        for place in queryset:
            if place.is_published:
                already += 1
                continue
            place.is_published = True
            try:
                # The check constraints repeat clean()'s rules and would
                # repeat its reasons; the database still enforces them on save.
                place.full_clean(validate_constraints=False)
            except ValidationError as error:
                skipped += 1
                reasons.update(skip_reasons(error))
                continue
            # clean() writes the phone in its stored form.
            place.save(update_fields=["is_published", "phone", "updated_at"])
            published += 1
        self.message_user(
            request,
            ngettext("Published %(count)d place.", "Published %(count)d places.", published)
            % {"count": published},
            messages.SUCCESS if published else messages.INFO,
        )
        if already:
            self.message_user(
                request,
                ngettext(
                    "%(count)d place was already published.",
                    "%(count)d places were already published.",
                    already,
                )
                % {"count": already},
                messages.INFO,
            )
        if skipped:
            self.message_user(
                request,
                ngettext(
                    "Skipped %(count)d place that cannot be published yet: %(reasons)s.",
                    "Skipped %(count)d places that cannot be published yet: %(reasons)s.",
                    skipped,
                )
                % {
                    "count": skipped,
                    "reasons": "; ".join(f"{r} ({n})" for r, n in reasons.most_common()),
                },
                messages.WARNING,
            )

    # The field's own name, "zadnja provjera telefonom", made the column so wide
    # that the list cut its last column at 1280 px.
    @admin.display(description=_("Last call"), ordering="last_checked")
    def last_call(self, obj):
        return obj.last_checked

    @admin.display(description=_("Check"), ordering="last_checked")
    def check_state(self, obj):
        """Whether the phone check still counts; the site treats an expired
        one as "hours unknown" (places/opening.py)."""
        if obj.last_checked is None:
            return _("Not checked by phone")
        valid_until = obj.last_checked + timedelta(days=settings.PLACES_CHECK_VALID_DAYS)
        if timezone.localdate() > valid_until:
            return _("Expired: call again")
        return _("Valid until %(date)s") % {"date": date_format(valid_until, "j. n. Y.")}

    @admin.display(description=_("The point on OpenStreetMap"))
    def point_link(self, obj):
        if obj.location is None:
            return _("No point yet.")
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>',
            openstreetmap_url(obj.location.y, obj.location.x),
            _("Open the saved point on openstreetmap.org"),
        )

    @admin.display(description=_("sources"))
    def source_links(self, obj):
        addresses = lines(obj.sources)
        if not addresses:
            return _("No sources.")
        return format_html_join(
            "\n",
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a><br>',
            ((address, address) for address in addresses),
        )
