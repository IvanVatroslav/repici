"""Form pieces shared by several apps."""

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


class HoneypotMixin:
    """Checks a ``website`` honeypot field that people leave empty.

    The form declares the field itself (so its place in the form stays where
    the form puts it). A filled-in field is a form error with code
    ``honeypot``, which views can recognise with ``is_honeypot_hit``.
    """

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise ValidationError(_("This form could not be sent."), code="honeypot")
        return ""

    @property
    def is_honeypot_hit(self) -> bool:
        return any(e.code == "honeypot" for e in self.errors.as_data().get("website", []))
