"""The diagram's geometry on small made-up layouts, and the real layout against OSM's stops."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
import schema  # noqa: E402

STYLE = {"pitch": 2, "width": 1, "radius": 3}


def stop(name, x, y):
    return {"from": [x, y], "to": [x, y], "names": [[name, "r"]]}


def small():
    """a and b run east together, then turn south together."""
    return {"style": STYLE, "hubs": {}, "lines": {"a": {"route": ["one"]}, "b": {"route": ["one"]}},
            "corridors": {"one": {"name": "one", "points": [[0, 0], [50, 0], [50, 50]], "lanes": ["a", "b"],
                                  "stops": [stop("Start", 0, 0), stop("End", 50, 50)]}}}


class Lanes(unittest.TestCase):
    def test_first_lane_is_on_the_left(self):
        c = small()["corridors"]["one"]
        pts = schema.place(c, [10, 0], 2, ["a", "b"])[1]
        self.assertEqual(pts, {"a": (10, -1), "b": (10, 1)})  # east: left is up

    def test_bends_share_their_centre(self):
        arcs = {k: next(p for p in schema.path(small(), k) if p[0] == "A") for k in "ab"}
        self.assertAlmostEqual(arcs["a"][3] - arcs["b"][3], 2)  # one pitch more on the outside
        centre = {k: (p[1][0], p[2][1]) for k, p in arcs.items()}
        for i in (0, 1):
            self.assertAlmostEqual(centre["a"][i], centre["b"][i])

    def test_against_the_points_is_the_same_path(self):
        there, back = small(), small()
        back["lines"]["a"]["route"] = ["-one"]
        a, b = (schema.outline(schema.path(v, "a")) for v in (there, back))
        for p, q in zip(a, b[::-1]):
            self.assertLess(math.dist(p, q), 1e-6)


class LaneChange(unittest.TestCase):
    def layout(self, hub):
        v = small()
        v["hubs"] = {"Hub": {"name": "Hub", "at": [25, 0], "size": [10, 10]}}
        v["corridors"] = {"in": {"name": "in", "points": [[0, 0], [25, 0]], "lanes": ["a", "b"], "stops": [stop("Start", 0, 0)]},
                          "out": {"name": "out", "points": [[25, 0], [50, 0]], "lanes": ["b", "a"], "stops": [stop("End", 50, 0)]}}
        v["lines"] = {k: {"route": ["in", "@Hub", "out"] if hub else ["in", "out"]} for k in "ab"}
        return v

    def test_only_in_a_hub(self):
        with self.assertRaisesRegex(ValueError, "outside a hub"):
            schema.path(self.layout(False), "a")

    def test_moves_to_the_other_lane_around_the_hubs_middle(self):
        pts = schema.outline(schema.path(self.layout(True), "a"))
        self.assertEqual((pts[0][1], pts[-1][1]), (-1, 1))
        moving = [x for x, y in pts if abs(y) < .99]
        self.assertTrue(all(20 <= x <= 30 for x in moving))


class Bends(unittest.TestCase):
    def test_the_innermost_line_has_the_styles_radius_whatever_the_widest_corridor(self):
        layout = small()
        layout["corridors"]["wide"] = {"name": "wide", "points": [[0, 99], [50, 99]], "lanes": [""] * 12}
        radii = [next(p[3] for p in schema.path(layout, k) if p[0] == "A") for k in ("b", "a")]
        self.assertAlmostEqual(radii[0], 3)
        self.assertAlmostEqual(radii[1], 5)

    def test_a_lane_changes_at_the_same_place_there_and_back(self):
        layout = schema.load(ROOT / "layout.toml")
        there, back = (schema.outline(schema.path(layout, "12", w)) for w in (0, 1))
        for p, q in zip(there, back[::-1]):
            self.assertLess(math.dist(p, q), 1e-6)


class Ways(unittest.TestCase):
    """A line whose way back is another one."""

    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def test_back_is_the_same_way_unless_given(self):
        self.assertEqual(schema.back(["a", "@Hub", "-b"]), ["b", "@Hub", "-a"])

    def test_eight_lines_run_out_on_the_left_bank_and_back_on_the_right(self):
        single = schema.one_way(self.layout)
        for bank in ("rudolfskai", "imberg"):
            self.assertEqual({k: v for (c, k), v in single.items() if c == bank}, dict.fromkeys(("3", "5", "6", "7", "8", "9", "10", "14"), 1))


class Salzburg(unittest.TestCase):
    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def compare(self):
        return schema.compare(self.layout, ROOT / "assets/lines")

    def found(self):
        _, paths, boxes, drawn = build.draw(self.layout)
        return build.check(self.layout, paths, boxes, drawn)

    def test_every_line_has_osms_stops_in_order_both_ways(self):
        self.assertEqual(self.compare(), [])

    def test_a_missing_stop_is_found(self):
        self.layout["corridors"]["aigen"]["stops"][0]["names"].pop(2)
        self.assertEqual(len(self.compare()), 2)

    def test_a_stop_one_way_only_needs_its_entry(self):
        del self.layout["corridors"]["kongress"]["stops"][0]["towards"]
        found = self.compare()
        self.assertEqual(len(found), 6)
        self.assertTrue(all("too many ['Kongresshaus']" in d for d in found))

    def test_the_real_map_has_nothing(self):
        self.assertEqual(self.found(), [])

    def test_a_crossing_needs_its_entry(self):
        self.layout["crossings"].pop(0)
        self.assertEqual(len(self.found()), 16)  # four lines over four

    def test_lines_on_top_of_each_other_in_a_hub_are_found(self):
        del self.layout["hubs"]["Ferdinand-Hanusch-Platz"]["change"]
        self.assertTrue(any("overlap in a hub" in d for d in self.found()))

    def test_a_one_way_stretch_needs_its_arrow(self):
        del self.layout["corridors"]["fuerstenbrunn"]["arrows"]
        self.assertEqual(self.found(), ["line 8 runs one way in fuerstenbrunn, without an arrow"])


if __name__ == "__main__":
    unittest.main()
