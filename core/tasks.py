from datetime import timedelta

from axes.handlers.proxy import AxesProxyHandler
from axes.models import AccessAttempt
from django.conf import settings
from django.utils import timezone

from jobs.queue import periodic

from . import ratelimit
from .dates import SECONDS_PER_HOUR


@periodic("core.purge_expired_cache", every_seconds=SECONDS_PER_HOUR)
def purge_expired_cache() -> None:
    """Expired rate-limit counters (core/ratelimit.py: purge_expired)."""
    ratelimit.purge_expired()


@periodic("core.purge_old_login_attempts", every_seconds=SECONDS_PER_HOUR)
def purge_old_login_attempts() -> None:
    """Admin sign-in records (django-axes) older than AXES_LOG_RETENTION_DAYS.

    The two logs through axes' own code (what `manage.py axes_reset_logs
    --age` and `axes_reset_failure_logs --age` run); both are switched off
    in the settings, so this clears rows from before that. The attempt rows
    the lockout counts have no such command, so they go by the same age
    here. An attempt row's time is its latest wrong password, so a lockout
    in progress is left alone while the retention is longer than the
    cool-off (days against ADMIN_LOGIN_COOLOFF_SECONDS)."""
    days = settings.AXES_LOG_RETENTION_DAYS
    AxesProxyHandler.reset_logs(age_days=days)
    AxesProxyHandler.reset_failure_logs(age_days=days)
    cutoff = timezone.now() - timedelta(days=days)
    AccessAttempt.objects.filter(attempt_time__lte=cutoff).delete()
