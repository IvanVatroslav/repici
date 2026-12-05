"""Error alerts to OPERATOR_EMAIL: what broke and where, never with what.

One logging handler on the root logger (core/settings.py, LOGGING) emails
three kinds of record:

* an unhandled error in a request: Django logs it to ``django.request``
  with the request and the exception;
* a job that failed for good (jobs/queue.py);
* a periodic task that raised (jobs/management/commands/run_worker.py).

The last two name themselves with ``extra={"alert_source": ...}``. Every
other record is left to the server log.

The email carries the time, the request's route name or the task's name,
the exception's class and the traceback's file, line and function names.
Never the exception's message (a database error quotes the values it was
given), the path or query string (owner links carry tokens in the path),
form values, cookies, headers, addresses or local variables: the full
detail stays in the server log. Why not Django's AdminEmailHandler:
docs/DECISIONS.md.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

# One email per distinct error in this window (the class and the innermost
# frame inside the project).
ALERT_WINDOW_SECONDS = 3600
ALERT_SOURCE = "alert_source"
LIMIT_SCOPE = "operator-error-alert"


@dataclass(frozen=True)
class Frame:
    file: str
    line: int
    function: str


@dataclass(frozen=True)
class ErrorAlert:
    when: datetime
    what: str
    error_class: str
    frames: tuple[Frame, ...]
    project_frame: Frame | None


def _shown_path(filename: str, base_dir: Path) -> tuple[str, bool]:
    """The file as the email names it, and whether it is the project's own code."""
    path = Path(filename)
    parts = path.parts
    if "site-packages" in parts:
        index = len(parts) - 1 - parts[::-1].index("site-packages")
        return "/".join(parts[index + 1 :]), False
    try:
        return path.resolve().relative_to(base_dir.resolve()).as_posix(), True
    except ValueError:
        return path.name, False


def route_of_request(resolver_match) -> str:
    """A request's name for the email: the route's name (or its view's
    dotted path when it has none), never the path that was asked for."""
    if resolver_match is None:
        return "request (no route)"
    return f"request {resolver_match.view_name}"


def describe(when: datetime, what: str, exc_info, base_dir: Path) -> ErrorAlert:
    """The parts of an error that may leave the server."""
    error_type, _error, trace = exc_info if exc_info else (None, None, None)
    frames, project_frame = [], None
    while trace is not None:
        code = trace.tb_frame.f_code
        file, own = _shown_path(code.co_filename, base_dir)
        frame = Frame(file, trace.tb_lineno, code.co_name)
        frames.append(frame)
        if own:
            project_frame = frame  # the innermost one wins
        trace = trace.tb_next
    error_class = (
        f"{error_type.__module__}.{error_type.__qualname__}" if error_type else "(no exception)"
    )
    return ErrorAlert(when, what, error_class, tuple(frames), project_frame)


def same_error_key(alert: ErrorAlert) -> str:
    """Errors with this key are one error: at most one email per window."""
    where = alert.project_frame or (alert.frames[-1] if alert.frames else None)
    if where is None:
        return f"{alert.error_class}|{alert.what}"
    return f"{alert.error_class}|{where.file}:{where.line}:{where.function}"


def alert_subject(alert: ErrorAlert) -> str:
    return f"{alert.error_class.rsplit('.', 1)[-1]} · {alert.what}"


def alert_text(alert: ErrorAlert) -> str:
    """The email's body, in Croatian labels like the admin."""
    from django.utils.translation import gettext as _

    lines = [
        _("Something broke on the site."),
        "",
        f"{_('When')}: {alert.when:%Y-%m-%d %H:%M:%S %Z}",
        f"{_('Where')}: {alert.what}",
        f"{_('Error')}: {alert.error_class}",
        "",
        _("Traceback (innermost last):"),
    ]
    lines += [f"  {frame.file}:{frame.line} {frame.function}" for frame in alert.frames]
    if not alert.frames:
        lines.append("  " + _("(none)"))
    lines += [
        "",
        _("The error's message and the request's details are only in the server log."),
        _("The same error is emailed at most once an hour."),
    ]
    return "\n".join(lines) + "\n"


def _what(record: logging.LogRecord) -> str | None:
    source = getattr(record, ALERT_SOURCE, None)
    if source:
        return str(source)
    request = getattr(record, "request", None)
    if request is not None and record.exc_info:
        return route_of_request(getattr(request, "resolver_match", None))
    return None


class OperatorAlertHandler(logging.Handler):
    """Emails the records described above to OPERATOR_EMAIL.

    Errors inside the handler (a mail server that is down, a database that
    does not answer the limiter) go to the server log through logging's own
    ``handleError``: the error that was being reported is there already.
    """

    def emit(self, record: logging.LogRecord) -> None:
        from django.conf import settings

        if not settings.OPERATOR_EMAIL:
            return
        what = _what(record)
        if what is None:
            return
        try:
            self._send_once(record, what)
        except Exception:
            self.handleError(record)

    def _send_once(self, record: logging.LogRecord, what: str) -> None:
        from django.conf import settings
        from django.utils import timezone, translation

        from adapters.email import send_templated
        from core import ratelimit

        when = timezone.localtime(datetime.fromtimestamp(record.created, tz=UTC))
        alert = describe(when, what, record.exc_info, Path(settings.BASE_DIR))
        key = same_error_key(alert)
        if ratelimit.is_limited(LIMIT_SCOPE, key, 1, ALERT_WINDOW_SECONDS):
            return
        ratelimit.record(LIMIT_SCOPE, key, ALERT_WINDOW_SECONDS)
        with translation.override(settings.LANGUAGE_CODE):
            send_templated(
                settings.OPERATOR_EMAIL,
                "emails/error_alert_subject.txt",
                "emails/error_alert.txt",
                {"subject": alert_subject(alert), "text": alert_text(alert)},
            )
