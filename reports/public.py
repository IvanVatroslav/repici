"""The public representation of a report.

Public views, templates and JSON endpoints only ever receive these objects,
never ``Report`` model instances. Each field is copied explicitly, so a field
added to the model later stays private until someone adds it here on purpose.

This module must not import ``contacts``.
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime

from django.conf import settings
from django.db.models import Prefetch
from django.urls import reverse
from django.utils.translation import gettext as _

from .donations import Donation, donation_or_none
from .links import FundraiserLink, VideoLink, fundraiser_or_none, video_or_none
from .models import Photo, Report, ReportType, Status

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
    "event_at",
    "public_location",
    "area_name",
    "created_at",
    "updated_at",
    "expires_at",
    "resolved_at",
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

    @property
    def video(self) -> VideoLink | None:
        return video_or_none(self.video_url)

    @property
    def fundraiser(self) -> FundraiserLink | None:
        """Shown only on active reports: a collection for an old report is stale."""
        return fundraiser_or_none(self.fundraiser_url) if self.is_active else None

    @property
    def donation(self) -> Donation | None:
        """Only on active reports, like the fundraiser link."""
        return (
            donation_or_none(self.donation_iban, self.donation_holder) if self.is_active else None
        )

    @property
    def cover(self) -> PublicPhoto | None:
        return self.photos[0] if self.photos else None

    @property
    def is_active(self) -> bool:
        return self.status == Status.ACTIVE

    @property
    def event_label(self) -> str:
        """What the report's date is: when the animal was last seen, found or seen."""
        if self.report_type == ReportType.LOST:
            return _("Last seen")
        if self.report_type == ReportType.FOUND:
            return _("Found")
        return _("Seen")

    def as_geojson_feature(self) -> dict:
        cover = self.cover
        return {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [self.lng, self.lat]},
            "properties": {
                "id": self.public_id,
                "type": self.report_type,
                "typeLabel": self.report_type_label,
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


def poster_url(public_id: str, status: str, report_type: str) -> str:
    """The printable poster's address, or "" when there is none.

    Posters are for active lost and found reports: the ones looking for a person.
    """
    if status != Status.ACTIVE or report_type not in (ReportType.LOST, ReportType.FOUND):
        return ""
    return reverse("reports:poster", args=[public_id])


def public_queryset(qs=None):
    """A queryset restricted to public columns, with photos prefetched.

    The photos' private and heavy columns (the photo's own GPS, the 512-number
    embedding) are not loaded: no public page needs them.
    """
    qs = Report.objects.all() if qs is None else qs
    photos = Photo.objects.defer("exif_location", "embedding")
    return (
        qs.publicly_visible()
        .only(*PUBLIC_FIELDS)
        .prefetch_related(Prefetch("photos", queryset=photos))
    )


def _known_label(report: Report, name: str) -> str:
    """The display label of a choice, or "" when the poster did not know it."""
    if getattr(report, name) == "unknown":
        return ""
    return str(getattr(report, f"get_{name}_display")())


def to_public(report: Report) -> PublicReport:
    status = report.effective_status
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
        status_label=str(Status(status).label),
        name=report.name,
        description=report.description,
        sex_label=_known_label(report, "sex"),
        colour_labels=[str(colour_choices.get(c, c)) for c in report.colours],
        coat_pattern_label=_known_label(report, "coat_pattern"),
        size_label=_known_label(report, "size"),
        age_band_label=_known_label(report, "age_band"),
        has_collar=report.has_collar,
        event_at=report.event_at,
        lat=round(report.public_location.y, 6),
        lng=round(report.public_location.x, 6),
        area_name=report.area_name,
        created_at=report.created_at,
        expires_at=report.expires_at,
        url=reverse("reports:detail", args=[report.public_id]),
        photos=photos,
        video_url=report.video_url,
        fundraiser_url=report.fundraiser_url if settings.FUNDRAISING else "",
        donation_iban=report.donation_iban if settings.FUNDRAISING else "",
        donation_holder=report.donation_holder if settings.FUNDRAISING else "",
    )
