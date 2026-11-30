from django import template
from django.utils.translation import gettext as _

register = template.Library()


@register.filter
def collar_label(value):
    if value is True:
        return _("Yes")
    if value is False:
        return _("No")
    return _("Don't know")
