"""The public representation of a report.

Public views, templates and JSON endpoints only ever receive these objects,
never ``Report`` model instances. Each field is copied explicitly, so a field
added to the model later stays private until someone adds it here on purpose.

This module must not import ``contacts``.
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from functools import cached_property

from django.conf import settings
from django.db.models import Prefetch
from django.urls import reverse

from . import wording
from .districts import district_name, public_area
from .donations import Donation, donation_or_none
from .geo import COORDINATE_DECIMALS
from .links import FundraiserLink, VideoLink, fundraiser_or_none, video_or_none
from .models import FUNDRAISER_TYPES, Outcome, Photo, Report, ReportType, Status

# Columns a public query may load. Exact location, microchip number, secret
# mark and moderation notes are deliberately absent.
PUBLIC_FIELDS = (
    "id",
    "public_id",
    "report_type",
    "species",
    "status",
    "name",
    "description",
    "sex",
    "colours",
    "coat_pattern",
    "size",
    "age_band",
    "has_collar",
    "is_dead",
    "event_at",
    "public_location",
    "area_name",
    "created_at",
    "updated_at",
    "expires_at",
    "resolved_at",
    "outcome",
    # Public on purpose: links the poster chose to show (reports/links.py).
    "video_url",
    "fundraiser_url",
    "donation_iban",
    "donation_holder",
)


@dataclass(frozen=True)
class PublicPhoto:
    url: str
    thumb_url: str
    width: int
    height: int
    # The storage name, the same path the URL already shows. Server code opens
    # the file through the storage API with it (the share image).
    name: str = ""


@dataclass(frozen=True)
class PublicPhone:
    """A phone number the poster chose to show, already formatted by
    contacts.phones: ``display`` as people write it, ``href`` a ``tel:``
    address as RFC 3966 writes it (only "+", digits and "-")."""

    display: str
    href: str


@dataclass(frozen=True)
class PublicReport:
    public_id: str
    report_type: str
    report_type_label: str
    species: str
    species_label: str
    status: str
    status_label: str
    name: str
    description: str
    sex_label: str
    colour_labels: list[str]
    coat_pattern_label: str
    size_label: str
    age_band_label: str
    has_collar: bool | None
    event_at: datetime
    lat: float
    lng: float
    # The public "where": what the poster typed, the city district of the
    # public point (lat and lng above, never the exact pin), or both
    # (reports/districts.py).
    area_name: str
    created_at: datetime
    expires_at: datetime
    url: str
    photos: list[PublicPhoto] = field(default_factory=list)
    # The poster's video link, and the fundraiser link only while
    # FUNDRAISING is on (otherwise always ""). Never on cards, the
    # poster, the share image, the map data or in emails.
    video_url: str = ""
    fundraiser_url: str = ""
    # The donation IBAN and its holder: like the fundraiser link, "" unless
    # FUNDRAISING is on, and shown only on the report page.
    donation_iban: str = ""
    donation_holder: str = ""
    # The animal's sex as stored ("male", "female", "unknown"): only to make
    # the words agree with it (reports/wording.py); sex_label is what is shown.
    sex: str = "unknown"
    # The poster's phone number, ONLY when they ticked "show my number", the
    # report is active and they confirmed their email; None otherwise and by
    # default. Filled in only for
    # the report page and the poster (contacts/disclosure.py), so cards, the
    # map data, the share image and emails never have it.
    public_phone: PublicPhone | None = None
    # When the poster marked it resolved: said on the page of a resolved report.
    resolved_at: datetime | None = None
    # How a resolved report ended (reports.models.Outcome); empty otherwise.
    outcome: str = ""
    # A found or spotted animal that is no longer alive (Report.is_dead):
    # ``cover`` is then None, so cards, the map, the share images, the link
    # preview and the poster never show a photo; only the report page shows
    # ``photos``, folded behind a press.
    is_dead: bool = False

    # Parsed once per object: templates ask for these more than once.
    @cached_property
    def video(self) -> VideoLink | None:
        return video_or_none(self.video_url)

    @cached_property
    def fundraiser(self) -> FundraiserLink | None:
        """Shown only on active reports: a collection for an old report is stale."""
        return fundraiser_or_none(self.fundraiser_url) if self.is_active else None

    @cached_property
    def donation(self) -> Donation | None:
        """Only on active reports, like the fundraiser link."""
        return (
            donation_or_none(self.donation_iban, self.donation_holder) if self.is_active else None
        )

    # Words that agree with the animal (reports/wording.py).
    @property
    def kind(self) -> str:
        return wording.kind(self.report_type, self.is_dead)

    @property
    def headline(self) -> str:
        return wording.headline(self.kind, self.species, self.sex)

    @property
    def chip_label(self) -> str:
        return wording.chip(self.kind, self.species, self.sex)

    @property
    def chip_colour(self) -> str:
        """The type chip's colour class: grey "dead", never the found green."""
        return "dead" if self.is_dead else self.report_type

    @property
    def title(self) -> str:
        return wording.title(self.name, self.kind, self.species, self.sex)

    @property
    def seen_question(self) -> str:
        return wording.seen_question(self.species, self.sex)

    @property
    def cover(self) -> PublicPhoto | None:
        """The photo shown off the report page; never for an animal that is
        no longer alive."""
        if self.is_dead:
            return None
        return self.photos[0] if self.photos else None

    @property
    def died_title(self) -> str:
        return wording.died_title(self.name, self.species, self.sex)

    @property
    def is_active(self) -> bool:
        return self.status == Status.ACTIVE

    @property
    def home_title(self) -> str:
        return wording.home_title(self.name, self.species, self.sex)

    @property
    def ending(self) -> str:
        """How a report that is no longer active ended, for its page, previews
        and images: "home", "died" or "closed" (as its owner said, reports.models.Outcome),
        "expired", or "" while it is active."""
        if self.status == Status.RESOLVED:
            return self.outcome
        if self.status == Status.EXPIRED:
            return "expired"
        return ""

    @property
    def event_label(self) -> str:
        """What the report's date is: when the animal was last seen, found or seen."""
        return wording.event_label(self.report_type, self.species, self.sex)

    def as_geojson_feature(self) -> dict:
        cover = self.cover
        return {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [self.lng, self.lat]},
            "properties": {
                "id": self.public_id,
                "type": self.report_type,
                "typeLabel": self.chip_label,
                "headline": self.headline,
                "species": self.species,
                "speciesLabel": self.species_label,
                "status": self.status,
                "name": self.name,
                "area": self.area_name,
                "eventAt": self.event_at.isoformat(),
                "url": self.url,
                "thumb": cover.thumb_url if cover else None,
            },
        }

    def as_dict(self) -> dict:
        return asdict(self)


def poster_url(public_id: str, status: str, report_type: str, *, is_dead: bool) -> str:
    """The printable poster's address, or "" when there is none.

    Posters are for active lost and found reports: the ones looking for a
    person. Never for an animal that is no longer alive: a poster on a
    lamp post would show it to everyone passing.
    """
    if status != Status.ACTIVE or report_type not in (ReportType.LOST, ReportType.FOUND):
        return ""
    if is_dead:
        return ""
    return reverse("reports:poster", args=[public_id])


def public_queryset(qs=None):
    """A queryset restricted to public columns, with photos prefetched.

    The photos' private and heavy columns (the photo's own GPS, the 512-number
    embedding) are not loaded: no public page needs them.
    """
    qs = Report.objects.all() if qs is None else qs
    return _public_columns(qs.publicly_visible())


def staff_preview_queryset():
    """Reports in any status, with only the public columns: what a moderator
    is shown of a report visitors cannot see (views_public.detail)."""
    return _public_columns(Report.objects.all())


def _public_columns(qs):
    photos = Photo.objects.defer("exif_location", "embedding")
    return qs.only(*PUBLIC_FIELDS).prefetch_related(Prefetch("photos", queryset=photos))


def _known_label(report: Report, name: str) -> str:
    """The display label of a choice, or "" when the poster did not know it."""
    if getattr(report, name) == "unknown":
        return ""
    return str(getattr(report, f"get_{name}_display")())


def _status_label(report: Report, status: str) -> str:
    """A resolved report's chip says how it ended ("Kod kuće" or "Zatvoren"),
    so one that was only closed never reads as home."""
    outcome = report.outcome
    if status == Status.RESOLVED and outcome == Outcome.DIED:
        return wording.died_chip(report.species, report.sex)
    if status == Status.RESOLVED and outcome:
        return str(Outcome(outcome).label)
    return str(Status(status).label)


def to_public(report: Report, public_phone: PublicPhone | None = None) -> PublicReport:
    """The public representation of ``report``.

    ``public_phone`` is the poster's number from contacts.disclosure.public_phone(),
    passed only by the report page and the poster; it is dropped unless the
    report is active.
    """
    status = report.effective_status
    fundraising = settings.FUNDRAISING and report.report_type in FUNDRAISER_TYPES
    colour_choices = dict(Report._meta.get_field("colours").base_field.choices)
    photos = [
        PublicPhoto(
            url=p.image.url,
            thumb_url=p.thumbnail.url,
            width=p.width,
            height=p.height,
            name=p.image.name,
        )
        for p in report.photos.all()
    ]
    return PublicReport(
        public_id=report.public_id,
        report_type=report.report_type,
        report_type_label=str(report.get_report_type_display()),
        species=report.species,
        species_label=str(report.get_species_display()),
        status=status,
        status_label=_status_label(report, status),
        name=report.name,
        description=report.description,
        sex_label=_known_label(report, "sex"),
        colour_labels=[str(colour_choices.get(c, c)) for c in report.colours],
        coat_pattern_label=_known_label(report, "coat_pattern"),
        size_label=_known_label(report, "size"),
        age_band_label=_known_label(report, "age_band"),
        has_collar=report.has_collar,
        event_at=report.event_at,
        lat=round(report.public_location.y, COORDINATE_DECIMALS),
        lng=round(report.public_location.x, COORDINATE_DECIMALS),
        area_name=public_area(report.area_name, district_name(report.public_location)),
        created_at=report.created_at,
        expires_at=report.expires_at,
        url=reverse("reports:detail", args=[report.public_id]),
        photos=photos,
        video_url=report.video_url,
        fundraiser_url=report.fundraiser_url if fundraising else "",
        donation_iban=report.donation_iban if fundraising else "",
        donation_holder=report.donation_holder if fundraising else "",
        sex=report.sex,
        public_phone=public_phone if status == Status.ACTIVE else None,
        resolved_at=report.resolved_at if status == Status.RESOLVED else None,
        outcome=report.outcome if status == Status.RESOLVED else "",
        is_dead=report.is_dead,
    )
