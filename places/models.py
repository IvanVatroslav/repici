"""Vets and shelters that staff entered by hand and checked by phone.

A place may wait in the admin as an unpublished draft (for example one
collected from the place's own website by ``load_places``) without its
point, the day of the phone check or who made the call. A published place
needs all three (``clean`` and a check constraint), so "Checked by phone
on <date>" is true of everything public.

Public pages never get these model instances: places/public.py builds a
``PublicPlace`` from an explicit list of fields, so ``checked_by`` (who made
the call), the sources of a draft and unpublished places stay inside the
admin.
"""

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.dates import WEEKDAYS
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from contacts import phones
from firstaid.models import validate_not_in_future as validate_date_not_in_future
from firstaid.models import validate_source_lines

from . import opening

# The loader's stable name for a record: lowercase ASCII words joined by hyphens.
validate_import_key = RegexValidator(
    r"^[a-z0-9]+(-[a-z0-9]+)*\Z",
    _("Lowercase letters without diacritics, digits and hyphens only."),
    code="import_key",
)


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


def is_in_service_area(latitude: float, longitude: float) -> bool:
    south, west, north, east = settings.SERVICE_AREA_BBOX
    return south <= latitude <= north and west <= longitude <= east


class CuratedPlace(models.Model):
    name = models.CharField(_("name"), max_length=120)
    kind = models.CharField(_("kind"), max_length=10, choices=PlaceKind.choices)
    address = models.CharField(_("address"), max_length=200)
    # The place's own public address, so this point is shown exactly. Only a
    # draft may lack it.
    location = gis_models.PointField(
        _("location"), geography=True, srid=4326, null=True, blank=True
    )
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
    # Only ever the day of a phone call: the public line "Checked by phone on
    # <date>" reads it. A draft has none.
    last_checked = models.DateField(
        _("last checked by phone"),
        null=True,
        blank=True,
        validators=[validate_not_in_future],
        help_text=_("The day someone last phoned the place and confirmed all of this."),
    )
    checked_by = models.CharField(
        _("checked by"),
        max_length=120,
        blank=True,
        help_text=_("Internal. Never shown on the site."),
    )
    is_published = models.BooleanField(
        _("published"),
        default=False,
        help_text=_(
            "Only published places are shown on the site. Needs the point, the day of "
            "the phone check and who checked."
        ),
    )
    # Where a draft came from (load_places). Internal: never on a public page.
    sources = models.TextField(
        _("sources"),
        blank=True,
        validators=[validate_source_lines],
        help_text=_("Internal. The pages the draft was collected from, one address per line."),
    )
    source_read_on = models.DateField(
        _("sources read on"),
        null=True,
        blank=True,
        validators=[validate_date_not_in_future],
        help_text=_("Internal. The day the sources were read."),
    )
    source_note = models.TextField(
        _("what the sources say"),
        blank=True,
        help_text=_("Internal. What the pages say, quoted, and what they do not say."),
    )
    import_key = models.CharField(
        _("import key"),
        max_length=80,
        unique=True,
        null=True,
        blank=True,
        validators=[validate_import_key],
        help_text=_("Internal. The record's name in the data file the draft was loaded from."),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        verbose_name = _("place")
        verbose_name_plural = _("places")
        constraints = [
            # The rule of clean() again, so no path round the admin can break it.
            models.CheckConstraint(
                condition=Q(is_published=False)
                | (Q(location__isnull=False) & Q(last_checked__isnull=False) & ~Q(checked_by="")),
                name="places_published_needs_phone_check",
            ),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        errors = {}
        try:
            self.phone = phones.clean(self.phone)
        except ValidationError as error:
            errors["phone"] = error
        if self.is_published:
            errors.update(self._missing_for_publishing())
        if errors:
            raise ValidationError(errors)

    def _missing_for_publishing(self) -> dict:
        """What a place needs before it is public, by field: nothing public
        may claim a phone check that did not happen."""
        missing = {}
        if self.location is None:
            missing["location"] = ValidationError(
                _("A place can be published only with its point. Fill in both coordinates."),
                code="no_point",
            )
        if self.last_checked is None:
            missing["last_checked"] = ValidationError(
                _(
                    "A place can be published only after someone phoned it. "
                    "Fill in the day of the call."
                ),
                code="not_checked",
            )
        if not self.checked_by.strip():
            missing["checked_by"] = ValidationError(
                _("Fill in who phoned the place before publishing."), code="no_checker"
            )
        return missing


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
