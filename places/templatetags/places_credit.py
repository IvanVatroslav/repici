"""{% register_credit %}: the credit the register's licence asks for
(places/data/REGISTER.md), on every page that may show a place from it."""

from django import template

from core.dates import full_date, full_date_before_stop
from places import registers

register = template.Library()


@register.inclusion_tag("places/_register_credit.html")
def register_credit() -> dict:
    """The dataset's address and how old the data is."""
    return {
        "register_dataset_url": registers.DATASET_URL,
        "register_oldest_version": full_date(min(registers.FILE_VERSIONS)),
        "register_newest_version": full_date(max(registers.FILE_VERSIONS)),
        "register_downloaded_on": full_date_before_stop(registers.DAY_OF_DOWNLOAD),
    }
