from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.utils.translation import gettext_lazy as _

from . import safety

BLOCKED_CONTENT_MESSAGE = _(
    "Please remove the link or bank account number from your message. To protect "
    "people from scams, messages cannot contain links or account numbers (IBAN). "
    "You can write a phone number if you want to arrange a meeting."
)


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
        widget=forms.Textarea(attrs={"rows": 5, "maxlength": settings.MESSAGE_MAX_LENGTH}),
    )


class ContactForm(forms.Form):
    """The "Contact the poster" form on a report page. No account needed."""

    message = _body_field(_("Your message"))
    email = forms.EmailField(
        label=_("Your email"),
        help_text=_(
            "Required. We email you a private link to the conversation, where the "
            "replies appear. The other person never sees your address."
        ),
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    first_name = forms.CharField(
        label=_("Your first name (optional)"),
        required=False,
        max_length=40,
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
        error_messages={"required": _("We can only pass on your message with your consent.")},
    )
    # Honeypot: hidden from people, often filled by bots (same as posting).
    website = forms.CharField(label=_("Leave this field empty"), required=False)

    def clean_message(self):
        return clean_body(self.cleaned_data.get("message"))

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise ValidationError(_("This form could not be sent."), code="honeypot")
        return ""


class ReplyForm(forms.Form):
    body = _body_field(_("Your reply"))

    def clean_body(self):
        return clean_body(self.cleaned_data.get("body"))


class FlagForm(forms.Form):
    reason = forms.CharField(
        label=_("What is wrong? (optional)"),
        required=False,
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 2, "maxlength": 1000}),
    )
