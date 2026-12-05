from datetime import timedelta

from django import template
from django.utils import timezone
from django.utils.timesince import timesince
from django.utils.translation import gettext as _
from django.utils.translation import npgettext_lazy

from reports import codes

register = template.Library()

# Units for "how long ago": Croatian "prije" takes the genitive ("prije
# 1 sata", "prije 5 sati"), which Django's own timesince words do not have.
AGO_UNITS = {
    "year": npgettext_lazy("ago", "%(num)d year", "%(num)d years", "num"),
    "month": npgettext_lazy("ago", "%(num)d month", "%(num)d months", "num"),
    "week": npgettext_lazy("ago", "%(num)d week", "%(num)d weeks", "num"),
    "day": npgettext_lazy("ago", "%(num)d day", "%(num)d days", "num"),
    "hour": npgettext_lazy("ago", "%(num)d hour", "%(num)d hours", "num"),
    "minute": npgettext_lazy("ago", "%(num)d minute", "%(num)d minutes", "num"),
}


@register.filter
def looks_like_code(path):
    """Whether a not-found address was probably a mistyped report code (reports/codes.py)."""
    return codes.looks_like_code(str(path))


@register.filter
def collar_label(value):
    if value is True:
        return _("Yes")
    if value is False:
        return _("No")
    return _("Don't know")


@register.filter
def in_croatian(label, is_marked):
    """A share block's label for the Croatian set on an English page:
    "Picture for a post (in Croatian)" (docs/DECISIONS.md, D6)."""
    if not is_marked:
        return label
    return _("%(label)s (in Croatian)") % {"label": label}


@register.filter
def ago(moment, now=None):
    """How long ago, in its largest unit only: "prije 2 dana", "prije 3 sata"."""
    # timesince says "0 minutes" for anything under a minute.
    if (now or timezone.now()) - moment < timedelta(minutes=1):
        return _("just now")
    return _("%(time)s ago") % {"time": timesince(moment, now, time_strings=AGO_UNITS, depth=1)}
