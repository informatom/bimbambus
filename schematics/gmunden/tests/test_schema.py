"""The diagram's geometry on small made-up layouts, and the real layout against OSM's stops."""
import math
import sys
import unittest
from pathlib import Path

from shapely.geometry import Point, Polygon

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
        there, back = (schema.outline(schema.path(layout, "161", w)) for w in (0, 1))
        for p, q in zip(there, back[::-1]):
            self.assertLess(math.dist(p, q), 1e-6)

    def test_a_hub_may_give_a_line_a_bend_of_its_own(self):
        layout = small()
        layout["hubs"] = {"Hub": {"name": "Hub", "at": [50, 0], "size": [10, 10], "bend": {"a": 1}}}
        layout["corridors"] = {"in": {"name": "in", "points": [[0, 0], [50, 0]], "lanes": ["a", "b"], "stops": [stop("Start", 0, 0)]},
                               "out": {"name": "out", "points": [[50, 0], [50, 50]], "lanes": ["a", "b"], "stops": [stop("End", 50, 50)]}}
        layout["lines"] = {k: {"route": ["in", "@Hub", "out"]} for k in "ab"}
        radii = {k: next(p[3] for p in schema.path(layout, k) if p[0] == "A") for k in "ab"}
        self.assertAlmostEqual(radii["a"], 1)
        self.assertAlmostEqual(radii["b"], 3)


class Hubs(unittest.TestCase):
    def test_a_line_starts_in_a_hub_whichever_end_of_the_corridor_is_there(self):
        for points in ([[25, 0], [50, 0]], [[50, 0], [25, 0]]):
            layout = small()
            layout["hubs"] = {"Hub": {"name": "Hub", "at": [25, 0], "size": [10, 10]}}
            layout["corridors"] = {"out": {"name": "out", "points": points, "lanes": ["a", "b"], "stops": [stop("End", 50, 0)]}}
            layout["lines"] = {"a": {"route": ["@Hub", "out" if points[0][0] == 25 else "-out"]}}
            start, end = schema.ends(layout, "a")
            self.assertEqual((start[0], end[0]), (25, 50))
            self.assertEqual(start[1], end[1])  # in its lane


class Ways(unittest.TestCase):
    """Lines whose way back is another one, or with two routes."""

    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def test_back_is_the_same_way_unless_given(self):
        self.assertEqual(schema.back(["a", "@Hub", "-b"]), ["b", "@Hub", "-a"])

    def test_a_stop_on_the_way_twice(self):
        self.assertEqual([s[0] for s in schema.sequence(self.layout, "511", 1)].count("Molkerei"), 2)

    def test_the_loop_at_weinberghof_runs_one_way(self):
        self.assertEqual(schema.one_way(self.layout)["fichtenweg", "513"], 1)


class Ships(unittest.TestCase):
    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def test_a_way_with_a_stage_in_between_is_two_links(self):
        self.assertEqual(schema.osm_ship_links(["A - B - C", "C - B"]), {frozenset("AB"), frozenset("BC")})

    def test_the_ships_ways_are_at_45_or_90_degrees(self):
        for g in build.ship_lines(self.layout):
            (a, b), (c, d) = g.coords
            self.assertTrue(a == c or b == d or abs(a - c) == abs(b - d), g.wkt)

    def test_the_landing_stages_lie_on_the_shore(self):
        shore = Polygon(self.layout["lake"]["points"]).exterior
        for s in self.layout["ships"]["stops"]:
            self.assertLess(shore.distance(Point(s["at"])), .01, s["name"])

    def test_a_missing_way_is_found(self):
        self.layout["ships"]["links"].pop(0)
        _, paths, boxes, drawn = build.draw(self.layout)
        self.assertEqual(build.check(self.layout, paths, boxes, drawn), ["OSM: ships differ between Gmunden and Grünbergseilbahn"])


class Gmunden(unittest.TestCase):
    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def compare(self):
        return schema.compare(self.layout, ROOT / "assets/lines")

    def found(self):
        _, paths, boxes, drawn = build.draw(self.layout)
        return build.check(self.layout, paths, boxes, drawn)

    def test_every_line_has_osms_stops_in_order_both_ways(self):
        self.assertEqual(self.compare(), [])

    def test_osms_other_names_need_their_entry(self):
        del self.layout["alias"]
        self.assertEqual({d.split(" to ")[0] for d in self.compare()}, {"line 161", "line 512"})

    def test_a_missing_stop_is_found(self):
        self.layout["corridors"]["vorchdorf"]["stops"].pop(2)
        self.assertEqual(len(self.compare()), 2)

    def test_a_stop_one_way_only_needs_its_entry(self):
        del self.layout["corridors"]["promenade"]["stops"][1]["towards"]
        self.assertEqual(self.compare(), ["line 513 to Cumberlandpark: missing [], too many ['Bezirkshauptmannschaft']"])

    def test_the_real_map_has_nothing(self):
        self.assertEqual(self.found(), [])

    def test_a_crossing_needs_its_entry(self):
        self.layout["crossings"].pop(1)
        self.assertEqual(len(self.found()), 1)

    def test_a_one_way_stretch_needs_its_arrow(self):
        del self.layout["corridors"]["feldstrasse"]["arrows"]
        self.assertEqual(self.found(), ["line 511 runs one way in feldstrasse, without an arrow"])


if __name__ == "__main__":
    unittest.main()
