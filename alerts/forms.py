from django import forms
from django.conf import settings
from django.utils.translation import gettext_lazy as _

from core.forms import ErrorSummaryMixin, HoneypotMixin
from reports.geo import LATITUDE_LIMIT, LONGITUDE_LIMIT, make_point

from .models import DEFAULT_RADIUS_CATS, RADIUS_CHOICES, SpeciesFilter, radius_label


class AlertSignupForm(ErrorSummaryMixin, HoneypotMixin, forms.Form):
    # The only errors about the whole form are about the place on the map.
    summary_form_anchor = "picker-map"

    species = forms.ChoiceField(
        label=_("Which animals"),
        choices=SpeciesFilter.choices,
        initial=SpeciesFilter.CATS,
        widget=forms.RadioSelect,
        error_messages={"required": _("Choose which animals.")},
    )
    radius = forms.TypedChoiceField(
        label=_("How far from that place"),
        choices=[(m, radius_label(m)) for m in RADIUS_CHOICES],
        coerce=int,
        initial=DEFAULT_RADIUS_CATS,
        error_messages={"required": _("Choose how far from the place.")},
        help_text=_("Cats usually stay close to home, dogs can go much further."),
    )
    lat = forms.FloatField(
        label=_("Latitude"),
        required=False,
        min_value=-LATITUDE_LIMIT,
        max_value=LATITUDE_LIMIT,
        widget=forms.NumberInput(attrs={"step": "any", "inputmode": "decimal"}),
    )
    lng = forms.FloatField(
        label=_("Longitude"),
        required=False,
        min_value=-LONGITUDE_LIMIT,
        max_value=LONGITUDE_LIMIT,
        widget=forms.NumberInput(attrs={"step": "any", "inputmode": "decimal"}),
    )
    email = forms.EmailField(
        label=_("Your email"),
        help_text=_("We send the alerts here. Never shown to anyone."),
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
        error_messages={
            "required": _("Enter your email address."),
            "invalid": _("Enter a whole email address, such as ime@primjer.hr."),
        },
    )
    consent = forms.BooleanField(
        label=_("Send me emails about new reports near this place."),
        help_text=_(
            "We store your email address, the place and the distance you chose, only to "
            "send these emails. Every email has a link that stops them and deletes this data."
        ),
        error_messages={"required": _("Tick that you want these emails.")},
    )
    # Honeypot: hidden from people, often filled by bots.
    website = forms.CharField(label=_("Leave this field empty"), required=False)

    def clean(self):
        cleaned = super().clean()
        lat, lng = cleaned.get("lat"), cleaned.get("lng")
        if lat is None or lng is None:
            self.add_error(None, _("Please mark the place on the map."))
            return cleaned
        south, west, north, east = settings.SERVICE_AREA_BBOX
        if not (south <= lat <= north and west <= lng <= east):
            self.add_error(None, _("The place on the map is outside the area this site covers."))
            return cleaned
        cleaned["point"] = make_point(lat, lng)
        return cleaned
