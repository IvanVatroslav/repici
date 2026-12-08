"""Reports, photos and match candidates.

Privacy rules that this module relies on (see docs/ARCHITECTURE.md):

* ``Report.location`` is the exact pin and is never rendered publicly;
  ``Report.public_location`` is snapped to a grid and is what maps show.
* ``microchip_number`` and ``secret_mark`` are never rendered publicly.
* Poster contact details live in ``contacts.PosterContact``; this module has
  no relation that leads to them.
* Public views never hand a model instance to a template: they build a
  ``reports.public.PublicReport`` from an explicit allow-list of fields.
"""

import secrets
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.contrib.gis.measure import D
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy
from pgvector.django import VectorField

from .donations import HOLDER_MAX_LENGTH, IBAN_LENGTH, validate_iban
from .geo import WGS84_SRID, public_point_for
from .links import MAX_LENGTH as MAX_LINK_LENGTH
from .links import validate_fundraiser_url, validate_video_url

PUBLIC_ID_ALPHABET = "23456789abcdefghjkmnpqrstuvwxyz"
PUBLIC_ID_LENGTH = 10
EMBEDDING_DIMENSIONS = 512
# Column widths, in characters.
PUBLIC_ID_MAX_LENGTH = 16
# Every choice column: room for the longest stored choice value.
CHOICE_MAX_LENGTH = 10
COAT_PATTERN_MAX_LENGTH = 15
NAME_MAX_LENGTH = 80
DESCRIPTION_MAX_LENGTH = 2000
MICROCHIP_MAX_LENGTH = 32
SECRET_MARK_MAX_LENGTH = 200
AREA_NAME_MAX_LENGTH = 120
LANGUAGE_MAX_LENGTH = 8
FILE_PATH_MAX_LENGTH = 200
# A SHA-256 digest and a 64-bit dHash, in hex digits.
SHA256_HEX_LENGTH = 64
PHASH_HEX_LENGTH = 16
MODEL_NAME_MAX_LENGTH = 100
VERSION_MAX_LENGTH = 50
# Random bytes in a stored photo's file name, so names cannot be guessed.
PHOTO_NAME_RANDOM_BYTES = 8


def new_public_id() -> str:
    return "".join(secrets.choice(PUBLIC_ID_ALPHABET) for _ in range(PUBLIC_ID_LENGTH))


def hidden_since_ended(hidden_at: datetime | None, resolved_at: datetime | None) -> bool:
    """Whether moderation hid a report at or after the moment it was last
    ended (``resolved_at``), or ever, when nobody ended it: then only a
    moderator may make it active again, never its owner's button."""
    if hidden_at is None:
        return False
    return resolved_at is None or hidden_at >= resolved_at


class ReportType(models.TextChoices):
    LOST = "lost", _("Lost")
    FOUND = "found", _("Found")
    SPOTTED = "spotted", _("Spotted")


# Report types that may carry a fundraiser link and a donation IBAN (with
# FUNDRAISING on): the form offers the fields and reports/public.py shows them
# only for these, so a value an admin stored on another type stays hidden.
FUNDRAISER_TYPES = (ReportType.LOST, ReportType.FOUND)

# Report types that need a photo. A sighting is often a glimpse with no
# time for a picture, so it may be posted without one.
PHOTO_REQUIRED_TYPES = (ReportType.LOST, ReportType.FOUND)

# Report types that may say the animal is no longer alive (Report.is_dead).
DEAD_TYPES = (ReportType.FOUND, ReportType.SPOTTED)


def photo_required(report_type: str, is_dead: bool) -> bool:
    """Whether a report needs at least one photo: lost and found ones do,
    unless the animal is no longer alive (nobody must be made to take that
    picture)."""
    return report_type in PHOTO_REQUIRED_TYPES and not is_dead


class Species(models.TextChoices):
    CAT = "cat", _("Cat")
    DOG = "dog", _("Dog")
    OTHER = "other", _("Other animal")


class Status(models.TextChoices):
    ACTIVE = "active", _("Active")
    RESOLVED = "resolved", _("Resolved")
    EXPIRED = "expired", _("Expired")
    HIDDEN = "hidden", _("Hidden")
    # Flagged by visitors from several networks (flags/): off public pages
    # until a moderator hides it for good or restores it.
    REVIEW = "review", _("Being checked")


NOT_PUBLIC_STATUSES = (Status.HIDDEN, Status.REVIEW)


class Outcome(models.TextChoices):
    """How a resolved report ended, as its owner said. Only a lost report
    can end "home"; "closed" says nothing about the animal, so the page, the
    pictures and the previews never print "home" over a sad ending."""

    HOME = "home", pgettext_lazy("outcome", "Home")
    # Found, but no longer alive: resolved, never counted as home.
    DIED = "died", _("Found, not alive")
    CLOSED = "closed", _("Closed")


class Sex(models.TextChoices):
    UNKNOWN = "unknown", _("Don't know")
    MALE = "male", _("Male")
    FEMALE = "female", _("Female")


class Colour(models.TextChoices):
    BLACK = "black", _("Black")
    WHITE = "white", _("White")
    GREY = "grey", _("Grey")
    BROWN = "brown", _("Brown")
    GINGER = "ginger", _("Ginger")
    CREAM = "cream", _("Cream")
    GOLDEN = "golden", _("Golden / yellow")
    OTHER = "other", _("Other colour")


class CoatPattern(models.TextChoices):
    UNKNOWN = "unknown", _("Don't know")
    SOLID = "solid", _("Solid (one colour)")
    TABBY = "tabby", _("Tabby (stripes)")
    TORTOISESHELL = "tortoiseshell", _("Tortoiseshell")
    CALICO = "calico", _("Calico (three colours)")
    BICOLOUR = "bicolour", _("Two colours")
    TUXEDO = "tuxedo", _("Tuxedo (black and white)")
    COLOURPOINT = "colourpoint", _("Colourpoint (darker ears, face and tail)")
    SPOTTED = "spotted", pgettext_lazy("coat pattern", "Spotted")
    BRINDLE = "brindle", _("Brindle")
    MERLE = "merle", _("Merle")
    OTHER = "other", _("Other pattern")


class Size(models.TextChoices):
    UNKNOWN = "unknown", _("Don't know")
    SMALL = "small", _("Small")
    MEDIUM = "medium", _("Medium")
    LARGE = "large", _("Large")


class AgeBand(models.TextChoices):
    UNKNOWN = "unknown", _("Don't know")
    BABY = "baby", _("Kitten or puppy (under about 6 months)")
    YOUNG = "young", _("Young (up to about 2 years)")
    ADULT = "adult", _("Adult")
    SENIOR = "senior", _("Senior (about 8 years and older)")


class ReportQuerySet(models.QuerySet):
    def publicly_visible(self):
        """Everything except reports a moderator hid or is still checking
        (expired/resolved stay visible)."""
        return self.exclude(status__in=NOT_PUBLIC_STATUSES)

    def currently_active(self, now=None):
        now = now or timezone.now()
        return self.filter(status=Status.ACTIVE, expires_at__gt=now)

    def due_to_expire(self, now=None):
        now = now or timezone.now()
        return self.filter(status=Status.ACTIVE, expires_at__lte=now)

    def near(self, point, km: float):
        """Reports whose PUBLIC location is within ``km`` of ``point``.

        The public point is used on purpose: filtering on the exact pin would
        let repeated queries narrow down the private location.
        """
        return self.filter(public_location__dwithin=(point, D(km=km)))


class Report(models.Model):
    public_id = models.CharField(
        _("public id"),
        max_length=PUBLIC_ID_MAX_LENGTH,
        unique=True,
        default=new_public_id,
        editable=False,
    )
    report_type = models.CharField(
        _("report type"), max_length=CHOICE_MAX_LENGTH, choices=ReportType.choices
    )
    species = models.CharField(_("species"), max_length=CHOICE_MAX_LENGTH, choices=Species.choices)
    status = models.CharField(
        _("status"), max_length=CHOICE_MAX_LENGTH, choices=Status.choices, default=Status.ACTIVE
    )

    name = models.CharField(_("name or title"), max_length=NAME_MAX_LENGTH, blank=True)
    description = models.TextField(_("description"), blank=True, max_length=DESCRIPTION_MAX_LENGTH)
    sex = models.CharField(
        _("sex"), max_length=CHOICE_MAX_LENGTH, choices=Sex.choices, default=Sex.UNKNOWN
    )
    colours = ArrayField(
        models.CharField(max_length=CHOICE_MAX_LENGTH, choices=Colour.choices),
        verbose_name=_("colours"),
        default=list,
        blank=True,
    )
    coat_pattern = models.CharField(
        _("coat pattern"),
        max_length=COAT_PATTERN_MAX_LENGTH,
        choices=CoatPattern.choices,
        default=CoatPattern.UNKNOWN,
    )
    size = models.CharField(
        _("size"), max_length=CHOICE_MAX_LENGTH, choices=Size.choices, default=Size.UNKNOWN
    )
    age_band = models.CharField(
        _("age"), max_length=CHOICE_MAX_LENGTH, choices=AgeBand.choices, default=AgeBand.UNKNOWN
    )
    has_collar = models.BooleanField(_("collar"), null=True, blank=True)
    # A found or spotted animal that is no longer alive: named so everywhere
    # (reports/wording.py), its photos only on its own page behind a press.
    is_dead = models.BooleanField(_("no longer alive"), default=False)

    # Public links (reports/links.py): checked by fixed rules, stored without
    # tracking query strings, never fetched by the server.
    video_url = models.CharField(
        _("video link"),
        max_length=MAX_LINK_LENGTH,
        blank=True,
        validators=[validate_video_url],
    )
    fundraiser_url = models.CharField(
        _("fundraiser link"),
        max_length=MAX_LINK_LENGTH,
        blank=True,
        validators=[validate_fundraiser_url],
    )
    # Public donation details (reports/donations.py), shown only with
    # FUNDRAISING on: a Croatian IBAN (upper case, no spaces) and its holder.
    donation_iban = models.CharField(
        _("IBAN for donations"), max_length=IBAN_LENGTH, blank=True, validators=[validate_iban]
    )
    donation_holder = models.CharField(
        _("account holder"), max_length=HOLDER_MAX_LENGTH, blank=True
    )

    # Private fields: never rendered on public pages.
    microchip_number = models.CharField(
        _("microchip number"), max_length=MICROCHIP_MAX_LENGTH, blank=True
    )
    secret_mark = models.CharField(_("secret mark"), max_length=SECRET_MARK_MAX_LENGTH, blank=True)

    event_at = models.DateTimeField(_("date and time"))
    location = gis_models.PointField(_("exact location"), geography=True, srid=WGS84_SRID)
    public_location = gis_models.PointField(
        _("public location"), geography=True, srid=WGS84_SRID, editable=False
    )
    area_name = models.CharField(_("area"), max_length=AREA_NAME_MAX_LENGTH, blank=True)
    language = models.CharField(_("language"), max_length=LANGUAGE_MAX_LENGTH, default="hr")

    created_at = models.DateTimeField(_("posted"), auto_now_add=True)
    updated_at = models.DateTimeField(_("changed"), auto_now=True)
    expires_at = models.DateTimeField(_("expires"))
    resolved_at = models.DateTimeField(_("resolved"), null=True, blank=True)
    # How it ended (Outcome), set with resolved_at; empty while it has not.
    outcome = models.CharField(
        _("how it ended"), max_length=CHOICE_MAX_LENGTH, choices=Outcome.choices, blank=True
    )
    # When the report went off public pages (hidden, or being checked after
    # flags); empty while it is public. Retention counts from it as well as
    # from the report's dates (reports/retention.py), so a report waiting for
    # a moderator is cleaned up on time. save() keeps it in step with status.
    taken_down_at = models.DateTimeField(_("off public pages since"), null=True, blank=True)
    # When moderation last hid the report (a moderator, or the flags'
    # clean-up). Kept when it is put back: its owner may not make it active
    # again if it was hidden after they ended it (hidden_since_ended).
    hidden_at = models.DateTimeField(_("last hidden"), null=True, blank=True)
    # Signed into every reminder link (reports/nudges.py); a link from an
    # earlier run no longer works. Moves on with reactivation and fresh links.
    reminder_links_run = models.PositiveIntegerField(
        _("reminder links run"), default=0, editable=False
    )
    # The month (its first day) whose HomeTally counts this report as home,
    # or empty: what makes "once per report" true (reports/home_count.py).
    home_counted_in = models.DateField(
        _("counted as home in"), null=True, blank=True, editable=False
    )
    extension_count = models.PositiveSmallIntegerField(_("extensions"), default=0)
    moderation_note = models.TextField(_("moderation note"), blank=True)

    objects = ReportQuerySet.as_manager()

    class Meta:
        verbose_name = _("report")
        verbose_name_plural = _("reports")
        ordering = ["-event_at", "-id"]
        indexes = [
            models.Index(fields=["status", "report_type", "species"]),
            models.Index(fields=["expires_at"]),
            gis_models.Index(fields=["public_location"], name="report_public_loc_gist"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(report_type=ReportType.LOST) | Q(secret_mark=""),
                name="secret_mark_only_on_lost",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.public_id})"

    def save(self, *args, **kwargs):
        if self.location is not None:
            self.public_location = public_point_for(self.location)
        if self.expires_at is None:
            self.expires_at = timezone.now() + timedelta(days=settings.REPORT_EXPIRY_DAYS)
        if self.report_type != ReportType.LOST:
            self.secret_mark = ""
        if self.report_type not in DEAD_TYPES:
            self.is_dead = False
        if self.is_public:
            self.taken_down_at = None
        elif self.taken_down_at is None:
            self.taken_down_at = timezone.now()
        # A status set by hand in the admin has no outcome: the neutral one,
        # which never claims the animal is home. Back to active, it has none.
        if self.status == Status.RESOLVED and not self.outcome:
            self.outcome = Outcome.CLOSED
        elif self.status in (Status.ACTIVE, Status.EXPIRED):
            self.outcome = ""
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "location" in update_fields:
            update_fields = kwargs["update_fields"] = {*update_fields, "public_location"}
        if update_fields is not None and "status" in update_fields:
            kwargs["update_fields"] = {*update_fields, "taken_down_at", "outcome"}
        super().save(*args, **kwargs)

    def clean(self):
        if self.report_type != ReportType.LOST and self.secret_mark:
            raise ValidationError({"secret_mark": _("Only lost reports have a secret mark.")})

    # Words that agree with the animal (reports/wording.py).
    @property
    def headline(self) -> str:
        from . import wording

        return wording.headline(self.kind, self.species, self.sex)

    @property
    def kind(self) -> str:
        from . import wording

        return wording.kind(self.report_type, self.is_dead)

    @property
    def title(self) -> str:
        """The name, or "Pronađena mačka" for a report without one; never the place."""
        from . import wording

        return wording.title(self.name, self.kind, self.species, self.sex)

    # --- lifecycle --------------------------------------------------------
    # extend, resolve and reactivate write the status from this instance, so
    # outside the admin they run only on the row reports.services.change_status
    # has just read and locked.
    @property
    def effective_status(self) -> str:
        """The stored status, except that an active report past its date is
        already expired: the hourly expiry job must not decide what is public."""
        if self.status == Status.ACTIVE and self.expires_at <= timezone.now():
            return Status.EXPIRED
        return self.status

    @property
    def is_public(self) -> bool:
        return self.status not in NOT_PUBLIC_STATUSES

    @property
    def is_expired(self) -> bool:
        return self.effective_status == Status.EXPIRED

    def extend(self) -> None:
        """Give the report another full expiry period from now and reactivate it."""
        self.expires_at = timezone.now() + timedelta(days=settings.REPORT_EXPIRY_DAYS)
        self.extension_count = F("extension_count") + 1
        fields = ["expires_at", "extension_count", "updated_at"]
        if self.status == Status.EXPIRED:
            self.status = Status.ACTIVE
            fields.append("status")
        self.save(update_fields=fields)
        self.refresh_from_db(fields=["extension_count"])

    @property
    def said_resolved_in_review(self) -> bool:
        """The owner marked it resolved while it was being checked: it stays
        off public pages, and a moderator's "keep" makes it resolved."""
        return self.status == Status.REVIEW and self.resolved_at is not None

    def resolve(self, outcome: str) -> None:
        """Mark it resolved with ``outcome``. A report being checked keeps its
        status (it must stay off public pages until a moderator decides);
        ``resolved_at`` and ``outcome`` record the owner's word, and keeping
        the report makes it resolved (flags/decision.py, ``restored_status``)."""
        self.resolved_at = timezone.now()
        self.outcome = Outcome(outcome)
        fields = ["resolved_at", "outcome", "updated_at"]
        if self.status != Status.REVIEW:
            self.status = Status.RESOLVED
            fields.append("status")
        self.save(update_fields=fields)

    def reactivate(self) -> None:
        """Make a resolved report active again, with its conversations, links
        and printed code as they were, and at least a full expiry period
        ahead. ``resolved_at`` is cleared, so retention no longer counts from it.
        Reminder links sent before stop working (a "home" link would end it
        again)."""
        self.status = Status.ACTIVE
        self.resolved_at = None
        self.expires_at = max(
            self.expires_at, timezone.now() + timedelta(days=settings.REPORT_EXPIRY_DAYS)
        )
        self.reminder_links_run += 1
        self.save(
            update_fields=[
                "status",
                "resolved_at",
                "expires_at",
                "reminder_links_run",
                "updated_at",
            ]
        )

    def delete_with_files(self) -> None:
        """Delete the report, its photos (rows and files) and its contact record."""
        from adapters.storage import delete_quietly

        names = []
        for photo in self.photos.all():
            names += [photo.image.name, photo.thumbnail.name]
        self.delete()  # cascades to photos, contact, match candidates
        for name in names:
            delete_quietly(name)


class HomeTally(models.Model):
    """How many reports were counted as home in one month (reports/home_count.py).
    No report id and nothing about anyone, so it outlives the reports that
    retention deletes."""

    month = models.DateField(_("month"), unique=True)
    count = models.PositiveIntegerField(_("count"), default=0)

    class Meta:
        verbose_name = _("pets home in a month")
        verbose_name_plural = _("pets home by month")
        ordering = ["-month"]

    def __str__(self):
        return f"{self.month:%Y-%m}: {self.count}"


def photo_upload_path(public_id: str, suffix: str = "") -> str:
    return f"reports/{public_id}/{secrets.token_hex(PHOTO_NAME_RANDOM_BYTES)}{suffix}.jpg"


class Photo(models.Model):
    report = models.ForeignKey(
        Report, on_delete=models.CASCADE, related_name="photos", verbose_name=_("report")
    )
    image = models.FileField(_("image file"), max_length=FILE_PATH_MAX_LENGTH)
    thumbnail = models.FileField(_("thumbnail file"), max_length=FILE_PATH_MAX_LENGTH)
    width = models.PositiveIntegerField(_("width"))
    height = models.PositiveIntegerField(_("height"))
    position = models.PositiveSmallIntegerField(_("position"), default=0)
    # SHA-256 of the uploaded bytes (exact duplicates) and a 64-bit dHash of
    # the stored image as 16 hex chars (near duplicates, e.g. re-encoded reposts).
    sha256 = models.CharField("SHA-256", max_length=SHA256_HEX_LENGTH, db_index=True)
    phash = models.CharField(_("look hash (dHash)"), max_length=PHASH_HEX_LENGTH, db_index=True)
    # GPS read from the upload's EXIF before it was stripped. Private.
    exif_location = gis_models.PointField(
        _("place from the photo"), geography=True, srid=WGS84_SRID, null=True, blank=True
    )
    created_at = models.DateTimeField(_("added"), auto_now_add=True)

    # Filled later by the detect-crop-embed worker; nothing computes it yet.
    embedding = VectorField(_("embedding"), dimensions=EMBEDDING_DIMENSIONS, null=True, blank=True)
    embedding_model = models.CharField(
        _("embedding model"), max_length=MODEL_NAME_MAX_LENGTH, blank=True
    )
    embedding_model_version = models.CharField(
        _("model version"), max_length=VERSION_MAX_LENGTH, blank=True
    )
    embedded_at = models.DateTimeField(_("embedded"), null=True, blank=True)

    class Meta:
        verbose_name = _("photo")
        verbose_name_plural = _("photos")
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["report", "position"], name="photo_unique_position"),
        ]

    def __str__(self):
        return f"Photo {self.position} of {self.report.public_id}"


class MatchStatus(models.TextChoices):
    PENDING = "pending", _("Pending")
    NOTIFIED = "notified", _("Notified")
    DISMISSED = "dismissed", _("Dismissed")
    CONFIRMED = "confirmed", _("Confirmed")


class MatchCandidateError(Exception):
    pass


class MatchCandidate(models.Model):
    """A possible pairing of two reports, stored once per unordered pair.

    ``report_a`` always has the smaller primary key. A dismissed candidate
    stays dismissed: the model refuses to change its status and a database
    trigger (migration 0002) enforces the same rule for raw updates.
    """

    report_a = models.ForeignKey(
        Report, on_delete=models.CASCADE, related_name="+", verbose_name=_("report A")
    )
    report_b = models.ForeignKey(
        Report, on_delete=models.CASCADE, related_name="+", verbose_name=_("report B")
    )
    photo_a = models.ForeignKey(
        Photo,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("photo A"),
    )
    photo_b = models.ForeignKey(
        Photo,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("photo B"),
    )
    visual_score = models.FloatField(_("photo score"), null=True, blank=True)
    attribute_score = models.FloatField(_("details score"), null=True, blank=True)
    geo_score = models.FloatField(_("distance score"), null=True, blank=True)
    time_score = models.FloatField(_("time score"), null=True, blank=True)
    final_score = models.FloatField(_("final score"), null=True, blank=True)
    scorer_version = models.CharField(
        _("scorer version"), max_length=VERSION_MAX_LENGTH, blank=True
    )
    status = models.CharField(
        _("state"),
        max_length=CHOICE_MAX_LENGTH,
        choices=MatchStatus.choices,
        default=MatchStatus.PENDING,
    )
    created_at = models.DateTimeField(_("found"), auto_now_add=True)
    updated_at = models.DateTimeField(_("changed"), auto_now=True)
    notified_at = models.DateTimeField(_("owner told"), null=True, blank=True)
    decided_at = models.DateTimeField(_("decided"), null=True, blank=True)

    class Meta:
        verbose_name = _("look-alike candidate")
        verbose_name_plural = _("look-alike candidates")
        constraints = [
            models.UniqueConstraint(fields=["report_a", "report_b"], name="match_unique_pair"),
            models.CheckConstraint(
                condition=Q(report_a__lt=F("report_b")), name="match_canonical_order"
            ),
        ]
        indexes = [models.Index(fields=["status"])]

    def __str__(self):
        return f"Match {self.report_a_id}-{self.report_b_id} ({self.status})"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            stored = type(self).objects.filter(pk=self.pk).values_list("status", flat=True).first()
            if stored == MatchStatus.DISMISSED and self.status != MatchStatus.DISMISSED:
                raise MatchCandidateError("Dismissed match candidates cannot be reopened")
        super().save(*args, **kwargs)

    @staticmethod
    def ordered(report_x: Report, report_y: Report) -> tuple[Report, Report]:
        if report_x.pk == report_y.pk:
            raise MatchCandidateError("A report cannot match itself")
        return (report_x, report_y) if report_x.pk < report_y.pk else (report_y, report_x)

    @classmethod
    def record(cls, report_x: Report, report_y: Report, **scores) -> "MatchCandidate":
        """Create or update the candidate for a pair without reopening dismissals."""
        a, b = cls.ordered(report_x, report_y)
        candidate, created = cls.objects.get_or_create(report_a=a, report_b=b, defaults=scores)
        if not created and candidate.status != MatchStatus.DISMISSED:
            for key, value in scores.items():
                setattr(candidate, key, value)
            candidate.save()
        return candidate

    def dismiss(self) -> None:
        self.status = MatchStatus.DISMISSED
        self.decided_at = timezone.now()
        self.save(update_fields=["status", "decided_at", "updated_at"])
