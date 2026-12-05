"""What waits for a moderator: counted for the admin's front page
(flags/templatetags/waiting_decisions.py) and for the "something waits for
you" email (operations/tasks.py), so both say the same.

A held message always belongs to a reported conversation
(messaging.services.is_held), so the two counts cover all three things that
start a wait (operations/notice.py).
"""

from flags.models import FlagStatus, ReportFlag
from messaging.models import Conversation


def waiting_counts() -> dict[str, int]:
    """Reports with an open flag (visitors' or the site's own) and reported conversations."""
    flagged_reports = (
        ReportFlag.objects.filter(status=FlagStatus.OPEN).values("report_id").distinct().count()
    )
    return {
        "flagged_reports": flagged_reports,
        "reported_conversations": Conversation.objects.filter(is_flagged=True).count(),
    }
