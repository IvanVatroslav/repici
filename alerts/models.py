"""Radius alerts: email me when a report is posted near a place I chose.

Also the opt-in of a lost report's owner to hear about finds nearby
(``NearbyFindsSubscription``, alerts/nearby.py).

Privacy rules this module relies on (see docs/ARCHITECTURE.md):

* A subscriber's address and chosen point are private. They are never shown
  on a public page or to anybody else, and only the subscriber's own emails
  and the admin use them.
* Matching uses the report's PUBLIC point (``Report.public_location``), never
  the exact pin, so an alert reveals nothing the public map does not.
* The confirmation token is stored only as a SHA-256 hash. The unsubscribe
  link is signed (``alerts/links.py``), so nothing about it is stored and
  every alert email's link keeps working until the row is deleted.
"""

import hmac
import secrets

from django.contrib.gis.db import models as gis_models
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from contacts.models import EMAIL_MAX_LENGTH, LINK_TOKEN_BYTES, hash_token
from reports.geo import METRES_PER_KM, WGS84_SRID
from reports.models import (
    LANGUAGE_MAX_LENGTH,
    PUBLIC_ID_ALPHABET,
    SHA256_HEX_LENGTH,
    Report,
    Species,
)

SUBSCRIPTION_ID_LENGTH = 16
# Room for the longest SpeciesFilter value.
SPECIES_FILTER_MAX_LENGTH = 5

# Radius choices in metres, offered on the sign-up page.
RADIUS_CHOICES = (250, 500, 1000, 2000, 5000)
# The radius preselected for cats only, and when dogs are included: cats
# rarely go far, dogs can cover kilometres.
DEFAULT_RADIUS_CATS = 500
DEFAULT_RADIUS_DOGS = 2000


def new_subscription_id() -> str:
    return "".join(secrets.choice(PUBLIC_ID_ALPHABET) for _ in range(SUBSCRIPTION_ID_LENGTH))


def radius_label(metres: int) -> str:
    """ "250 m", "1 km", "1,5 km": metres below a kilometre, a Croatian decimal comma above."""
    if metres >= METRES_PER_KM and metres % METRES_PER_KM == 0:
        return f"{metres // METRES_PER_KM} km"
    if metres >= METRES_PER_KM:
        return f"{metres / METRES_PER_KM:.1f} km".replace(".", ",")
    return f"{metres} m"


class SpeciesFilter(models.TextChoices):
    CATS = "cats", _("Cats")
    DOGS = "dogs", _("Dogs")
    BOTH = "both", _("Cats and dogs")

    @classmethod
    def matching(cls, species: str) -> list[str]:
        """The filters that want a report about ``species`` (none for other animals)."""
        if species == Species.CAT:
            return [cls.CATS, cls.BOTH]
        if species == Species.DOG:
            return [cls.DOGS, cls.BOTH]
        return []


class AlertSubscription(models.Model):
    public_id = models.CharField(
        _("public id"),
        max_length=SUBSCRIPTION_ID_LENGTH,
        unique=True,
        default=new_subscription_id,
        editable=False,
    )
    # The address as typed (mail goes there) and the hash of its normalised
    # form (messaging.models.email_hash) for duplicate and self-alert checks.
    email = models.EmailField(_("email address"), max_length=EMAIL_MAX_LENGTH)
    email_hash = models.CharField(_("address hash"), max_length=SHA256_HEX_LENGTH, db_index=True)
    point = gis_models.PointField(_("place"), geography=True, srid=WGS84_SRID)
    radius_m = models.PositiveIntegerField(_("radius in metres"))
    species = models.CharField(
        _("animals"), max_length=SPECIES_FILTER_MAX_LENGTH, choices=SpeciesFilter.choices
    )
    language = models.CharField(_("language"), max_length=LANGUAGE_MAX_LENGTH, default="hr")
    consent_at = models.DateTimeField(_("agreed on"))
    created_at = models.DateTimeField(_("created"), auto_now_add=True)

    # Double opt-in: one email with a confirmation link, nothing else until
    # it is opened and confirmed.
    confirm_token_hash = models.CharField(
        _("confirmation link hash"), max_length=SHA256_HEX_LENGTH, blank=True
    )
    confirm_sent_at = models.DateTimeField(_("confirmation sent"), null=True, blank=True)
    confirmed_at = models.DateTimeField(_("confirmed"), null=True, blank=True, db_index=True)

    # Grouped alerts: at most one email per ALERT_MIN_INTERVAL_SECONDS.
    notify_due_at = models.DateTimeField(_("email due"), null=True, blank=True, db_index=True)
    last_notified_at = models.DateTimeField(_("last emailed"), null=True, blank=True)

    class Meta:
        verbose_name = _("alert subscription")
        verbose_name_plural = _("alert subscriptions")
        ordering = ["-created_at", "-id"]
        indexes = [gis_models.Index(fields=["point"], name="alert_point_gist")]
        constraints = [
            # One unconfirmed subscription per address at a time, so a form
            # sent again and again cannot fill someone's inbox.
            models.UniqueConstraint(
                fields=["email_hash"],
                condition=Q(confirmed_at__isnull=True),
                name="alert_one_unconfirmed_per_address",
            ),
        ]

    def __str__(self):
        return f"Alert subscription {self.public_id}"

    @property
    def radius_label(self) -> str:
        return radius_label(self.radius_m)

    @property
    def is_confirmed(self) -> bool:
        return self.confirmed_at is not None

    def rotate_confirm_token(self) -> str:
        raw = secrets.token_urlsafe(LINK_TOKEN_BYTES)
        self.confirm_token_hash = hash_token(raw)
        self.confirm_sent_at = timezone.now()
        self.save(update_fields=["confirm_token_hash", "confirm_sent_at"])
        return raw

    def confirm_token_matches(self, raw: str | None) -> bool:
        if not raw or not self.confirm_token_hash:
            return False
        return hmac.compare_digest(self.confirm_token_hash, hash_token(raw))


class PendingAlert(models.Model):
    """A report waiting to go out in a subscription's next alert email."""

    subscription = models.ForeignKey(
        AlertSubscription, on_delete=models.CASCADE, related_name="pending"
    )
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["subscription", "report"], name="pending_alert_unique"),
        ]

    def __str__(self):
        return f"Report {self.report_id} for {self.subscription_id}"


class NearbyFindsSubscription(models.Model):
    """The owner of a lost report asked to hear about finds nearby (alerts/nearby.py).

    The row is the opt-in: it exists while the owner wants these emails, and
    ``created_at`` is when they agreed. It holds no address and no place:
    mail goes to the report's ``PosterContact`` and matching uses the
    report's public point, so contact retention and edits of the report
    apply here without a copy to keep in step. The stop link names
    ``public_id``, not the report, so a link from before a stop cannot stop
    a later opt-in.
    """

    public_id = models.CharField(
        max_length=SUBSCRIPTION_ID_LENGTH, unique=True, default=new_subscription_id, editable=False
    )
    report = models.OneToOneField(Report, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    # Grouped like alerts: at most one email per ALERT_MIN_INTERVAL_SECONDS.
    notify_due_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_notified_at = models.DateTimeField(null=True, blank=True)
    # And at most NEARBY_FINDS_DAILY_LIMIT in a 24-hour window that opens
    # with its first email.
    window_started_at = models.DateTimeField(null=True, blank=True)
    sent_in_window = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = _("nearby finds subscription")
        verbose_name_plural = _("nearby finds subscriptions")

    def __str__(self):
        return f"Nearby finds for report {self.report_id}"


class PendingNearbyFind(models.Model):
    """A found or spotted report waiting to go out in an owner's next email."""

    subscription = models.ForeignKey(
        NearbyFindsSubscription, on_delete=models.CASCADE, related_name="pending"
    )
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["subscription", "report"], name="pending_nearby_find_unique"
            ),
        ]

    def __str__(self):
        return f"Report {self.report_id} for {self.subscription_id}"
