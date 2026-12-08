"""reports/public.py: what a PublicReport gives to the map, the poster link and money tiles."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from django.contrib.gis.geos import Point
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from reports.geo import WGS84_SRID
from reports.models import Report
from reports.public import PublicPhone, PublicPhoto, PublicReport, poster_url, to_public

IBAN = "HR1210010051863000160"
FUNDRAISER = "https://www.gofundme.com/f/pomoc-za-mrvicu"
STILL_RUNNING_FOR = timedelta(days=30)

ACTIVE_LOST_CAT = PublicReport(
    public_id="abc234defg",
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
    url="/oglas/abc234defg/",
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
                "id": "abc234defg",
                "type": "lost",
                "typeLabel": "Nestala",
                "headline": "Nestala mačka",
                "species": "cat",
                "speciesLabel": "Mačka",
                "status": "active",
                "name": "Mrvica",
                "area": "Trešnjevka",
                "eventAt": "2026-12-04T08:30:00+00:00",
                "url": "/oglas/abc234defg/",
                "thumb": "/media/a-thumb.jpg",
            },
        )

    def test_the_map_feature_has_nothing_beside_its_geometry_and_properties(self):
        """A member added next to "properties" (a phone, an IBAN) would escape the list above."""
        self.assertEqual(
            set(ACTIVE_LOST_CAT.as_geojson_feature()), {"type", "geometry", "properties"}
        )

    def test_geojson_coordinates_are_longitude_first(self):
        """GeoJSON is (longitude, latitude); swapped, every marker leaves Croatia."""
        geometry = ACTIVE_LOST_CAT.as_geojson_feature()["geometry"]
        self.assertEqual(
            geometry, {"type": "Point", "coordinates": [ACTIVE_LOST_CAT.lng, ACTIVE_LOST_CAT.lat]}
        )

    def test_a_report_without_a_photo_has_no_thumbnail(self):
        """A sighting may have no photo; the map popup then shows none instead of failing."""
        without_photo = replace(ACTIVE_LOST_CAT, photos=[])
        self.assertIsNone(without_photo.as_geojson_feature()["properties"]["thumb"])


class NoLongerAliveTests(SimpleTestCase):
    DEAD = replace(ACTIVE_LOST_CAT, report_type="found", name="", is_dead=True)

    def test_no_photo_leaves_the_report_page(self):
        """Cards, the map, share images and previews use the cover: a dead animal's must be none."""
        self.assertIsNone(self.DEAD.cover)
        self.assertIsNone(self.DEAD.as_geojson_feature()["properties"]["thumb"])
        self.assertEqual(len(self.DEAD.photos), 1)

    def test_its_chip_is_grey_never_the_found_green(self):
        """A green "Pronađena" chip would read as good news to an owner."""
        self.assertEqual(self.DEAD.chip_colour, "dead")
        self.assertEqual(replace(self.DEAD, is_dead=False).chip_colour, "found")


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
        finished = replace(ACTIVE_LOST_CAT, status="resolved", outcome="home")
        self.assertEqual(finished.video.url, "https://www.instagram.com/reel/DAbc123xyz_/")


def _report(status: str) -> Report:
    """An unsaved report whose photos are already "loaded", so no query is made."""
    report = Report(
        pk=1,
        public_id="abc234defg",
        report_type="lost",
        species="cat",
        status=status,
        name="Mrvica",
        event_at=ACTIVE_LOST_CAT.event_at,
        public_location=Point(ACTIVE_LOST_CAT.lng, ACTIVE_LOST_CAT.lat, srid=WGS84_SRID),
        created_at=ACTIVE_LOST_CAT.created_at,
        expires_at=timezone.now() + STILL_RUNNING_FOR,
    )
    report._prefetched_objects_cache = {"photos": []}
    return report


class PublicPhoneTests(SimpleTestCase):
    PHONE = PublicPhone(display="091 778 1234", href="tel:+385-91-778-1234")

    def test_an_active_report_shows_the_number_it_was_given(self):
        """The poster ticked "show my number"; an active report must show it."""
        self.assertEqual(to_public(_report("active"), self.PHONE).public_phone, self.PHONE)

    def test_a_report_that_is_not_active_never_shows_the_number(self):
        """A resolved, expired, hidden or checked report must not keep publishing a number."""
        for status in ("resolved", "expired", "hidden", "review"):
            with self.subTest(status=status):
                self.assertIsNone(to_public(_report(status), self.PHONE).public_phone)


class PosterUrlTests(SimpleTestCase):
    def test_active_lost_and_found_reports_have_a_poster(self):
        """A poster is for a report that is looking for a person."""
        self.assertEqual(
            poster_url("abc234defg", "active", "lost", is_dead=False), "/oglas/abc234defg/plakat/"
        )
        self.assertEqual(
            poster_url("abc234defg", "active", "found", is_dead=False), "/oglas/abc234defg/plakat/"
        )

    def test_a_sighting_has_no_poster(self):
        """Whoever only saw an animal does not have it and is not looking for it."""
        self.assertEqual(poster_url("abc234defg", "active", "spotted", is_dead=False), "")

    def test_an_animal_no_longer_alive_has_no_poster(self):
        """A poster on a lamp post would show a dead animal to everyone passing."""
        self.assertEqual(poster_url("abc234defg", "active", "found", is_dead=True), "")

    def test_a_finished_report_has_no_poster(self):
        """Nobody should print a poster for an animal that is already home."""
        self.assertEqual(poster_url("abc234defg", "resolved", "lost", is_dead=False), "")
        self.assertEqual(poster_url("abc234defg", "expired", "found", is_dead=False), "")
