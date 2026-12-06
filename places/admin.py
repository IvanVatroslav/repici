"""Where staff keep the list of vets and shelters (Django admin).

Drafts loaded from the places' own websites (``load_places``) wait here
unpublished, with their sources, until someone phones the place, corrects
what differs and publishes it.
"""

from datetime import timedelta
from urllib.parse import urlencode

from django import forms
from django.conf import settings
from django.contrib import admin
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext_lazy as _

from firstaid.models import lines
from reports.geo import make_point

from .models import CuratedHours, CuratedPlace, is_in_service_area

WEEK = 7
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
        min_value=-90,
        max_value=90,
        widget=forms.NumberInput(attrs={"step": "any"}),
    )
    longitude = forms.FloatField(
        label=_("Longitude"),
        required=False,
        min_value=-180,
        max_value=180,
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
        if not is_in_service_area(latitude, longitude):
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


@admin.register(CuratedPlace)
class CuratedPlaceAdmin(admin.ModelAdmin):
    form = CuratedPlaceForm
    inlines = [CuratedHoursInline]
    list_display = (
        "name",
        "kind",
        "phone",
        "is_round_the_clock",
        "is_published",
        "last_checked",
        "check_state",
        "source_read_on",
    )
    list_filter = ("is_published", "kind", "is_round_the_clock")
    search_fields = ("name", "address", "phone", "checked_by")
    ordering = ("last_checked", "name")
    readonly_fields = ("point_link", "source_links", "source_read_on", "source_note", "import_key")
    fieldsets = (
        (None, {"fields": ("name", "kind", "address", "latitude", "longitude", "point_link")}),
        (_("Contact"), {"fields": ("phone", "website")}),
        (
            _("Opening hours"),
            {"fields": ("is_round_the_clock", "holiday_rule", "hours_note", "note")},
        ),
        (_("Check"), {"fields": ("last_checked", "checked_by", "is_published")}),
        (
            _("Where the draft came from (internal)"),
            {"fields": ("source_links", "source_read_on", "source_note", "import_key")},
        ),
    )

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
