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

    def test_at_the_same_place_there_and_back(self):
        there, back = (schema.outline(schema.path(self.layout(True), "a", w)) for w in (0, 1))
        for p, q in zip(there, back[::-1]):
            self.assertLess(math.dist(p, q), 1e-6)


class Bends(unittest.TestCase):
    def test_the_innermost_line_has_the_styles_radius_whatever_the_widest_corridor(self):
        layout = small()
        layout["corridors"]["wide"] = {"name": "wide", "points": [[0, 99], [50, 99]], "lanes": [""] * 12}
        radii = [next(p[3] for p in schema.path(layout, k) if p[0] == "A") for k in ("b", "a")]
        self.assertAlmostEqual(radii[0], 3)
        self.assertAlmostEqual(radii[1], 5)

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

    def test_the_loops_run_one_way(self):
        self.assertEqual({c for c, _ in schema.one_way(self.layout)}, {"poggetto", "dalmazia", "cavour", "marmora", "san_marco"})


class Names(unittest.TestCase):
    def test_a_name_in_two_parts_is_on_two_lines(self):
        self.assertEqual(build.split("Strozzi - Fallaci"), ["Strozzi –", "Fallaci"])

    def test_a_short_name_stays_whole(self):
        self.assertEqual(build.split("Ponte all'Asse"), ["Ponte all'Asse"])


class Florence(unittest.TestCase):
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
        self.layout["corridors"]["novoli"]["stops"][0]["names"].pop(1)
        self.assertEqual(len(self.compare()), 2)

    def test_a_stop_on_the_wrong_side_of_a_loop_is_found(self):
        a, b = (self.layout["corridors"][k]["stops"][0]["names"] for k in ("cavour", "marmora"))
        a[0], b[0] = b[0], a[0]
        self.assertEqual(len(self.compare()), 2)

    def test_the_real_map_has_nothing(self):
        self.assertEqual(self.found(), [])

    def test_a_one_way_stretch_needs_its_arrow(self):
        del self.layout["corridors"]["dalmazia"]["arrows"]
        self.assertEqual(self.found(), ["line T1 runs one way in dalmazia, without an arrow"])


if __name__ == "__main__":
    unittest.main()
