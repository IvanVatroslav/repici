"""Vets and shelters that staff keep in the admin.

A place may wait in the admin as an unpublished draft (one collected from
the place's own website, or one known only from the Ministry of
Agriculture's register, both loaded by ``load_places``) without its point
or a phone check. A published place needs its point and either a phone
check (the day of the call and who made it) or sources that were read
(their addresses and the day), checked by ``clean`` and by check
constraints. The public line says which one it is and never claims more:
"Checked by phone on <date>" only where someone phoned, else the website
or the register, by ``known_from``.

Public pages never get these model instances: places/public.py builds a
``PublicPlace`` from an explicit list of fields, so ``checked_by`` (who made
the call), the source addresses and their note, and unpublished places
stay inside the admin.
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
from reports.geo import WGS84_SRID

from . import counties, opening, registers

# Column widths, in characters; a choice column has room for its longest value.
NAME_MAX_LENGTH = 200
CHOICE_MAX_LENGTH = 10
ADDRESS_MAX_LENGTH = 200
HOURS_NOTE_MAX_LENGTH = 200
NOTE_MAX_LENGTH = 300
CHECKED_BY_MAX_LENGTH = 120
IMPORT_KEY_MAX_LENGTH = 80
# Weekdays count from Monday, 0, to Sunday, 6, as django.utils.dates.WEEKDAYS.
LAST_WEEKDAY = 6

# The loader's stable name for a record: lowercase ASCII words joined by hyphens.
validate_import_key = RegexValidator(
    r"^[a-z0-9]+(-[a-z0-9]+)*\Z",
    _("Lowercase letters without diacritics, digits and hyphens only."),
    code="import_key",
)


class PlaceKind(models.TextChoices):
    VET = "vet", _("Vet")
    SHELTER = "shelter", _("Shelter")


class KnownFrom(models.TextChoices):
    """What a place nobody phoned is known from; the public line says it."""

    WEBSITE = registers.KNOWN_FROM_WEBSITE, _("Its own website")
    REGISTER = registers.KNOWN_FROM_REGISTER, _("The Ministry of Agriculture's register only")


class HolidayRule(models.TextChoices):
    AS_SUNDAY = opening.HOLIDAY_AS_SUNDAY, _("Same as Sunday")
    # Its own context: elsewhere "Closed" describes a report, in another gender.
    CLOSED = opening.HOLIDAY_CLOSED, pgettext_lazy("on public holidays", "Closed")
    OPEN = opening.HOLIDAY_OPEN, _("Open round the clock")


def validate_not_in_future(day) -> None:
    if day > timezone.localdate():
        raise ValidationError(_("The check cannot be in the future."), code="future")


def is_in_places_area(latitude: float, longitude: float) -> bool:
    """Whether a point is inside PLACES_AREA_BBOX, the box vets and shelters may be in."""
    south, west, north, east = settings.PLACES_AREA_BBOX
    return south <= latitude <= north and west <= longitude <= east


class CuratedPlace(models.Model):
    # Long enough for a name as the register writes it (up to 126 characters).
    name = models.CharField(_("name"), max_length=NAME_MAX_LENGTH)
    kind = models.CharField(_("kind"), max_length=CHOICE_MAX_LENGTH, choices=PlaceKind.choices)
    address = models.CharField(_("address"), max_length=ADDRESS_MAX_LENGTH)
    county = models.CharField(
        _("county"), max_length=counties.MAX_CODE_LENGTH, choices=counties.COUNTIES
    )
    # The place's own public address, so this point is shown exactly. Only a
    # draft may lack it.
    location = gis_models.PointField(
        _("location"), geography=True, srid=WGS84_SRID, null=True, blank=True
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
        max_length=CHOICE_MAX_LENGTH,
        choices=HolidayRule.choices,
        default=HolidayRule.AS_SUNDAY,
    )
    hours_note = models.CharField(
        _("note about the hours"),
        max_length=HOURS_NOTE_MAX_LENGTH,
        blank=True,
        help_text=_("Public. For example a surcharge at night."),
    )
    note = models.CharField(
        _("note"), max_length=NOTE_MAX_LENGTH, blank=True, help_text=_("Public.")
    )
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
        max_length=CHECKED_BY_MAX_LENGTH,
        blank=True,
        help_text=_("Internal. Never shown on the site."),
    )
    is_published = models.BooleanField(
        _("published"),
        default=False,
        help_text=_(
            "Only published places are shown on the site. Needs the point, and a phone "
            "check or sources that were read; the page says which."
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
    # Read by the public line of a place nobody phoned: a place known from
    # both (a website draft with the register as a further source) is
    # "website", and the website line is the one shown.
    known_from = models.CharField(
        _("known from"),
        max_length=CHOICE_MAX_LENGTH,
        choices=KnownFrom.choices,
        default=KnownFrom.WEBSITE,
        help_text=_("Internal. What the sources are, for a place nobody has phoned."),
    )
    source_note = models.TextField(
        _("what the sources say"),
        blank=True,
        help_text=_("Internal. What the pages say, quoted, and what they do not say."),
    )
    import_key = models.CharField(
        _("import key"),
        max_length=IMPORT_KEY_MAX_LENGTH,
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
            # The rules of clean() again, so no path round the admin can break them.
            # A phone check is whole or absent, so the public "Checked by
            # phone" line can rely on last_checked alone.
            models.CheckConstraint(
                condition=Q(last_checked__isnull=True, checked_by="")
                | (Q(last_checked__isnull=False) & ~Q(checked_by="")),
                name="places_phone_check_whole",
            ),
            models.CheckConstraint(
                condition=Q(is_published=False)
                | (
                    Q(location__isnull=False)
                    & (
                        Q(last_checked__isnull=False)
                        | (~Q(sources="") & Q(source_read_on__isnull=False))
                    )
                ),
                name="places_published_needs_point_and_check",
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def is_phone_checked(self) -> bool:
        return self.last_checked is not None and bool(self.checked_by.strip())

    @property
    def has_read_sources(self) -> bool:
        return bool(self.sources.strip()) and self.source_read_on is not None

    def clean(self):
        errors = {}
        try:
            self.phone = phones.clean(self.phone)
        except ValidationError as error:
            errors["phone"] = error
        errors.update(self._half_phone_check())
        if self.is_published and not errors:
            errors.update(self._missing_for_publishing())
        if errors:
            raise ValidationError(errors)

    def _half_phone_check(self) -> dict:
        """A day of a call without who made it, or the reverse, is no check."""
        if self.last_checked is not None and not self.checked_by.strip():
            return {
                "checked_by": ValidationError(
                    _("Fill in who phoned the place, or leave the day of the call empty."),
                    code="no_checker",
                )
            }
        if self.last_checked is None and self.checked_by.strip():
            return {
                "last_checked": ValidationError(
                    _("Fill in the day of the call, or leave who phoned empty."),
                    code="no_call_day",
                )
            }
        return {}

    def _missing_for_publishing(self) -> dict:
        """What a place needs before it is public, by field: its point, and a
        phone check or sources that were read. The page then says which one."""
        missing = {}
        if self.location is None:
            missing["location"] = ValidationError(
                _("A place can be published only with its point. Fill in both coordinates."),
                code="no_point",
            )
        if not (self.is_phone_checked or self.has_read_sources):
            missing["last_checked"] = ValidationError(
                _(
                    "A place can be published only after someone phoned it, or with sources "
                    "that were read. Fill in the day of the call and who called."
                ),
                code="not_checked",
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
                condition=Q(weekday__lte=LAST_WEEKDAY), name="places_hours_weekday_in_week"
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
