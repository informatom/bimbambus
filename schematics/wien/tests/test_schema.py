"""The diagram's geometry on small made-up layouts, and the real layout against OSM's stops."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
import schema  # noqa: E402
import stops  # noqa: E402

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
    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def test_back_is_the_same_way_unless_given(self):
        self.assertEqual(schema.back(["a", "@Hub", "-b"]), ["b", "@Hub", "-a"])

    def test_no_line_runs_one_way(self):
        self.assertEqual(schema.one_way(self.layout), {})

    def test_a_line_in_two_parts_has_the_ends_of_both(self):
        self.assertEqual(schema.terminals(self.layout, "S1"), ["Praterstern", "Südtiroler Platz – Hauptbahnhof", "Liesing"])

    def test_where_a_line_leaves_the_city_isnt_an_end(self):
        self.assertEqual(schema.terminals(self.layout, "S7"), ["Praterstern", "St. Marx"])
        self.assertEqual(schema.terminals(self.layout, "S60"), [])

    def test_a_line_that_leaves_the_city_goes_on_past_its_last_stop(self):
        end = schema.ends(self.layout, "S40")[1]
        self.assertEqual(end, tuple(self.layout["corridors"]["nussdorf"]["exit"]["at"]))


class StopsFromOsm(unittest.TestCase):
    def test_a_line_is_cut_where_its_closed(self):
        self.assertEqual(stops.parts(["Traisengasse", "Praterstern", "Hauptbahnhof", "Meidling"]),
                         [["Traisengasse", "Praterstern"], ["Hauptbahnhof", "Meidling"]])

    def test_the_u2s_extension_isnt_open(self):
        self.assertNotIn("Pilgramgasse", (ROOT / "assets/lines/U2.json").read_text())


class Vienna(unittest.TestCase):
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
        self.layout["corridors"]["aspern"]["stops"][0]["names"].pop(3)
        self.assertEqual(self.compare(), [f"line U2 to {v}: missing ['Lina-Loos-Platz'], too many []" for v in ("Seestadt", "Karlsplatz")])

    def test_a_line_that_osm_ends_too_early_needs_its_entry(self):
        for v in self.layout.pop("osm_shorter"):
            self.assertTrue(any(d.startswith(f"line {v['line']}: ") for d in self.compare()))

    def test_osm_has_caught_up(self):
        self.layout["osm_shorter"][1]["end"] = "Simmering"
        self.assertIn("line S80: OSM no longer has Simmering as an end", self.compare())

    def test_a_part_that_osm_lacks_is_found(self):
        self.layout["lines"]["S40"]["second"] = ["zentralfriedhof"]
        self.layout["corridors"]["zentralfriedhof"]["lanes"].append("S40")
        self.assertIn("line S40: OSM has no way from St. Marx to Kaiserebersdorf", self.compare())

    def test_the_real_map_has_nothing(self):
        self.assertEqual(self.found(), [])

    def test_the_crossing_needs_its_entry(self):
        self.layout["crossings"].clear()
        self.assertEqual(self.found(), ["lines S7 and S80 touch outside a hub at 401,321"])


if __name__ == "__main__":
    unittest.main()
