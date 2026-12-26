"""The diagram's geometry on small made-up layouts, and the real layout against OSM's stops."""
import copy
import math
import sys
import unittest
from pathlib import Path

from shapely.geometry import LineString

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
        v["lines"]["a"]["route"] = ["in", "@Hub", "out"] if hub else ["in", "out"]
        return v

    def test_only_in_a_hub(self):
        with self.assertRaisesRegex(ValueError, "outside a hub"):
            schema.path(self.layout(False), "a")

    def test_moves_to_the_other_lane_around_the_hubs_middle(self):
        pts = schema.outline(schema.path(self.layout(True), "a"))
        self.assertEqual((pts[0][1], pts[-1][1]), (-1, 1))
        moving = [x for x, y in pts if abs(y) < .99]
        self.assertTrue(all(20 <= x <= 30 for x in moving))


class Graz(unittest.TestCase):
    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def test_23_begins_after_6(self):  # it needn't cross it (user, 2026-12-27)
        half = self.layout["style"]["width"] / 2
        six, new = (LineString(schema.outline(schema.path(self.layout, v))).buffer(half, cap_style="flat") for v in ("6", "23"))
        self.assertGreater(six.distance(new), .5)

    def test_every_line_has_osms_stops_in_order(self):
        self.assertEqual(schema.compare(self.layout, ROOT / "assets/lines"), [])

    def test_a_missing_stop_is_found(self):
        v = copy.deepcopy(self.layout)
        v["corridors"]["finanzamt"]["stops"][0]["names"].pop(1)
        self.assertEqual(len(schema.compare(v, ROOT / "assets/lines")), 4)  # 4 and 5, both ways

    def test_a_stop_osm_lacks_needs_its_entry(self):
        v = copy.deepcopy(self.layout)
        self.assertIn("Münzgrabenkirche", [s[0] for s in schema.sequence(v, "16")])
        v["osm_lacks"] = []
        found = schema.compare(v, ROOT / "assets/lines")
        self.assertEqual(len(found), 2)  # 16, both ways
        self.assertTrue(all("too many ['Münzgrabenkirche']" in d for d in found))

    def test_swapped_stops_are_found(self):
        v = copy.deepcopy(self.layout)
        v["corridors"]["krenngasse"]["stops"][0]["names"][1:3] = v["corridors"]["krenngasse"]["stops"][0]["names"][2:0:-1]
        self.assertTrue(all("other order" in d for d in schema.compare(v, ROOT / "assets/lines")))
        self.assertEqual(len(schema.compare(v, ROOT / "assets/lines")), 4)


class Checks(unittest.TestCase):
    def found(self, layout):
        _, paths, boxes, drawn = build.draw(layout)
        return build.check(layout, paths, boxes, drawn)

    def test_the_real_map_has_nothing(self):
        self.assertEqual(self.found(schema.load(ROOT / "layout.toml")), [])

    def test_lines_on_top_of_each_other_in_a_hub_are_found(self):
        v = schema.load(ROOT / "layout.toml")
        del v["hubs"]["Jakominiplatz"]["change"]  # 16 ran on top of 4 (user, 2026-12-27)
        found = self.found(v)
        self.assertEqual(len(found), 1)
        self.assertIn("lines 4 and 16 overlap in a hub", found[0])


if __name__ == "__main__":
    unittest.main()
