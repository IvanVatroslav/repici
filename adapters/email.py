"""Email adapter.

Sending goes through Django's email backend API only. Which provider actually
delivers the mail is configured with EMAIL_BACKEND / EMAIL_HOST etc. (SMTP
works with every EU transactional provider; the console backend prints mail in
development). Nothing else in the code calls a mail vendor.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from django.conf import settings
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.utils import translation


@dataclass(frozen=True)
class Email:
    """One email to one address, before it is rendered."""

    to: str
    subject_template: str
    body_template: str
    context: dict
    headers: dict[str, str] = field(default_factory=dict)


def send_in_language(language: str, compose: Callable[[], Email]) -> None:
    """Build and send one email to a visitor, all of it in ``language``.

    ``compose`` runs inside ``translation.override``, so everything it builds
    follows the recipient's language: addresses from ``reverse`` (under
    /en/ in English), ``PublicReport`` objects (``to_public`` fixes their
    addresses and labels when it runs), labels, the subject, the body and
    the headers. Build nothing for the email before calling this. An unknown
    ``language`` raises LookupError. Emails to the person who runs the site
    (operations/) do not come here: they are always Croatian.
    """
    with translation.override(translation.get_supported_language_variant(language)):
        email = compose()
        send_templated(
            email.to,
            email.subject_template,
            email.body_template,
            email.context,
            headers=email.headers,
        )


def send_templated(
    to: str,
    subject_template: str,
    body_template: str,
    context: dict | None = None,
    *,
    headers: dict[str, str] | None = None,
) -> None:
    """Render a subject and a plain-text body and send them to one address.

    ``headers`` adds extra header lines (for example ``List-Unsubscribe``).
    Django refuses a header value with a line break (BadHeaderError), so a
    header cannot be used to inject another one.
    """
    extra = {"Auto-Submitted": "auto-generated", **(headers or {})}
    ctx = {
        "site_name": settings.SITE_NAME,
        "site_url": settings.SITE_URL,
        # Named by every email that says "do not reply" (emails/_write_to_us.txt).
        "contact_email": settings.CONTACT_EMAIL,
    }
    ctx.update(context or {})
    subject = " ".join(render_to_string(subject_template, ctx).split())
    body = render_to_string(body_template, ctx)
    message = EmailMessage(
        subject=subject,
        body=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[to],
        headers=extra,
    )
    message.send(fail_silently=False)
