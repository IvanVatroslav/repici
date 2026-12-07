from django import forms
from django.conf import settings
from django.utils.translation import gettext_lazy as _

from core.forms import ErrorSummaryMixin, HoneypotMixin

from .models import VISITOR_REASONS

NOTE_ROWS = 3


class FlagForm(ErrorSummaryMixin, HoneypotMixin, forms.Form):
    """ "Sumnjiv oglas? Javi nam": a reason and a few optional words.

    No email and no name are asked. The note is plain text that only
    moderators read, so the message safety rules do not apply to it.
    """

    reason = forms.ChoiceField(
        label=_("What is wrong with this report?"),
        choices=VISITOR_REASONS,
        widget=forms.RadioSelect,
        error_messages={"required": _("Choose what is wrong with the report.")},
    )
    note = forms.CharField(
        label=_("Anything to add? (optional)"),
        help_text=_(
            "Only our moderators read this. Do not write your name, address or phone number."
        ),
        required=False,
        max_length=settings.FLAG_NOTE_MAX_LENGTH,
        widget=forms.Textarea(
            attrs={"rows": NOTE_ROWS, "maxlength": settings.FLAG_NOTE_MAX_LENGTH}
        ),
    )
    # Honeypot: hidden from people, often filled by bots (same as posting).
    website = forms.CharField(label=_("Leave this field empty"), required=False)
