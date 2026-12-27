"""The diagram's geometry on small made-up layouts, and the real layout against the lines' stops."""
import itertools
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
    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def test_back_is_the_same_way_unless_given(self):
        self.assertEqual(schema.back(["a", "@Hub", "-b"]), ["b", "@Hub", "-a"])

    def test_only_the_44s_loop_runs_one_way(self):
        self.assertEqual(schema.one_way(self.layout), {("krawarik", "44"): 1, ("thalia_west", "44"): -1, ("ottakring_nord", "44"): -1})

    def test_the_lines_on_the_ring_have_the_right_ends(self):
        self.assertEqual({k: schema.terminals(self.layout, k) for k in ("1", "2", "71", "D")},
                         {"1": ["Stefan-Fadinger-Platz", "Prater, Hauptallee"], "2": ["Dornbach", "Friedrich-Engels-Platz"],
                          "71": ["Schottenring", "Kaiserebersdorf, Zinnergasse"], "D": ["Nußdorf, Beethovengang", "Absberggasse"]})


    def test_the_lines_to_the_guertel_have_the_right_ends(self):
        self.assertEqual({k: schema.terminals(self.layout, k) for k in ("5", "6", "9", "12", "18", "52", "60", "62", "O")},
                         {"5": ["Praterstern", "Westbahnhof"], "6": ["Burggasse-Stadthalle", "Geiereckstraße"],
                          "9": ["Gersthof, Wallrißstraße", "Westbahnhof"], "12": ["Hillerstraße", "Josefstädter Straße"],
                          "18": ["Burggasse-Stadthalle", "Stadion"], "52": ["Westbahnhof", "Baumgarten"], "60": ["Westbahnhof", "Rodaun"],
                          "62": ["Quartier Belvedere", "Lainz, Wolkersbergenstraße"], "O": ["Raxstraße", "Bruno-Marek-Allee"]})

    def test_the_lines_in_the_outer_districts_have_the_right_ends(self):
        self.assertEqual({k: schema.terminals(self.layout, k) for k in ("10", "11", "25", "26", "27", "30")},
                         {"10": ["Dornbach", "Unter St. Veit, Hummelgasse"], "11": ["Otto-Probst-Platz", "Kaiserebersdorf, Zinnergasse"],
                          "25": ["Floridsdorf", "Aspern, Oberdorfstraße"], "26": ["Strebersdorf, Meriangasse", "Hausfeldstraße"],
                          "27": ["Strebersdorf, Meriangasse", "Aspern Nord"], "30": ["Floridsdorf", "Stammersdorf"]})

    def test_the_u_bahn_has_the_right_ends(self):
        self.assertEqual({k: schema.terminals(self.layout, k) for k in ("U1", "U2", "U3", "U4", "U6")},
                         {"U1": ["Leopoldau", "Oberlaa"], "U2": ["Oper/Karlsplatz", "Seestadt"], "U3": ["Ottakring", "Simmering"],
                          "U4": ["Hütteldorf", "Heiligenstadt"], "U6": ["Siebenhirten", "Floridsdorf"]})

    def test_the_s_bahn_and_the_badner_bahn_end_or_leave_in_the_right_places(self):
        self.assertEqual({k: schema.terminals(self.layout, k) for k in ("S1", "S2", "S3", "S4", "S7", "S40", "S45", "S50", "S60", "S80", "BB")},
                         {"S1": ["Praterstern", "Hauptbahnhof", "Liesing"], "S2": ["Praterstern", "Hauptbahnhof"], "S3": ["Praterstern", "Hauptbahnhof"],
                          "S4": ["Praterstern", "Hauptbahnhof"], "S7": ["Praterstern", "St. Marx"], "S40": ["Franz-Josefs-Bahnhof"],
                          "S45": ["Hütteldorf", "Handelskai"], "S50": ["Westbahnhof"], "S60": [], "S80": ["Bahnhof Meidling", "Aspern Nord"],
                          "BB": ["Oper/Karlsplatz"]})

    def test_s80_and_s60_pass_matzleinsdorfer_platz(self):
        for line in ("S60", "S80"):
            self.assertNotIn("Matzleinsdorfer Platz", [n for n, _ in schema.sequence(self.layout, line)])

    def test_all_lines_are_there_the_thickest_first(self):
        u_bahn, s_bahn, trams = build.ranks(self.layout)
        self.assertEqual(sorted(u_bahn), ["U1", "U2", "U3", "U4", "U6"])
        self.assertEqual(sorted(s_bahn), ["S1", "S2", "S3", "S4", "S40", "S45", "S50", "S60", "S7", "S80"])
        self.assertEqual(len(trams), 30)  # 29 and the Badner Bahn

    def test_u_bahn_s_bahn_and_trams_change_only_in_hubs(self):
        rank = {k: i for i, lines in enumerate(build.ranks(self.layout)) for k in lines}
        at = {}
        for c in self.layout["corridors"].values():
            for name, _, _, on, _ in schema.stops(c):
                at.setdefault(name, set()).update(rank[v] for v in on)
        self.assertEqual({n for n, v in at.items() if len(v) > 1}, set())  # a stop with one name is one box

    def test_lines_of_one_colour_never_meet_at_a_stop(self):
        at = {k: {n for w in range(len(schema.routes(self.layout, k))) for n, _ in schema.sequence(self.layout, k, w)} for k in self.layout["lines"]}
        for a, b in itertools.combinations(at, 2):
            if self.layout["lines"][a]["colour"] == self.layout["lines"][b]["colour"]:
                self.assertEqual(at[a] & at[b], set(), f"{a} and {b}")


class Names(unittest.TestCase):
    def test_street_words_are_short(self):
        for name, short in (("Lange Gasse", "Lange G."), ("Laudongasse", "Laudong."), ("Friedrich-Engels-|Platz", "Friedrich-Engels-|Pl."),
                            ("Kaiserstraße/Burggasse", "Kaiserstr./Burgg."), ("Alser Straße", "Alser Str."), ("Gersthof", "Gersthof")):
            self.assertEqual(build.shorten(name), short)


class Room(unittest.TestCase):
    def test_the_narrow_font_is_narrower(self):
        self.assertLess(build.text_width("Klosterneuburger", 3, True, True), .85 * build.text_width("Klosterneuburger", 3, True))

    def test_names_side_by_side_need_more_room_than_one_above_the_other(self):
        a = build.box(0, 0, 10, 2)
        self.assertTrue(build.close(a, build.box(11, 0, 20, 2)))
        self.assertFalse(build.close(a, build.box(11.2, 0, 20, 2)))
        self.assertFalse(build.close(a, build.box(0, 2.6, 10, 5)))


class OverTheUBahn(unittest.TestCase):
    """The U-Bahn from west to east, a tram from north to south over it."""
    def layout(self, stop_y=20):
        v = small()
        v["corridors"] = {"west_east": {"name": "west_east", "points": [[0, 0], [60, 0]], "lanes": ["U1"], "stops": [stop("West", 0, 0), stop("East", 60, 0)]},
                          "north_south": {"name": "north_south", "points": [[30, -30], [30, 30]], "lanes": ["a"], "stops": [stop("North", 30, -30), stop("South", 30, stop_y)]}}
        v["lines"] = {"U1": {"route": ["west_east"], "width": 2}, "a": {"route": ["north_south"]}}
        return v

    def paths(self, layout):
        return {k: [schema.path(layout, k)] for k in layout["lines"]}

    def test_the_crossing_is_found(self):
        v = self.layout()
        self.assertEqual([(a, b, p.x, p.y) for a, b, p in build.crossings(v, self.paths(v))], [("a", "U1", 30, 0)])

    def test_a_hub_there_is_no_crossing(self):
        v = self.layout()
        v["hubs"] = {"Hub": {"name": "Hub", "at": [30, 0], "size": [10, 10]}}
        self.assertEqual(build.crossings(v, self.paths(v)), [])


class Boxes(unittest.TestCase):
    """A hub is as large as its lines need."""
    def bounds(self, layout):
        return [round(v, 2) for v in build.hub_boxes(layout)[0].bounds]

    def crossing(self, lanes):
        """One line from west to east, and those in "lanes" from north to south, in a hub at 30, 0."""
        v = OverTheUBahn().layout()
        del v["lines"]["U1"]["width"]
        v["style"] = {"pitch": 2.6, "width": 1.5, "radius": 5}
        v["hubs"] = {"Hub": {"name": "Hub", "at": [30, 0]}}
        v["corridors"] = {n: {"name": n, "points": p, "lanes": k, "stops": [stop(n, *(p[0] if n in ("west", "north") else p[1]))]} for n, p, k in (
            ("west", [[0, 0], [30, 0]], ["U1"]), ("east", [[30, 0], [60, 0]], ["U1"]), ("north", [[30, -30], [30, 0]], lanes), ("south", [[30, 0], [30, 30]], lanes))}
        v["lines"] = {"U1": {"route": ["west", "@Hub", "east"]}, **{k: {"route": ["north", "@Hub", "south"]} for k in lanes}}
        return v

    def test_two_lines_that_cross_need_the_smallest(self):
        self.assertEqual(self.bounds(self.crossing(["a"])), [27.55, -2.45, 32.45, 2.45])

    def test_it_grows_with_the_lines(self):
        x0, y0, x1, y1 = self.bounds(self.crossing(["a", "b", "c"]))
        self.assertEqual((x0, x1), (26.24, 33.76))  # three lanes and the width of a stop
        self.assertEqual((y0, y1), (-2.45, 2.45))

    def test_a_size_in_the_layout_wins(self):
        v = self.crossing(["a"])
        v["hubs"]["Hub"]["size"] = [10, 8]
        self.assertEqual(self.bounds(v), [25, -4, 35, 4])

    def test_every_line_that_stops_runs_through_its_box(self):
        layout = schema.load(ROOT / "layout.toml")
        shapes = build.shapes_of({k: [schema.path(layout, k, w) for w in range(len(schema.routes(layout, k)))] for k in layout["lines"]})
        boxes = dict(zip(layout["hubs"], build.hub_boxes(layout)))
        for k in layout["lines"]:
            for w in range(len(schema.routes(layout, k))):
                for name in {n for n, _ in schema.sequence(layout, k, w)} & set(boxes):
                    self.assertTrue(shapes[k].intersects(boxes[name]), f"{k} at {name}")


class Ring(unittest.TestCase):
    def setUp(self):
        self.layout = schema.load(ROOT / "layout.toml")

    def compare(self):
        return schema.compare(self.layout, ROOT / "assets/lines")

    def found(self):
        _, paths, boxes, drawn = build.draw(self.layout)
        return build.check(self.layout, paths, boxes, drawn)

    def test_every_line_has_its_stops_in_order_both_ways(self):
        self.assertEqual(self.compare(), [])

    def test_a_missing_stop_is_found(self):
        self.layout["corridors"]["stubenring_2"]["stops"] = []
        self.layout["corridors"]["stubenring"]["stops"] = []
        self.assertEqual(self.compare(), [f"line 2 to {v}: missing ['Weihburggasse'], too many []" for v in ("Friedrich-Engels-Platz", "Dornbach")])

    def test_a_stop_one_way_only_needs_its_entry(self):
        row = next(r for r in self.layout["corridors"]["hohe_warte"]["stops"] if "towards" in r)
        del row["towards"]
        self.assertTrue(any("too many ['Döblinger Bad']" in d for d in self.compare()))

    def test_no_number_or_arrow_stands_on_a_stop(self):
        for c in self.layout["corridors"].values():
            for at in c.get("numbers", []) + c.get("arrows", []):
                for name, _, stop_at, _, _ in schema.stops(c):
                    self.assertGreater(math.dist(at, stop_at), 2.4, f"{c['name']}: {name}")

    def test_a_line_that_ends_beyond_another_is_found(self):
        self.layout["hubs"]["Praterstern"]["start"]["S1 nordbahn_2"] = -5  # as it was: over the 5 and the O
        self.assertTrue(any(v.startswith("line S1 ends") and v.endswith("beyond O in Praterstern") for v in self.found()))

    def test_the_numbers_follow_the_name(self):
        boxes = dict(build.draw(self.layout)[2])
        for name in ("Baumgarten [52]", "Grinzing [38]", "Dornbach [2]"):  # name on the left, stop on the left, name on the right
            self.assertGreater(boxes[name].bounds[0], boxes[name.split(" [")[0]].bounds[2])

    def test_the_real_map_has_nothing(self):
        self.assertEqual(self.found(), [])


if __name__ == "__main__":
    unittest.main()
