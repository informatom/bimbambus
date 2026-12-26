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


class Ways(unittest.TestCase):
    """A line whose way back is another one."""

    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def test_back_is_the_same_way_unless_given(self):
        self.assertEqual(schema.back(["a", "@Hub", "-b"]), ["b", "@Hub", "-a"])

    def test_3_and_stb_run_around_the_centre_one_way(self):
        single = schema.one_way(self.layout)
        self.assertEqual({line for _, line in single}, {"3", "STB"})
        self.assertEqual(single["buerger", "3"], 1)  # north
        self.assertEqual(single["suedtiroler", "3"], -1)  # south, to Hauptbahnhof
        self.assertNotIn(("buerger", "1"), single)


class Innsbruck(unittest.TestCase):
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
        self.layout["corridors"]["amras"]["stops"][0]["names"].pop(2)
        self.assertEqual(len(self.compare()), 2)

    def test_a_wrong_way_back_is_found(self):
        del self.layout["lines"]["3"]["back"]
        found = self.compare()
        self.assertEqual(len(found), 1)
        self.assertIn("line 3 to Anichstraße/Rathausgalerien: missing ['Hauptbahnhof', 'Triumphpforte/Casino']", found[0])

    def test_a_stop_one_way_only_needs_its_entry(self):
        del self.layout["corridors"]["saggen"]["stops"][1]["towards"]
        found = self.compare()
        self.assertEqual(len(found), 2)  # 1 and 6, from Mühlauer Brücke
        self.assertTrue(all("too many ['Haydnplatz']" in d for d in found))

    def test_a_stop_osm_lacks_one_way_needs_its_entry(self):
        self.layout["osm_lacks"] = []
        self.assertEqual(self.compare(), ["line 6 to Mühlauer Brücke: missing [], too many ['Bergisel']"])

    def test_the_real_map_has_nothing(self):
        self.assertEqual(self.found(), [])

    def test_a_crossing_needs_its_entry(self):
        self.layout["crossings"] = []
        found = self.found()
        self.assertEqual(sorted(d.split(" touch")[0] for d in found), ["lines 1 and 5", "lines 5 and 6", "lines 5 and STB"])

    def test_a_one_way_stretch_needs_its_arrow(self):
        del self.layout["corridors"]["bahnhof"]["arrows"]
        self.assertEqual(self.found(), ["line STB runs one way in bahnhof, without an arrow"])


if __name__ == "__main__":
    unittest.main()
