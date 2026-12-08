"""reports/districts.py: the city district of a point, and the public "where" of a report."""

from django.test import SimpleTestCase, override_settings

from reports import districts, geo

GRID_METRES = 150
REPEATS = 3

OFFICIAL_NAMES = [
    "Brezovica",
    "Črnomerec",
    "Donja Dubrava",
    "Donji grad",
    "Gornja Dubrava",
    "Gornji grad - Medveščak",
    "Maksimir",
    "Novi Zagreb - istok",
    "Novi Zagreb - zapad",
    "Peščenica - Žitnjak",
    "Podsljeme",
    "Podsused - Vrapče",
    "Sesvete",
    "Stenjevec",
    "Trešnjevka - jug",
    "Trešnjevka - sjever",
    "Trnje",
]
# (latitude, longitude) of places well inside a district.
KNOWN_PLACES = {
    "Zrinjevac": ((45.8105, 15.9783), "Donji grad"),
    "the cathedral": ((45.8145, 15.9795), "Gornji grad - Medveščak"),
    "Maksimir park": ((45.8268, 16.0167), "Maksimir"),
    "lake Jarun": ((45.7835, 15.9245), "Trešnjevka - jug"),
    "Dom sportova": ((45.8075, 15.9520), "Trešnjevka - sjever"),
    "lake Bundek": ((45.7870, 15.9870), "Novi Zagreb - istok"),
    "the bus station": ((45.8036, 15.9937), "Trnje"),
    "the centre of Sesvete": ((45.8311, 16.1164), "Sesvete"),
    "Sljeme": ((45.8993, 15.9477), "Podsljeme"),
}
OUTSIDE = {
    "Velika Gorica": (45.7125, 16.0756),
    "Samobor": (45.8011, 15.7110),
    "Split": (43.5081, 16.4402),
}
# A pin by the Botanical Garden, north of the railway (Donji grad), whose
# 150 m grid cell has its centre south of the railway (Trnje).
PIN_ACROSS_THE_RAILWAY = (45.8044, 15.9740)


def district_at(lat: float, lng: float) -> str:
    return districts.district_name(geo.make_point(lat, lng))


class DistrictFileTests(SimpleTestCase):
    def test_the_file_has_the_17_districts_under_their_official_names(self):
        """A regenerated file with a missing or renamed district must not ship unnoticed."""
        self.assertEqual([d.name for d in districts.DISTRICTS], OFFICIAL_NAMES)


class DistrictNameTests(SimpleTestCase):
    def test_known_places_are_in_their_districts(self):
        """Swapped axes or a wrong projection would put every place in the wrong district."""
        for place, (point, expected) in KNOWN_PLACES.items():
            with self.subTest(place=place):
                self.assertEqual(district_at(*point), expected)

    def test_a_point_outside_zagreb_has_no_district(self):
        """Reports from other towns must not be given the nearest Zagreb district."""
        for place, point in OUTSIDE.items():
            with self.subTest(place=place):
                self.assertEqual(district_at(*point), "")

    def test_a_point_on_a_shared_edge_gets_the_first_district_in_the_file(self):
        """A point on a boundary is in both districts; it must not get none, or one by chance."""
        by_name = {d.name: d for d in districts.DISTRICTS}
        south, north = by_name["Trešnjevka - jug"], by_name["Trešnjevka - sjever"]
        shared = sorted(set(south.shape[0][0].coords) & set(north.shape[0][0].coords))
        lng, lat = shared[len(shared) // 2]
        point = geo.make_point(lat, lng)
        self.assertTrue(south.shape.covers(point) and north.shape.covers(point))
        for _ in range(REPEATS):
            self.assertEqual(district_at(lat, lng), "Trešnjevka - jug")

    @override_settings(PUBLIC_GRID_METERS=GRID_METRES)
    def test_a_pin_and_its_public_point_can_lie_in_different_districts(self):
        """Why the district must come from the public point: here the pin's own
        district would tell which side of the railway the animal's home is on."""
        pin = geo.make_point(*PIN_ACROSS_THE_RAILWAY)
        self.assertEqual(districts.district_name(pin), "Donji grad")
        self.assertEqual(districts.district_name(geo.public_point_for(pin)), "Trnje")


class PublicAreaTests(SimpleTestCase):
    def test_nothing_typed_gives_the_district(self):
        """Most posters leave the field empty; their report must still say where."""
        self.assertEqual(districts.public_area("", "Trnje"), "Trnje")
        self.assertEqual(districts.public_area("   ", "Trnje"), "Trnje")

    def test_outside_zagreb_only_the_typed_text_is_shown(self):
        """No district must not leave a stray comma or drop the poster's words."""
        self.assertEqual(districts.public_area("Samobor, centar", ""), "Samobor, centar")
        self.assertEqual(districts.public_area("", ""), "")

    def test_typed_text_that_does_not_name_the_district_gets_it_added(self):
        """A street or a landmark alone does not tell a stranger which part of the city."""
        self.assertEqual(
            districts.public_area("Kod Cvjetnog placa", "Donji grad"),
            "Kod Cvjetnog placa, Donji grad",
        )

    def test_the_district_is_not_repeated_when_the_typed_text_names_it(self):
        """ "Trešnjevka, Trešnjevka - sjever" reads like a mistake."""
        for typed in (
            "Trešnjevka, kod tržnice",
            "TREŠNJEVKA - SJEVER",
            "tresnjevka-sjever, Nova cesta",
            "Tresnjevka",
        ):
            with self.subTest(typed=typed):
                self.assertEqual(districts.public_area(typed, "Trešnjevka - sjever"), typed)

    def test_either_place_in_a_double_name_counts(self):
        """Someone in Žitnjak writes "Žitnjak", not "Peščenica - Žitnjak"."""
        self.assertEqual(districts.public_area("zitnjak", "Peščenica - Žitnjak"), "zitnjak")
        self.assertEqual(districts.public_area("Medveščak", "Gornji grad - Medveščak"), "Medveščak")

    def test_a_compass_word_alone_does_not_name_the_district(self):
        """ "Sjever" in a description of the place is not "Trešnjevka - sjever"."""
        self.assertEqual(
            districts.public_area("Sjever parka", "Trešnjevka - sjever"),
            "Sjever parka, Trešnjevka - sjever",
        )

    def test_typed_text_the_district_only_completes_becomes_the_district(self):
        """ "Dubrava, Gornja Dubrava" says the same thing twice."""
        self.assertEqual(districts.public_area("Dubrava", "Gornja Dubrava"), "Gornja Dubrava")
        self.assertEqual(districts.public_area("dubrava.", "Donja Dubrava"), "Donja Dubrava")
