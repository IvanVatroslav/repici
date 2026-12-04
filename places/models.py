"""Vets and shelters that staff entered by hand and checked by phone.

Public pages never get these model instances: places/public.py builds a
``PublicPlace`` from an explicit list of fields, so ``checked_by`` (who made
the call) and unpublished places stay inside the admin.
"""

from django.contrib.gis.db import models as gis_models
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.dates import WEEKDAYS
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from contacts import phones

from . import opening


class PlaceKind(models.TextChoices):
    VET = "vet", _("Vet")
    SHELTER = "shelter", _("Shelter")


class HolidayRule(models.TextChoices):
    AS_SUNDAY = opening.HOLIDAY_AS_SUNDAY, _("Same as Sunday")
    # Its own context: elsewhere "Closed" describes a report, in another gender.
    CLOSED = opening.HOLIDAY_CLOSED, pgettext_lazy("on public holidays", "Closed")
    OPEN = opening.HOLIDAY_OPEN, _("Open round the clock")


def validate_not_in_future(day) -> None:
    if day > timezone.localdate():
        raise ValidationError(_("The check cannot be in the future."), code="future")


class CuratedPlace(models.Model):
    name = models.CharField(_("name"), max_length=120)
    kind = models.CharField(_("kind"), max_length=10, choices=PlaceKind.choices)
    address = models.CharField(_("address"), max_length=200)
    # The place's own public address, so this point is shown exactly.
    location = gis_models.PointField(_("location"), geography=True, srid=4326)
    phone = models.CharField(
        _("phone"),
        max_length=phones.MAX_INPUT_LENGTH,
        help_text=_("Stored in the international form; pages show it as people write it."),
    )
    website = models.URLField(_("website"), blank=True)
    is_round_the_clock = models.BooleanField(
        _("open round the clock"),
        default=False,
        help_text=_("Open every day, all day. The rows of hours below are then ignored."),
    )
    holiday_rule = models.CharField(
        _("on public holidays"),
        max_length=10,
        choices=HolidayRule.choices,
        default=HolidayRule.AS_SUNDAY,
    )
    hours_note = models.CharField(
        _("note about the hours"),
        max_length=200,
        blank=True,
        help_text=_("Public. For example a surcharge at night."),
    )
    note = models.CharField(_("note"), max_length=300, blank=True, help_text=_("Public."))
    last_checked = models.DateField(
        _("last checked by phone"),
        validators=[validate_not_in_future],
        help_text=_("The day someone last phoned the place and confirmed all of this."),
    )
    checked_by = models.CharField(
        _("checked by"), max_length=120, help_text=_("Internal. Never shown on the site.")
    )
    is_published = models.BooleanField(
        _("published"), default=False, help_text=_("Only published places are shown on the site.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        verbose_name = _("place")
        verbose_name_plural = _("places")

    def __str__(self):
        return self.name

    def clean(self):
        try:
            self.phone = phones.clean(self.phone)
        except ValidationError as error:
            raise ValidationError({"phone": error}) from error


class CuratedHours(models.Model):
    """One row of opening hours. ``closes`` earlier than ``opens`` runs past midnight."""

    place = models.ForeignKey(CuratedPlace, on_delete=models.CASCADE, related_name="hours")
    weekday = models.PositiveSmallIntegerField(_("day"), choices=sorted(WEEKDAYS.items()))
    opens = models.TimeField(_("opens"))
    closes = models.TimeField(
        _("closes"), help_text=_("Earlier than the opening time means it closes the next day.")
    )

    class Meta:
        ordering = ("weekday", "opens")
        verbose_name = _("opening hours")
        verbose_name_plural = _("opening hours")
        constraints = [
            models.CheckConstraint(
                condition=Q(weekday__lte=6), name="places_hours_weekday_in_week"
            ),
            # Equal times could mean "never" or "all day"; neither is entered this way.
            models.CheckConstraint(
                condition=~Q(opens=F("closes")), name="places_hours_opens_differs_from_closes"
            ),
        ]

    def __str__(self):
        return f"{self.get_weekday_display()} {self.opens:%H:%M} - {self.closes:%H:%M}"

    def clean(self):
        if self.opens is not None and self.opens == self.closes:
            raise ValidationError(
                {
                    "closes": _(
                        "Opening and closing time are the same. For a place that never "
                        'closes, tick "open round the clock" instead.'
                    )
                },
                code="same_time",
            )
