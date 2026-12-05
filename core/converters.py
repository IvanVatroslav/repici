"""Path converters for the ids in the site's addresses.

Each accepts exactly the alphabet and length the code generates, so a
malformed id (a NUL byte, a slash, a thousand characters) is a 404 before
any query runs. ``<str:...>`` let a NUL byte through to Postgres, which
refused it with an error page.

Registered once, when this module is first imported; every app's urls.py
imports it. Django's own ``register_converter`` does the work.
"""

from django.urls import register_converter

from alerts.models import SUBSCRIPTION_ID_LENGTH
from messaging.models import CONVERSATION_ID_LENGTH
from reports.models import PUBLIC_ID_ALPHABET, PUBLIC_ID_LENGTH

# Message ids are bigint primary keys (at most 19 digits); 18 digits always fit.
MESSAGE_ID_MAX_DIGITS = 18


def _id_regex(length: int) -> str:
    return f"[{PUBLIC_ID_ALPHABET}]{{{length}}}"


class _TextIdConverter:
    regex = ""

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value


class ReportIdConverter(_TextIdConverter):
    regex = _id_regex(PUBLIC_ID_LENGTH)


class ConversationIdConverter(_TextIdConverter):
    regex = _id_regex(CONVERSATION_ID_LENGTH)


class SubscriptionIdConverter(_TextIdConverter):
    regex = _id_regex(SUBSCRIPTION_ID_LENGTH)


class MessageIdConverter:
    regex = f"[0-9]{{1,{MESSAGE_ID_MAX_DIGITS}}}"

    def to_python(self, value: str) -> int:
        return int(value)

    def to_url(self, value: int) -> str:
        return str(value)


register_converter(ReportIdConverter, "report_id")
register_converter(ConversationIdConverter, "conversation_id")
register_converter(SubscriptionIdConverter, "subscription_id")
register_converter(MessageIdConverter, "message_id")
