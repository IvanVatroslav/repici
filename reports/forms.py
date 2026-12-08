from datetime import datetime, timedelta

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext, pgettext_lazy

from contacts import phones
from core.characters import is_ascii_digits
from core.forms import ErrorSummaryMixin, HoneypotMixin

from . import donations, links, public_text
from .geo import COORDINATE_DECIMALS, LATITUDE_LIMIT, LONGITUDE_LIMIT, make_point
from .images import ACCEPT_ATTR, ProcessedPhoto, process_upload
from .models import (
    DESCRIPTION_MAX_LENGTH,
    FUNDRAISER_TYPES,
    MICROCHIP_MAX_LENGTH,
    AgeBand,
    CoatPattern,
    Colour,
    Report,
    ReportType,
    Sex,
    Size,
    Species,
    photo_required,
)

COLLAR_CHOICES = [("unknown", _("Don't know")), ("yes", _("Yes")), ("no", _("No"))]
RADIUS_CHOICES = [("1", "1 km"), ("2", "2 km"), ("5", "5 km"), ("10", "10 km"), ("25", "25 km")]
# The list's radius around a chosen place when no distance was chosen.
DEFAULT_NEAR_KM = 5.0
# Room for the spaces people type in an IBAN; it is stored without them.
IBAN_INPUT_MAX_LENGTH = 40
MICROCHIP_MIN_DIGITS = 9
MICROCHIP_MAX_DIGITS = 15
DESCRIPTION_ROWS = 4
# How far after the server's now an event may be dated, and how long before it.
EVENT_FUTURE_TOLERANCE = timedelta(minutes=30)
EVENT_MAX_AGE = timedelta(days=365)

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
            "is_dead",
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
        "show": ["is_dead", "species", "description", "colours", "has_collar", "area_name"],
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
    "is_dead",
]


# Fields describing the animal, in the order the form shows them. "is_dead"
# has its own place in plain sight (reports/_dead_field.html).
ANIMAL_FIELDS = [name for name in MODEL_FIELDS if name not in ("area_name", "is_dead")]

# Optional public extras: the video link (reports/links.py) and, only while
# FUNDRAISING is on and only on lost and found reports, the fundraiser link
# and the donation IBAN with its holder (reports/donations.py).
FUNDRAISING_FIELDS = ["fundraiser_url", "donation_iban", "donation_holder"]
LINK_FIELDS = ["video_url", *FUNDRAISING_FIELDS]

# The order of the posting page (create.html), for the error summary.
SUMMARY_ORDER = [
    "photos",
    "__all__",
    "lat",
    "lng",
    "area_name",
    "event_date",
    "event_time",
    *ANIMAL_FIELDS,
    "email",
    "consent_publish",
    "consent_contact",
    "nearby_finds",
    "phone",
    "show_phone",
    *LINK_FIELDS,
]

# Optional choice fields that fall back to "unknown" when left empty.
UNKNOWN_DEFAULT_FIELDS = ("sex", "coat_pattern", "size", "age_band")


# Specific messages for a missing value, in place of Django's generic
# "This field is required.", so the summary at the top of the form says what
# to do (reports/templates/reports/_error_summary.html).
REQUIRED_MESSAGES = {
    "species": _("Choose: cat, dog or other animal."),
    "colours": _("Choose at least one colour."),
    "event_date": _("Enter the date."),
    "event_time": _("Enter roughly what time it was."),
    "email": _("Enter your email address."),
}

# Why a public free-text field refused a text (reports/public_text.py), and
# where that thing belongs instead.
# "The animal has, sadly, died": a sighting and the edit page never ask for a
# photo, so only the posting form of a report that needs one says it stops
# being required.
DEAD_HELP = _(
    "The report will say so plainly, so an owner can stop searching. Its photos "
    "are shown only on its own page, to those who choose to see them."
)
DEAD_HELP_PHOTO_OPTIONAL = _(
    "The report will say so plainly, so an owner can stop searching. Its photos "
    "are shown only on its own page, to those who choose to see them, and a "
    "photo is not required."
)
PUBLIC_TEXT_LINK = _(
    "Links cannot be published here. A video link goes in the “Video link” field; "
    "people can write to you through the site."
)
PUBLIC_TEXT_IBAN = _(
    "Bank account numbers cannot be published here. People can write to you through the site."
)
PUBLIC_TEXT_IBAN_WITH_FIELD = _(
    "Bank account numbers cannot be published here. An IBAN goes in the “IBAN for donations” "
    "field; people can write to you through the site."
)
PUBLIC_TEXT_PHONE = _(
    "Phone numbers cannot be published here. Enter yours in the “Phone” field and tick "
    "“Show my number on the report and the poster”."
)
PUBLIC_TEXT_EMAIL = _(
    "Email addresses cannot be published here. Remove the address: people can write to you "
    "through the site without seeing it."
)
PUBLIC_TEXT_HANDLE = _(
    "User names such as @name cannot be published here. Remove the name: people can write to "
    "you through the site."
)
PUBLIC_TEXT_SITE = _(
    "Text that names this site or speaks for its moderators cannot be published here. "
    "Describe the animal in your own words."
)


def process_uploads(files, max_count: int, required: bool = True) -> list[ProcessedPhoto]:
    """Validate and process uploaded photos; duplicates in one upload are dropped."""
    if not files and not required:
        return []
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
        label=_("Time"),
        help_text=_("Approximate is fine."),
        widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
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
        max_length=IBAN_INPUT_MAX_LENGTH,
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
            "is_dead": _("The animal has, sadly, died"),
        }
        help_texts = {
            "microchip_number": _(
                "Optional. Never shown publicly; only the site's moderators can see it."
            ),
            "secret_mark": _(
                "A detail only you know (a scar, a spot, a habit). Never shown publicly. "
                "It will help you check that a finder really has your pet."
            ),
            "area_name": _(
                "For example: Trešnjevka, near the Cvjetni market. If you leave it empty, "
                "we fill in the city district from the place on the map."
            ),
            "is_dead": DEAD_HELP,
        }
        widgets = {
            "species": forms.RadioSelect,
            "sex": forms.RadioSelect,
            "size": forms.RadioSelect,
            "description": forms.Textarea(
                attrs={"rows": DESCRIPTION_ROWS, "maxlength": DESCRIPTION_MAX_LENGTH}
            ),
            "microchip_number": forms.TextInput(
                attrs={"inputmode": "numeric", "maxlength": MICROCHIP_MAX_LENGTH}
            ),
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
        for name, message in REQUIRED_MESSAGES.items():
            if name in self.fields:
                self.fields[name].error_messages["required"] = message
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
            ) % {"hosts": links.hosts_text()}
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
            self.initial.setdefault("lat", round(instance.location.y, COORDINATE_DECIMALS))
            self.initial.setdefault("lng", round(instance.location.x, COORDINATE_DECIMALS))
            self.initial["has_collar"] = {True: "yes", False: "no"}.get(
                instance.has_collar, "unknown"
            )

    @property
    def error_summary(self) -> list[dict]:
        """Every error, in the order the posting page shows its fields, for the
        box at the top: the message and the id of the element it is about."""
        items = []
        for name in SUMMARY_ORDER + [n for n in self.fields if n not in SUMMARY_ORDER]:
            if name == "__all__":
                # The only errors about the whole form are about the place on the map.
                items += [{"anchor": "picker-map", "message": m} for m in self.non_field_errors()]
            elif name in self.fields:
                bound = self[name]
                anchor = bound.id_for_label or bound.auto_id
                items += [{"anchor": anchor, "message": m} for m in bound.errors]
        return items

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
        holder = donations.clean_holder(self.cleaned_data.get("donation_holder", ""))
        return self._publishable(holder)

    def clean_name(self):
        return self._publishable(self.cleaned_data.get("name", ""))

    def clean_description(self):
        return self._publishable(self.cleaned_data.get("description", ""))

    def clean_area_name(self):
        return self._publishable(self.cleaned_data.get("area_name", ""))

    def _publishable(self, text: str) -> str:
        """The text of a public field, or a ValidationError saying what it may
        not hold and where that belongs (reports/public_text.py)."""
        if public_text.poses_as_site(text, settings.SITE_NAME):
            raise ValidationError(PUBLIC_TEXT_SITE, code="public_text_site")
        reasons = public_text.refused_reasons(text)
        if not reasons:
            return text
        # The IBAN field is on the form only while fundraising is on.
        iban = PUBLIC_TEXT_IBAN_WITH_FIELD if "donation_iban" in self.fields else PUBLIC_TEXT_IBAN
        message = {
            "url": PUBLIC_TEXT_LINK,
            "iban": iban,
            "email": PUBLIC_TEXT_EMAIL,
            "handle": PUBLIC_TEXT_HANDLE,
            "phone": PUBLIC_TEXT_PHONE,
        }[reasons[0]]
        raise ValidationError(message, code=f"public_text_{reasons[0]}")

    def _clean_donation(self, cleaned):
        if "donation_iban" not in self.fields:
            return
        if self.has_error("donation_iban") or self.has_error("donation_holder"):
            return  # one message per problem: the field's own error says it
        iban, holder = cleaned.get("donation_iban"), cleaned.get("donation_holder")
        if iban and not holder:
            self.add_error("donation_holder", _("Add the name of the account holder."))
        elif holder and not iban:
            self.add_error("donation_iban", _("Add the IBAN, or leave the name empty too."))

    def clean_has_collar(self):
        return {"yes": True, "no": False}.get(self.cleaned_data.get("has_collar"))

    def clean_microchip_number(self):
        value = "".join(self.cleaned_data.get("microchip_number", "").split())
        # Plain 0 to 9 only: a chip reader shows nothing else, and reports
        # are matched on this number as text.
        if value and (
            not is_ascii_digits(value)
            or not MICROCHIP_MIN_DIGITS <= len(value) <= MICROCHIP_MAX_DIGITS
        ):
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
            if event_at > now + EVENT_FUTURE_TOLERANCE:
                self.add_error("event_date", _("The date and time cannot be in the future."))
            elif event_at < now - EVENT_MAX_AGE:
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

    def saved_fields(self) -> list[str]:
        """The report's columns an edit writes (``save(update_fields=...)``):
        the fields on this form and what ``apply_to`` sets, never the status
        or the dates of the report's lifecycle."""
        columns = {field.name for field in Report._meta.concrete_fields}
        on_form = {name for name in self.fields if name in columns}
        return sorted(on_form | {"event_at", "location", "has_collar", "updated_at"})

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
    "your email address is never shown to anyone."
)
CONTACT_REQUIRED_ERROR = _("Tick that people may get in touch with you through the site.")


class PhoneFields(forms.Form):
    """The poster's phone and the choice to show it publicly.

    Used on the posting form and, for the owner, on the edit page. The number
    is read with libphonenumber (contacts/phones.py) and stored in E.164
    form. Showing it is off unless ticked, and needs a number.
    """

    phone = forms.CharField(
        label=_("Phone (optional)"),
        required=False,
        max_length=phones.MAX_INPUT_LENGTH,
        help_text=_("Hidden unless you tick the box below."),
        widget=forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}),
    )
    show_phone = forms.BooleanField(
        label=_("Show my number on the report and the poster"),
        required=False,
        help_text=_(
            "Anyone who opens the report or sees the poster will be able to call you, "
            "scammers included. The number appears once you open the link in the email we "
            "send you. Without the tick your number is never shown."
        ),
    )

    def clean_phone(self):
        return phones.clean(self.cleaned_data.get("phone", ""))

    def clean(self):
        cleaned = super().clean()
        check_show_phone(self, cleaned)
        return cleaned


def check_show_phone(form, cleaned) -> None:
    """Showing the number needs a number (an unreadable one has its own error)."""
    if cleaned.get("show_phone") and not cleaned.get("phone") and not form.has_error("phone"):
        form.add_error("show_phone", _("Enter your phone number, or untick showing it."))


class NearbyFindsFields(forms.Form):
    """The owner of a lost report asks to hear about finds nearby (alerts/nearby.py).

    On the posting form and the edit page; optional and off unless ticked.
    """

    nearby_finds = forms.BooleanField(
        label=_("Email me when someone nearby reports a found or spotted animal of the same kind"),
        required=False,
        help_text=_(
            "Only while the report is active, and once you have opened the link in the "
            "email we send you. Reports close together come in one email, and every "
            "email has a link that stops them."
        ),
    )


class ReportCreateForm(HoneypotMixin, ReportDetailsForm):
    # The phone and "show my number" (PhoneFields), declared here too so the
    # form keeps one field order and one error list.
    phone = PhoneFields.base_fields["phone"]
    show_phone = PhoneFields.base_fields["show_phone"]
    nearby_finds = NearbyFindsFields.base_fields["nearby_finds"]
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
        error_messages={"invalid": _("Enter a whole email address, such as ime@primjer.hr.")},
    )
    consent_publish = forms.BooleanField(
        label=_("I agree that the report and photos are published on this site."),
        error_messages={
            "required": _("Tick that you agree to the report and photos being published.")
        },
    )
    consent_contact = forms.BooleanField(
        label=_("People may get in touch with me through the site (my address is never shown)."),
        required=False,
    )
    # Honeypot: hidden from people, often filled by bots.
    website = forms.CharField(label=_("Leave this field empty"), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.processed_photos: list[ProcessedPhoto] = []
        # Before the tick is read: the page's label (a found animal no longer
        # alive needs no photo, which the help text says).
        self.photos_required = photo_required(self.report_type, False)
        if "is_dead" in self.fields and self.photos_required:
            self.fields["is_dead"].help_text = DEAD_HELP_PHOTO_OPTIONAL
        if not self.is_bound:
            # A fresh form starts at now, Zagreb time: most reports are posted
            # soon after, and changing a prefilled value is quicker than typing.
            now = timezone.localtime()
            self.initial.setdefault("event_date", now.date())
            self.initial.setdefault("event_time", now.time().replace(second=0, microsecond=0))
        if self.report_type != ReportType.LOST:
            del self.fields["nearby_finds"]
        if self.report_type in CONTACT_REQUIRED_TYPES:
            # A lost or found report nobody can answer helps nobody.
            field = self.fields["consent_contact"]
            field.required = True
            field.help_text = CONTACT_REQUIRED_HELP
            field.error_messages["required"] = CONTACT_REQUIRED_ERROR
        else:
            self.fields["consent_contact"].help_text = _(
                "Tick it if you want the owner to be able to ask you where exactly you saw it."
            )

    @property
    def is_extra_detail_used(self) -> bool:
        """After a submit: a field behind "add more details" has an error or a
        value, so the page opens that section (and only then: open, it doubles
        the page)."""
        folded = [*self.extra_animal_fields, self["phone"], self["show_phone"], *self.link_fields]
        return any(f.errors or f.data not in (None, "", [], False, "unknown") for f in folded)

    def clean_photos(self):
        files = self.cleaned_data.get("photos") or []
        # "is_dead" is a model field, so it is cleaned before the photos.
        required = photo_required(self.report_type, bool(self.cleaned_data.get("is_dead")))
        self.processed_photos = process_uploads(
            files, settings.REPORT_MAX_PHOTOS, required=required
        )
        return files

    clean_phone = PhoneFields.clean_phone

    def clean(self):
        cleaned = super().clean()
        check_show_phone(self, cleaned)
        return cleaned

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


class LinkRequestForm(ErrorSummaryMixin, forms.Form):
    email = forms.EmailField(
        label=_("Your email"),
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
        error_messages={
            "required": REQUIRED_MESSAGES["email"],
            "invalid": _("Enter a whole email address, such as ime@primjer.hr."),
        },
    )
    website = forms.CharField(label=_("Leave this field empty"), required=False)


class ReportFilterForm(forms.Form):
    # Plural: the filter picks many reports, of animals of either gender.
    type = forms.ChoiceField(
        label=_("Type"),
        required=False,
        choices=[
            ("", _("All types")),
            (ReportType.LOST, pgettext_lazy("filter", "Lost")),
            (ReportType.FOUND, pgettext_lazy("filter", "Found")),
            (ReportType.SPOTTED, pgettext_lazy("filter", "Spotted")),
        ],
        # A row of chips above the folded filters (reports/_filters.html);
        # "All types" is the chosen chip before anything is picked.
        widget=forms.RadioSelect,
        initial="",
    )
    species = forms.ChoiceField(
        label=_("Animal"), required=False, choices=[("", _("All animals")), *Species.choices]
    )
    scope = forms.ChoiceField(
        label=_("Report status"),
        required=False,
        choices=[("active", _("Active only")), ("all", _("Also resolved and expired"))],
    )
    lat = forms.FloatField(
        required=False,
        min_value=-LATITUDE_LIMIT,
        max_value=LATITUDE_LIMIT,
        widget=forms.HiddenInput,
    )
    lng = forms.FloatField(
        required=False,
        min_value=-LONGITUDE_LIMIT,
        max_value=LONGITUDE_LIMIT,
        widget=forms.HiddenInput,
    )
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
            qs = qs.near(self.near_point, data.get("km") or DEFAULT_NEAR_KM)
        return qs

    @property
    def near_point(self):
        data = getattr(self, "cleaned_data", {})
        if data.get("lat") is not None and data.get("lng") is not None:
            return make_point(data["lat"], data["lng"])
        return None
