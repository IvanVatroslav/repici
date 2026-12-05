import logging

from django.db import DatabaseError
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from . import health
from .models import ONLY_ROW, WorkerHeartbeat

logger = logging.getLogger(__name__)


@never_cache
@require_safe
def health_check(request):
    """For an uptime checker: "ok" with 200, or 503 and one word.

    One query, which also shows that the database answers. Nothing private
    and nothing about the request is read. Not rate-limited: a checker
    calls it every minute."""
    try:
        beat_at = (
            WorkerHeartbeat.objects.filter(pk=ONLY_ROW).values_list("beat_at", flat=True).first()
        )
    except DatabaseError as error:
        logger.warning("Health check: the database did not answer (%s)", type(error).__name__)
        status, word = health.verdict(False, None)
    else:
        since = timezone.now() - beat_at if beat_at else None
        status, word = health.verdict(True, since)
    response = HttpResponse(word, status=status, content_type="text/plain; charset=utf-8")
    response["X-Robots-Tag"] = "noindex"
    return response
