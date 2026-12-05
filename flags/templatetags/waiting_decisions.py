"""What waits for a moderator, for the admin's front page.

The same counts as the "something waits for you" email to OPERATOR_EMAIL
(operations/waiting.py), so the email and the page agree.
"""

from django import template

from operations.waiting import waiting_counts

register = template.Library()


@register.simple_tag
def waiting_decisions() -> dict[str, int]:
    return waiting_counts()
