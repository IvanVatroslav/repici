"""reports/geo.py: the public point is a grid cell's centre, never the exact pin."""

import math

from django.test import SimpleTestCase, override_settings

from reports import geo

GRID = 150
ROW_HEIGHT = GRID / geo.METERS_PER_DEGREE_LAT  # one grid row in degrees of latitude


def metres_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    north = (a[0] - b[0]) * geo.METERS_PER_DEGREE_LAT
    east = (a[1] - b[1]) * geo.METERS_PER_DEGREE_LAT * math.cos(math.radians(a[0]))
    return math.hypot(north, east)


class SnapToGridTests(SimpleTestCase):
    def test_pins_in_one_cell_get_the_same_public_point(self):
        """Two reports from one building must not be told apart by their public points."""
        first = geo.snap_to_grid(45.8150, 15.9819, GRID)
        second = geo.snap_to_grid(45.8151, 15.9820, GRID)
        self.assertEqual(first, (45.814544, 15.981498))
        self.assertEqual(second, first)

    def test_a_pin_on_a_grid_line_is_moved_to_the_cell_centre(self):
        """Rounding to the nearest line would publish a pin that sits on a line exactly."""
        on_a_corner = (ROW_HEIGHT * 3, 0.0)
        lat, lng = geo.snap_to_grid(*on_a_corner, GRID)
        self.assertAlmostEqual(lat, ROW_HEIGHT * 3.5, places=6)
        self.assertGreater(lng, 0.0005)

    def test_the_public_point_stays_within_one_cell_of_the_pin(self):
        """ "About 150 m": far enough to hide a house, near enough to search the right streets."""
        half_diagonal = GRID * math.sqrt(2) / 2
        for pin in ((45.8150, 15.9819), (45.7771, 15.9003), (46.5, 13.5), (42.4, 18.9)):
            with self.subTest(pin=pin):
                moved = metres_between(pin, geo.snap_to_grid(*pin, GRID))
                self.assertLessEqual(moved, half_diagonal + 1)

    def test_neighbouring_rows_are_one_grid_step_apart(self):
        """The step must be metres, not degrees: a wrong unit would hide nothing or a whole city."""
        lat_a, _ = geo.snap_to_grid(45.8150, 15.9819, GRID)
        lat_b, _ = geo.snap_to_grid(45.8150 + ROW_HEIGHT, 15.9819, GRID)
        self.assertAlmostEqual((lat_b - lat_a) * geo.METERS_PER_DEGREE_LAT, GRID, delta=0.2)

    def test_cells_south_of_the_equator_and_west_of_greenwich_are_whole(self):
        """Truncating instead of flooring would make the cells around zero twice as large."""
        self.assertEqual(geo.snap_to_grid(-33.9, -70.6, GRID), (-33.900243, -70.600732))
        north, _ = geo.snap_to_grid(ROW_HEIGHT / 4, 10.0, GRID)
        south, _ = geo.snap_to_grid(-ROW_HEIGHT / 4, 10.0, GRID)
        self.assertNotEqual(north, south)

    @override_settings(PUBLIC_GRID_METERS=1000)
    def test_the_grid_size_comes_from_the_setting(self):
        """PUBLIC_GRID_METERS is the one place the operator sets how coarse public points are."""
        self.assertEqual(
            geo.snap_to_grid(45.8150, 15.9819), geo.snap_to_grid(45.8150, 15.9819, 1000)
        )
        self.assertNotEqual(
            geo.snap_to_grid(45.8150, 15.9819), geo.snap_to_grid(45.8150, 15.9819, GRID)
        )


class PointTests(SimpleTestCase):
    def test_a_point_is_longitude_first(self):
        """PostGIS wants (x, y) = (longitude, latitude); swapped, Zagreb lands in Somalia."""
        point = geo.make_point(45.8150, 15.9819)
        self.assertEqual((point.x, point.y, point.srid), (15.9819, 45.8150, 4326))

    @override_settings(PUBLIC_GRID_METERS=GRID)
    def test_the_public_point_of_a_pin_is_its_snapped_point(self):
        """What is stored as public_location is the snapped point, in the same coordinate system."""
        public = geo.public_point_for(geo.make_point(45.8150, 15.9819))
        self.assertEqual((public.y, public.x, public.srid), (45.814544, 15.981498, 4326))
