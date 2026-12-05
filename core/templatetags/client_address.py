"""The visitor's address as the site sees it, for the admin's front page.

A moderator compares it with their real address to check NUM_PROXIES after
deploying (README, "Deploying behind a proxy").
"""

from django import template

from core.net import client_ip

register = template.Library()


@register.simple_tag(takes_context=True)
def seen_address(context) -> str:
    return client_ip(context["request"])
