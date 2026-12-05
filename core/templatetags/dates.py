"""The date formats of core/dates.py for templates: ``{{ when|day_at_time }}``."""

from django import template

from core import dates

register = template.Library()

register.filter("day", dates.day)
register.filter("full_date", dates.full_date)
register.filter("full_date_before_stop", dates.full_date_before_stop)
register.filter("date_and_time", dates.date_and_time)
register.filter("day_at_time", dates.day_at_time)
