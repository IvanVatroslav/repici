"""Where staff keep the list of vets and shelters (Django admin)."""

from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib import admin
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _

from reports.geo import make_point

from .models import CuratedHours, CuratedPlace

WEEK = 7


class CuratedPlaceForm(forms.ModelForm):
    """The place with its point as two numbers: quicker to copy from a map
    than a map widget is to aim, and the admin loads nothing from elsewhere."""

    latitude = forms.FloatField(
        label=_("Latitude"),
        min_value=-90,
        max_value=90,
        widget=forms.NumberInput(attrs={"step": "any"}),
    )
    longitude = forms.FloatField(
        label=_("Longitude"),
        min_value=-180,
        max_value=180,
        widget=forms.NumberInput(attrs={"step": "any"}),
    )

    class Meta:
        model = CuratedPlace
        # Everything staff edit except the point, which the two numbers set.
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
        if self.instance.pk:
            self.fields["latitude"].initial = self.instance.location.y
            self.fields["longitude"].initial = self.instance.location.x

    def clean(self):
        cleaned = super().clean()
        latitude, longitude = cleaned.get("latitude"), cleaned.get("longitude")
        if latitude is None or longitude is None:
            return cleaned
        south, west, north, east = settings.SERVICE_AREA_BBOX
        if not (south <= latitude <= north and west <= longitude <= east):
            self.add_error("latitude", _("The place is outside the area this site covers."))
            return cleaned
        # Set here, before the model is validated, because the form leaves
        # the location field out.
        self.instance.location = make_point(latitude, longitude)
        return cleaned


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
    )
    list_filter = ("is_published", "kind", "is_round_the_clock")
    search_fields = ("name", "address", "phone", "checked_by")
    ordering = ("last_checked", "name")
    fieldsets = (
        (None, {"fields": ("name", "kind", "address", "latitude", "longitude")}),
        (_("Contact"), {"fields": ("phone", "website")}),
        (
            _("Opening hours"),
            {"fields": ("is_round_the_clock", "holiday_rule", "hours_note", "note")},
        ),
        (_("Check"), {"fields": ("last_checked", "checked_by", "is_published")}),
    )

    @admin.display(description=_("Check"), ordering="last_checked")
    def check_state(self, obj):
        """Whether the phone check still counts; the site treats an expired
        one as "hours unknown" (places/opening.py)."""
        valid_until = obj.last_checked + timedelta(days=settings.PLACES_CHECK_VALID_DAYS)
        if timezone.localdate() > valid_until:
            return _("Expired: call again")
        return _("Valid until %(date)s") % {"date": date_format(valid_until, "j. n. Y.")}
