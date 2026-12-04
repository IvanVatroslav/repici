"""reports/public.py: what a PublicReport gives to the map, the poster link and money tiles."""

from dataclasses import replace
from datetime import UTC, datetime

from django.test import SimpleTestCase, override_settings

from reports.public import PublicPhone, PublicPhoto, PublicReport, poster_url

IBAN = "HR1210010051863000160"
FUNDRAISER = "https://www.gofundme.com/f/pomoc-za-mrvicu"

ACTIVE_LOST_CAT = PublicReport(
    public_id="abc123",
    report_type="lost",
    report_type_label="Nestao",
    species="cat",
    species_label="Mačka",
    status="active",
    status_label="Aktivan",
    name="Mrvica",
    description="Plaha je, ne prilazi ljudima.",
    sex_label="Ženka",
    colour_labels=["Siva"],
    coat_pattern_label="",
    size_label="",
    age_band_label="",
    has_collar=None,
    event_at=datetime(2026, 12, 4, 8, 30, tzinfo=UTC),
    lat=45.814544,
    lng=15.981498,
    area_name="Trešnjevka",
    created_at=datetime(2026, 12, 4, 9, 0, tzinfo=UTC),
    expires_at=datetime(2027, 2, 2, 9, 0, tzinfo=UTC),
    url="/oglas/abc123/",
    photos=[PublicPhoto(url="/media/a.jpg", thumb_url="/media/a-thumb.jpg", width=800, height=600)],
    video_url="https://www.instagram.com/reel/DAbc123xyz_/",
    fundraiser_url=FUNDRAISER,
    donation_iban=IBAN,
    donation_holder="Ana Anić",
    sex="female",
    public_phone=PublicPhone(display="091 778 1234", href="tel:+385-91-778-1234"),
)


class MapDataTests(SimpleTestCase):
    def test_the_map_gets_only_the_listed_properties(self):
        """Map data is public JSON: a new property here must be a decision, not an accident."""
        properties = ACTIVE_LOST_CAT.as_geojson_feature()["properties"]
        self.assertEqual(
            properties,
            {
                "id": "abc123",
                "type": "lost",
                "typeLabel": "Nestala",
                "headline": "Nestala mačka",
                "species": "cat",
                "speciesLabel": "Mačka",
                "status": "active",
                "name": "Mrvica",
                "area": "Trešnjevka",
                "eventAt": "2026-12-04T08:30:00+00:00",
                "url": "/oglas/abc123/",
                "thumb": "/media/a-thumb.jpg",
            },
        )

    def test_the_map_never_gets_the_phone_the_iban_or_the_links(self):
        """The opted-in phone is for the report page and the poster only; money never leaves it."""
        serialised = str(ACTIVE_LOST_CAT.as_geojson_feature())
        for private in ("091", "+385", IBAN, "Ana Anić", "gofundme", "instagram", "Plaha"):
            with self.subTest(private=private):
                self.assertNotIn(private, serialised)

    def test_geojson_coordinates_are_longitude_first(self):
        """GeoJSON is (longitude, latitude); swapped, every marker leaves Croatia."""
        geometry = ACTIVE_LOST_CAT.as_geojson_feature()["geometry"]
        self.assertEqual(geometry, {"type": "Point", "coordinates": [15.981498, 45.814544]})

    def test_a_report_without_a_photo_has_no_thumbnail(self):
        """A sighting may have no photo; the map popup then shows none instead of failing."""
        without_photo = replace(ACTIVE_LOST_CAT, photos=[])
        self.assertIsNone(without_photo.as_geojson_feature()["properties"]["thumb"])


@override_settings(FUNDRAISER_HOSTS=["gofundme.com"])
class MoneyOnlyWhileActiveTests(SimpleTestCase):
    def test_an_active_report_shows_its_fundraiser_and_iban(self):
        """While the animal is missing the collection is current."""
        self.assertEqual(ACTIVE_LOST_CAT.fundraiser.url, FUNDRAISER)
        self.assertEqual(ACTIVE_LOST_CAT.donation.grouped, "HR12 1001 0051 8630 0016 0")

    def test_a_finished_report_shows_neither(self):
        """A collection for an animal that is home, or a report nobody renewed, is stale."""
        for status in ("resolved", "expired", "hidden"):
            with self.subTest(status=status):
                finished = replace(ACTIVE_LOST_CAT, status=status)
                self.assertIsNone(finished.fundraiser)
                self.assertIsNone(finished.donation)

    def test_the_video_stays_on_a_finished_report(self):
        """A video is not a request for money; the archive entry keeps it."""
        finished = replace(ACTIVE_LOST_CAT, status="resolved")
        self.assertEqual(finished.video.url, "https://www.instagram.com/reel/DAbc123xyz_/")


class PosterUrlTests(SimpleTestCase):
    def test_active_lost_and_found_reports_have_a_poster(self):
        """A poster is for a report that is looking for a person."""
        self.assertEqual(poster_url("abc123", "active", "lost"), "/oglas/abc123/plakat/")
        self.assertEqual(poster_url("abc123", "active", "found"), "/oglas/abc123/plakat/")

    def test_a_sighting_has_no_poster(self):
        """Whoever only saw an animal does not have it and is not looking for it."""
        self.assertEqual(poster_url("abc123", "active", "spotted"), "")

    def test_a_finished_report_has_no_poster(self):
        """Nobody should print a poster for an animal that is already home."""
        self.assertEqual(poster_url("abc123", "resolved", "lost"), "")
        self.assertEqual(poster_url("abc123", "expired", "found"), "")
