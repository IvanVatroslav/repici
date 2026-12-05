"""Form pieces shared by several apps."""

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


class ErrorSummaryMixin:
    """``error_summary`` for reports/templates/reports/_error_summary.html.

    Every error of the form, in field order, each with the id of the element
    it is about: the field's input, or ``summary_form_anchor`` for an error
    about the whole form. The posting form has its own order
    (reports.forms.ReportForm.error_summary).
    """

    summary_form_anchor = ""

    @property
    def error_summary(self) -> list[dict]:
        items = [
            {"anchor": self.summary_form_anchor, "message": message}
            for message in self.non_field_errors()
        ]
        for bound in self:
            anchor = bound.id_for_label or bound.auto_id
            items += [{"anchor": anchor, "message": message} for message in bound.errors]
        return items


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
