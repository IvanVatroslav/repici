"""What waits for a moderator, for the admin's front page.

Moderators hear about flags and reported conversations only from the admin
(no email is sent), so the front page counts both.
"""

from django import template

from messaging.models import Conversation

from ..models import FlagStatus, ReportFlag

register = template.Library()


@register.simple_tag
def waiting_decisions() -> dict[str, int]:
    flagged_reports = (
        ReportFlag.objects.filter(status=FlagStatus.OPEN).values("report_id").distinct().count()
    )
    return {
        "flagged_reports": flagged_reports,
        "reported_conversations": Conversation.objects.filter(is_flagged=True).count(),
    }
