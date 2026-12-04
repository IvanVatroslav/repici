from datetime import datetime, timedelta

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from core.forms import HoneypotMixin

from . import donations, links
from .geo import make_point
from .images import ACCEPT_ATTR, ProcessedPhoto, process_upload
from .models import (
    AgeBand,
    CoatPattern,
    Colour,
    Report,
    ReportType,
    Sex,
    Size,
    Species,
)

COLLAR_CHOICES = [("unknown", _("Don't know")), ("yes", _("Yes")), ("no", _("No"))]
RADIUS_CHOICES = [("1", "1 km"), ("2", "2 km"), ("5", "5 km"), ("10", "10 km"), ("25", "25 km")]

# Fields shown per report type, and which of them are required.
TYPE_FIELDS = {
    ReportType.LOST: {
        "show": [
            "species",
            "name",
            "description",
            "sex",
            "colours",
            "coat_pattern",
            "size",
            "age_band",
            "has_collar",
            "microchip_number",
            "secret_mark",
            "area_name",
        ],
        "required": ["species", "colours"],
    },
    ReportType.FOUND: {
        "show": [
            "species",
            "description",
            "sex",
            "colours",
            "coat_pattern",
            "size",
            "age_band",
            "has_collar",
            "microchip_number",
            "area_name",
        ],
        "required": ["species", "colours"],
    },
    ReportType.SPOTTED: {
        "show": ["species", "description", "colours", "has_collar", "area_name"],
        "required": ["species"],
    },
}

MODEL_FIELDS = [
    "species",
    "name",
    "description",
    "sex",
    "colours",
    "coat_pattern",
    "size",
    "age_band",
    "has_collar",
    "microchip_number",
    "secret_mark",
    "area_name",
]


# Fields describing the animal, in the order the form shows them.
ANIMAL_FIELDS = [name for name in MODEL_FIELDS if name != "area_name"]

# Optional public extras: the video link (reports/links.py) and, only while
# FUNDRAISING is on and only on lost and found reports, the fundraiser link
# and the donation IBAN with its holder (reports/donations.py).
FUNDRAISING_FIELDS = ["fundraiser_url", "donation_iban", "donation_holder"]
LINK_FIELDS = ["video_url", *FUNDRAISING_FIELDS]
FUNDRAISER_TYPES = (ReportType.LOST, ReportType.FOUND)

# Optional choice fields that fall back to "unknown" when left empty.
UNKNOWN_DEFAULT_FIELDS = ("sex", "coat_pattern", "size", "age_band")


def process_uploads(files, max_count: int) -> list[ProcessedPhoto]:
    """Validate and process uploaded photos; duplicates in one upload are dropped."""
    if not files:
        raise ValidationError(_("Add at least one photo."))
    if len(files) > max_count:
        raise ValidationError(
            ngettext(
                "You can add at most %(n)d photo.", "You can add at most %(n)d photos.", max_count
            )
            % {"n": max_count}
        )
    errors, processed, seen = [], [], set()
    for upload in files:
        try:
            photo = process_upload(upload)
        except ValidationError as exc:
            errors.extend(exc.messages)
            continue
        if photo.sha256 in seen:
            continue  # the same file picked twice
        seen.add(photo.sha256)
        processed.append(photo)
    if errors:
        raise ValidationError(errors)
    return processed


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(item, initial) for item in data if item]
        return [single(data, initial)] if data else []


class ReportDetailsForm(forms.ModelForm):
    """Fields describing the animal, the time and the place. Used to create and edit."""

    colours = forms.MultipleChoiceField(
        label=_("Colours"),
        choices=Colour.choices,
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )
    has_collar = forms.ChoiceField(
        label=_("Collar"),
        choices=COLLAR_CHOICES,
        widget=forms.RadioSelect,
        required=False,
        initial="unknown",
    )
    event_date = forms.DateField(
        label=_("Date"), widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    event_time = forms.TimeField(
        label=_("Time (approximate is fine)"),
        widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
    )
    lat = forms.FloatField(
        label=_("Latitude"),
        required=False,
        min_value=-90,
        max_value=90,
        widget=forms.NumberInput(attrs={"step": "any", "inputmode": "decimal"}),
    )
    lng = forms.FloatField(
        label=_("Longitude"),
        required=False,
        min_value=-180,
        max_value=180,
        widget=forms.NumberInput(attrs={"step": "any", "inputmode": "decimal"}),
    )

    video_url = forms.CharField(
        label=_("Video link (optional)"),
        required=False,
        max_length=links.MAX_LENGTH,
        help_text=_(
            "A link to a video of the animal on Instagram, TikTok, YouTube or Facebook. "
            "We do not store the video, only the link, and the link is public."
        ),
        widget=forms.URLInput(attrs={"inputmode": "url", "autocomplete": "off"}),
    )
    fundraiser_url = forms.CharField(
        label=_("Fundraiser link (optional)"),
        required=False,
        max_length=links.MAX_LENGTH,
        widget=forms.URLInput(attrs={"inputmode": "url", "autocomplete": "off"}),
    )
    donation_iban = forms.CharField(
        label=_("IBAN for donations (optional)"),
        required=False,
        # Room for the spaces people type; stored without them.
        max_length=40,
        help_text=_(
            "Only a Croatian IBAN (HR and 19 digits). This will be shown publicly, "
            "with the account holder's name."
        ),
        widget=forms.TextInput(attrs={"autocomplete": "off", "spellcheck": "false"}),
    )
    donation_holder = forms.CharField(
        label=_("Account holder's name"),
        required=False,
        max_length=donations.HOLDER_MAX_LENGTH,
        help_text=_("Needed with an IBAN. This will be shown publicly."),
    )

    class Meta:
        model = Report
        fields = MODEL_FIELDS + LINK_FIELDS
        labels = {
            "species": _("Animal"),
            "name": _("Name of the animal"),
            "description": _("Description"),
            "sex": _("Sex"),
            "coat_pattern": _("Coat pattern"),
            "size": _("Size"),
            "age_band": _("Age"),
            "microchip_number": _("Microchip number"),
            "secret_mark": _("Secret mark"),
            "area_name": _("Neighbourhood or street"),
        }
        help_texts = {
            "microchip_number": _("Optional. Never shown publicly; used only to match reports."),
            "secret_mark": _(
                "A detail only you know (a scar, a spot, a habit). Never shown publicly. "
                "It will help you check that a finder really has your pet."
            ),
            "area_name": _("For example: Trešnjevka, near the Cvjetni market."),
        }
        widgets = {
            "species": forms.RadioSelect,
            "sex": forms.RadioSelect,
            "size": forms.RadioSelect,
            "description": forms.Textarea(attrs={"rows": 4, "maxlength": 2000}),
            "microchip_number": forms.TextInput(attrs={"inputmode": "numeric", "maxlength": 32}),
        }

    def __init__(self, *args, report_type: str, **kwargs):
        self.report_type = report_type
        super().__init__(*args, **kwargs)
        # Model.clean() checks type-specific rules during form validation.
        self.instance.report_type = report_type
        config = TYPE_FIELDS[report_type]
        for name in MODEL_FIELDS:
            if name not in config["show"]:
                del self.fields[name]
        for name in config["show"]:
            self.fields[name].required = name in config["required"]
        self.fields["species"].choices = Species.choices
        if "sex" in self.fields:
            self.fields["sex"].choices = Sex.choices
        if "size" in self.fields:
            self.fields["size"].choices = Size.choices
        if "coat_pattern" in self.fields:
            self.fields["coat_pattern"].choices = CoatPattern.choices
        if "age_band" in self.fields:
            self.fields["age_band"].choices = AgeBand.choices
        if not (settings.FUNDRAISING and report_type in FUNDRAISER_TYPES):
            # Not on the form, so saving never touches a stored value either.
            for name in FUNDRAISING_FIELDS:
                del self.fields[name]
        else:
            self.fields["fundraiser_url"].help_text = _(
                "If you collect money for the animal's care on %(hosts)s, you can link the "
                "collection. The link is public; we never handle money."
            ) % {"hosts": ", ".join(links.fundraiser_hosts())}
        if "description" in self.fields and report_type == ReportType.SPOTTED:
            self.fields["description"].label = _("Short note (optional)")
        if report_type == ReportType.LOST:
            self.fields["event_date"].label = _("Date last seen")
        elif report_type == ReportType.FOUND:
            self.fields["event_date"].label = _("Date found")
        else:
            self.fields["event_date"].label = _("Date seen")
        if "microchip_number" in self.fields and report_type == ReportType.FOUND:
            self.fields["microchip_number"].help_text = _(
                "If a vet or shelter scanned the animal. Never shown publicly."
            )

        instance = kwargs.get("instance")
        if instance is not None and instance.pk:
            local = timezone.localtime(instance.event_at)
            self.initial.setdefault("event_date", local.date())
            self.initial.setdefault("event_time", local.time().replace(second=0, microsecond=0))
            self.initial.setdefault("lat", round(instance.location.y, 6))
            self.initial.setdefault("lng", round(instance.location.x, 6))
            self.initial["has_collar"] = {True: "yes", False: "no"}.get(
                instance.has_collar, "unknown"
            )

    # The posting form shows the required animal fields up front and keeps the
    # optional ones behind "add more details", so a short report is quick.
    @property
    def essential_animal_fields(self):
        return [self[n] for n in ANIMAL_FIELDS if n in self.fields and self.fields[n].required]

    @property
    def extra_animal_fields(self):
        return [self[n] for n in ANIMAL_FIELDS if n in self.fields and not self.fields[n].required]

    @property
    def link_fields(self):
        return [self[n] for n in LINK_FIELDS if n in self.fields]

    def clean_video_url(self):
        return links.clean_video(self.cleaned_data.get("video_url", ""))

    def clean_fundraiser_url(self):
        return links.clean_fundraiser(self.cleaned_data.get("fundraiser_url", ""))

    def clean_donation_iban(self):
        return donations.clean_iban(self.cleaned_data.get("donation_iban", ""))

    def clean_donation_holder(self):
        return " ".join(self.cleaned_data.get("donation_holder", "").split())

    def _clean_donation(self, cleaned):
        if "donation_iban" not in self.fields or self.has_error("donation_iban"):
            return
        iban, holder = cleaned.get("donation_iban"), cleaned.get("donation_holder")
        if iban and not holder:
            self.add_error("donation_holder", _("Add the name of the account holder."))
        elif holder and not iban:
            self.add_error("donation_iban", _("Add the IBAN, or leave the name empty too."))

    def clean_has_collar(self):
        return {"yes": True, "no": False}.get(self.cleaned_data.get("has_collar"))

    def clean_microchip_number(self):
        value = "".join(self.cleaned_data.get("microchip_number", "").split())
        if value and (not value.isdigit() or not 9 <= len(value) <= 15):
            raise ValidationError(_("A microchip number has 9 to 15 digits."))
        return value

    def clean(self):
        cleaned = super().clean()
        for name in UNKNOWN_DEFAULT_FIELDS:
            if name in self.fields and not cleaned.get(name):
                cleaned[name] = "unknown"
        date = cleaned.get("event_date")
        time = cleaned.get("event_time")
        if date and time:
            event_at = timezone.make_aware(datetime.combine(date, time))
            now = timezone.now()
            if event_at > now + timedelta(minutes=30):
                self.add_error("event_date", _("The date and time cannot be in the future."))
            elif event_at < now - timedelta(days=365):
                self.add_error("event_date", _("The date cannot be more than a year ago."))
            cleaned["event_at"] = event_at
        self._clean_location(cleaned)
        self._clean_donation(cleaned)
        return cleaned

    def _fallback_location(self):
        return None

    def _clean_location(self, cleaned):
        lat, lng = cleaned.get("lat"), cleaned.get("lng")
        if lat is None or lng is None:
            fallback = self._fallback_location()
            if fallback is None:
                self.add_error(None, _("Please mark the place on the map."))
                return
            lat, lng = fallback
        south, west, north, east = settings.SERVICE_AREA_BBOX
        if not (south <= lat <= north and west <= lng <= east):
            self.add_error(None, _("The place on the map is outside the area this site covers."))
            return
        cleaned["point"] = make_point(lat, lng)

    def apply_to(self, report: Report) -> Report:
        """Copy cleaned non-model values onto a report instance."""
        report.event_at = self.cleaned_data["event_at"]
        report.location = self.cleaned_data["point"]
        if "has_collar" in self.cleaned_data:
            report.has_collar = self.cleaned_data["has_collar"]
        return report


# Lost and found reports exist to be answered, so their posters must accept
# messages through the site. Spotted reports may stay without contact.
CONTACT_REQUIRED_TYPES = (ReportType.LOST, ReportType.FOUND)
CONTACT_REQUIRED_HELP = _(
    "Required for lost and found reports. People write to you through the site; "
    "your email and phone number are never shown to anyone."
)
CONTACT_REQUIRED_ERROR = _(
    "Lost and found reports need this: being contacted is the point of the post. "
    "Your email and phone number are never shown; people write to you through the site."
)


class ReportCreateForm(HoneypotMixin, ReportDetailsForm):
    photos = MultipleFileField(
        label=_("Photos"),
        required=False,
        widget=MultipleFileInput(attrs={"accept": ACCEPT_ATTR}),
    )
    email = forms.EmailField(
        label=_("Your email"),
        help_text=_(
            "Required. We send you a private link to edit or remove the report. "
            "Never shown publicly."
        ),
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    phone = forms.CharField(
        label=_("Phone (optional)"),
        required=False,
        max_length=32,
        validators=[RegexValidator(r"^\+?[0-9 ()/-]{6,30}$", _("Enter a valid phone number."))],
        help_text=_("Never shown publicly."),
        widget=forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}),
    )
    consent_publish = forms.BooleanField(
        label=_("I agree that the report and photos are published on this site."),
        error_messages={"required": _("We can only publish the report with your consent.")},
    )
    consent_contact = forms.BooleanField(
        label=_(
            "People may contact me through this site about this report "
            "(your address is never shown)."
        ),
        required=False,
    )
    # Honeypot: hidden from people, often filled by bots.
    website = forms.CharField(label=_("Leave this field empty"), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.processed_photos: list[ProcessedPhoto] = []
        if self.report_type in CONTACT_REQUIRED_TYPES:
            # A lost or found report nobody can answer helps nobody.
            field = self.fields["consent_contact"]
            field.required = True
            field.help_text = CONTACT_REQUIRED_HELP
            field.error_messages["required"] = CONTACT_REQUIRED_ERROR

    def clean_photos(self):
        files = self.cleaned_data.get("photos") or []
        self.processed_photos = process_uploads(files, settings.REPORT_MAX_PHOTOS)
        return files

    def _fallback_location(self):
        # No pin (for example JavaScript is off): use the first photo's GPS.
        for photo in self.processed_photos:
            if photo.gps:
                return photo.gps
        return None


class PhotoAddForm(forms.Form):
    """Add photos to an existing report, up to the overall limit."""

    photos = MultipleFileField(
        label=_("Add photos"),
        required=False,
        widget=MultipleFileInput(attrs={"accept": ACCEPT_ATTR}),
    )

    def __init__(self, *args, free_slots: int, **kwargs):
        super().__init__(*args, **kwargs)
        self.free_slots = free_slots
        self.processed_photos: list[ProcessedPhoto] = []

    def clean_photos(self):
        files = self.cleaned_data.get("photos") or []
        if self.free_slots <= 0:
            raise ValidationError(
                _("This report already has %(n)d photos, the most allowed. Remove one first.")
                % {"n": settings.REPORT_MAX_PHOTOS}
            )
        self.processed_photos = process_uploads(files, self.free_slots)
        return files


class LinkRequestForm(forms.Form):
    email = forms.EmailField(
        label=_("Your email"), widget=forms.EmailInput(attrs={"autocomplete": "email"})
    )
    website = forms.CharField(label=_("Leave this field empty"), required=False)


class ReportFilterForm(forms.Form):
    type = forms.ChoiceField(
        label=_("Type"), required=False, choices=[("", _("All types")), *ReportType.choices]
    )
    species = forms.ChoiceField(
        label=_("Animal"), required=False, choices=[("", _("All animals")), *Species.choices]
    )
    scope = forms.ChoiceField(
        label=_("Show"),
        required=False,
        choices=[("active", _("Active only")), ("all", _("Also resolved and expired"))],
    )
    lat = forms.FloatField(required=False, min_value=-90, max_value=90, widget=forms.HiddenInput)
    lng = forms.FloatField(required=False, min_value=-180, max_value=180, widget=forms.HiddenInput)
    km = forms.TypedChoiceField(
        label=_("Within"), required=False, choices=RADIUS_CHOICES, coerce=float, empty_value=None
    )

    def filter(self, qs):
        if not self.is_valid():
            return qs.currently_active()
        data = self.cleaned_data
        qs = qs.currently_active() if data.get("scope") != "all" else qs
        if data.get("type"):
            qs = qs.filter(report_type=data["type"])
        if data.get("species"):
            qs = qs.filter(species=data["species"])
        if self.near_point is not None:
            qs = qs.near(self.near_point, data.get("km") or 5.0)
        return qs

    @property
    def near_point(self):
        data = getattr(self, "cleaned_data", {})
        if data.get("lat") is not None and data.get("lng") is not None:
            return make_point(data["lat"], data["lng"])
        return None
