"""The helpers of the walking sheets (route_walk.py, build_sheet.py) on made-up inputs."""
import math
import sys
import unittest
from unittest import mock
from pathlib import Path

import numpy as np
from shapely.geometry import Point, box

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from build_sheet import MAP, Labels, contour, corner, legend_rows, sea  # noqa: E402
import route_walk  # noqa: E402
from route_walk import climbing, public, ride, shortest  # noqa: E402


class Walk(unittest.TestCase):
    def test_public(self):
        """Private ways are left out, unless walkers may use them."""
        self.assertTrue(public({"highway": "footway"}))
        self.assertFalse(public({"highway": "footway", "access": "private"}))
        self.assertTrue(public({"highway": "track", "access": "private", "foot": "yes"}))
        self.assertFalse(public({"highway": "residential", "foot": "no"}))
        self.assertFalse(public({"highway": "motorway"}))

    def test_climbing(self):
        """Only real climbs count, each from its lowest to its highest point."""
        self.assertEqual(climbing([50, 51, 50, 51, 50]), 0)
        self.assertEqual(climbing([50, 100, 50, 80]), 80)
        self.assertEqual(climbing([50, 80, 79, 100]), 50)  # a dip of 1 m doesn't matter
        self.assertEqual(climbing([100, 50]), 0)

    def test_shortest(self):
        """The way with the lowest cost, not the fewest metres."""
        graph = {"a": [("b", 10, 1, 17), ("c", 7, 2, 7)], "b": [], "c": [("b", 7, 3, 7)]}
        self.assertEqual(shortest(graph, "a", "b"), [("c", 2), ("b", 3)])


    def test_ride(self):
        """The funicular's line, from the lower to the upper place, over one side of its passing loop."""
        def w(i, *nodes):
            return {"id": i, "type": "way", "nodes": list(nodes), "geometry": nodes}
        places = {1: (0, 0), 2: (10, 0), 3: (15, 1), 4: (15, -3), 5: (20, 0), 6: (30, 0)}
        ways = [w(1, 6, 5), w(2, 2, 3, 5), w(3, 2, 4, 5), w(4, 1, 2)]
        with mock.patch.object(route_walk, "load", lambda osm, layer: ways), \
                mock.patch.object(route_walk, "way", lambda e: [places[n] for n in e["nodes"]]):
            self.assertEqual(ride(None, (1, 1), (29, 1)), [places[n] for n in (1, 2, 3, 5, 6)])


class Sheet(unittest.TestCase):
    def test_legend_rows(self):
        """The legend explains only what the sheet has."""
        data = dict(trams=[], buses=[], points=[{"ride": True}], ride_words="Standseilbahn")
        words = [w for _, w in legend_rows(data, False, False)]
        self.assertIn("Standseilbahn", words)
        self.assertFalse([w for w in words if w.startswith(("Bus", "Straßenbahn", "Toilette", "Stadtmauer"))])

    def test_sea(self):
        """The water is on the right of the coastline; an island in it stays dry."""
        coast = [[(50, -10), (50, 110)][::-1], [(20, 20), (30, 20), (30, 30), (20, 30), (20, 20)]]  # southwards: the sea is in the west
        wet = sea(coast, box(0, 0, 100, 100))
        self.assertAlmostEqual(wet.area, 50 * 100 - 10 * 10)
        self.assertTrue(wet.contains(Point(5, 5)))
        self.assertFalse(wet.contains(Point(25, 25)) or wet.contains(Point(70, 50)))

    def test_sea_with_a_thin_quay(self):
        """A quay narrower than the look to the side doesn't flood the land (Livorno, 2026-12-26)."""
        coast = [[(50, 110), (50, 60), (30, 60), (30, 59.9), (50, 59.9), (50, -10)]]
        wet = sea(coast, box(0, 0, 100, 100))
        self.assertTrue(wet.contains(Point(10, 50)))
        self.assertFalse(wet.contains(Point(70, 50)))

    def test_contour(self):
        """Around a round hill, a contour line is one closed circle at the right distance."""
        x = np.arange(-50, 51, 2.0)
        z = 100 - np.hypot(*np.meshgrid(x, x))
        lines = contour(z, x, x, 70)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].is_ring)
        for p in lines[0].coords:
            self.assertAlmostEqual(math.hypot(*p), 30, delta=.1)

    def test_corner(self):
        """The legend stays inside the map, in the corner that the sheet names."""
        for where in ("sw", "ne"):
            b = corner(where, 60, 70)
            self.assertTrue(MAP.contains(b))
            self.assertAlmostEqual(b.area, 60 * 70)
        self.assertLess(corner("ne", 60, 70).centroid.y, corner("sw", 60, 70).centroid.y)
        self.assertGreater(corner("ne", 60, 70).centroid.x, corner("sw", 60, 70).centroid.x)

    def test_names_keep_clear(self):
        """A name goes to the side that's free."""
        labels = Labels(box(0, 0, 100, 100))
        labels.add(box(50, 0, 100, 100))
        x, _ = labels.place(48, 50, "Arcetri", 3, 1)
        self.assertLess(x, 40)
        self.assertFalse(labels.problems)


if __name__ == "__main__":
    unittest.main()
