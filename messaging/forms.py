from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.utils.translation import gettext_lazy as _

from core.forms import ErrorSummaryMixin, HoneypotMixin
from reports.images import ACCEPT_ATTR, ProcessedPhoto, process_upload

from . import risk, safety
from .models import FIRST_NAME_MAX_LENGTH, FLAG_REASON_MAX_LENGTH

# A FileField takes one file: a message carries at most one photo.
MESSAGE_MAX_PHOTOS = 1
MESSAGE_ROWS = 5
FLAG_REASON_ROWS = 2

BLOCKED_CONTENT_MESSAGE = _(
    "Please remove the link or bank account number from your message. To protect "
    "people from scams, messages cannot contain links or account numbers (IBAN). "
    "You can write a phone number if you want to arrange a meeting."
)
AUTHORITY_NAME_MESSAGE = _(
    "Write your own first name. Names of offices and organisations are not "
    "accepted, because we cannot check who is writing."
)
MIXED_ALPHABETS_MESSAGE = _("Write your first name in one alphabet.")


def clean_body(value: str) -> str:
    value = (value or "").strip()
    if not value:
        raise ValidationError(_("Write a message."))
    if safety.blocked_reasons(value):
        raise ValidationError(BLOCKED_CONTENT_MESSAGE, code="blocked_content")
    return value


def _body_field(label):
    return forms.CharField(
        label=label,
        max_length=settings.MESSAGE_MAX_LENGTH,
        # The same words as an empty message after trimming (clean_body).
        error_messages={"required": _("Write a message.")},
        widget=forms.Textarea(
            attrs={"rows": MESSAGE_ROWS, "maxlength": settings.MESSAGE_MAX_LENGTH}
        ),
    )


class MessagePhotoMixin(forms.Form):
    """One optional photo with a message, through the report photo pipeline.

    ``processed_photo`` holds the re-encoded photo (no metadata) of a valid
    form, or None. Bind the form with ``request.FILES``.
    """

    photo = forms.FileField(
        label=_("Photo (optional)"),
        required=False,
        help_text=_(
            "One photo. Only the two of you can see it, and the site's moderators "
            "when they check a conversation."
        ),
        widget=forms.FileInput(attrs={"accept": ACCEPT_ATTR}),
    )
    # The picker's limit (messaging/_photo_field.html), the same as the server's.
    max_photos = MESSAGE_MAX_PHOTOS

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.processed_photo: ProcessedPhoto | None = None

    def clean_photo(self):
        upload = self.cleaned_data.get("photo")
        if upload:
            self.processed_photo = process_upload(upload)
        return upload


class ContactForm(ErrorSummaryMixin, HoneypotMixin, MessagePhotoMixin):
    """The "Contact the poster" form on a report page. No account needed."""

    # An error about the whole form (messaging/views.py) is about the message.
    summary_form_anchor = "id_message"

    message = _body_field(_("Your message"))
    email = forms.EmailField(
        label=_("Your email"),
        help_text=_(
            "Required. We email you a private link to the conversation, where the "
            "replies appear. The other person never sees your address."
        ),
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
        error_messages={
            "required": _("Enter your email address."),
            "invalid": _("Enter a whole email address, such as ime@primjer.hr."),
        },
    )
    first_name = forms.CharField(
        label=_("Your first name (optional)"),
        required=False,
        max_length=FIRST_NAME_MAX_LENGTH,
        validators=[
            RegexValidator(
                r"^[^\d@/:<>]*$", _("Use just a first name, without numbers or addresses.")
            )
        ],
        widget=forms.TextInput(attrs={"autocomplete": "given-name"}),
    )
    consent = forms.BooleanField(
        label=_(
            "I agree that my message and email address are stored to pass messages "
            "between me and the person who posted the report."
        ),
        error_messages={"required": _("Tick that you agree, so that we can pass on your message.")},
    )
    # Honeypot: hidden from people, often filled by bots (same as posting).
    website = forms.CharField(label=_("Leave this field empty"), required=False)

    def clean_message(self):
        return clean_body(self.cleaned_data.get("message"))

    def clean_first_name(self):
        name = (self.cleaned_data.get("first_name") or "").strip()
        if risk.poses_as_authority(name, settings.SITE_NAME):
            raise ValidationError(AUTHORITY_NAME_MESSAGE, code="authority_name")
        if risk.mixes_alphabets(name):
            raise ValidationError(MIXED_ALPHABETS_MESSAGE, code="mixed_alphabets")
        return name


class ReplyForm(MessagePhotoMixin):
    body = _body_field(_("Your reply"))

    def clean_body(self):
        return clean_body(self.cleaned_data.get("body"))


class FlagForm(forms.Form):
    reason = forms.CharField(
        label=_("What is wrong? (optional)"),
        required=False,
        max_length=FLAG_REASON_MAX_LENGTH,
        widget=forms.Textarea(
            attrs={"rows": FLAG_REASON_ROWS, "maxlength": FLAG_REASON_MAX_LENGTH}
        ),
    )
