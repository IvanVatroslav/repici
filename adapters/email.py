"""Email adapter.

Sending goes through Django's email backend API only. Which provider actually
delivers the mail is configured with EMAIL_BACKEND / EMAIL_HOST etc. (SMTP
works with every EU transactional provider; the console backend prints mail in
development). Nothing else in the code calls a mail vendor.
"""

from django.conf import settings
from django.core.mail import EmailMessage
from django.template.loader import render_to_string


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
