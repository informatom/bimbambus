"""The helpers in scripts/transit/, with small made-up inputs."""
import math
import unittest

import numpy as np
import shapely
from shapely.geometry import LineString, Point, box

from tests import per_map  # first: it adds scripts/ to the path
from extract_osm_routes import TO_LL, in_order, stop_nodes
from transit import settings as S
from transit.colours import darker, from_oklab, lighter, oklab
from transit.geometry import (cumulative, displace, distances, flag_runs, left_normal, overlap_sum, points_along,
                              short_pieces, smooth, smooth_along, turn)
from transit.labels import abbreviate, font, place_together, split_name, tram_text, with_ranges
from transit.osm import bus_order, line_order, out_to, runs_inside, track_level
from transit.page import crop_page, inset_places, legend_top, roman
from transit.steps.names import segment_labels
from transit.trams import second_route


class Cities(unittest.TestCase):
    """What makes a city different (CITIES): every city sets every city setting, and no module can
    keep one from `from transit.settings import *` (2026-12-19: S_LINES and S_COLOR were left out of
    CITY_SETTINGS, so a Vienna map built after the Graz map kept Graz's S-Bahn lines)."""
    def test_every_city_sets_all(self):
        for city, values in S.CITIES.items():
            self.assertEqual(set(values), set(S.CITY_SETTINGS), city)

    def test_not_exported(self):
        self.assertEqual([k for k in S.CITY_SETTINGS if k in S.__all__], [])
        self.assertTrue(set(S.CITY_SETTINGS) <= set(S.PER_MAP))


class Outside(unittest.TestCase):
    def test_out_to(self):
        """A line cut at the city limits goes on to a station outside that's drawn (Salzburg Süd)."""
        line = LineString([(0, 0), (1000, 0)])
        self.assertEqual(out_to(line, 100, 800, []), (100, 800))
        self.assertEqual(out_to(line, 100, 800, [Point(900, 5)]), (100, 900))
        self.assertEqual(out_to(line, 100, 800, [Point(40, 5), Point(500, 0)]), (40, 800))


class RunsInside(unittest.TestCase):
    city = box(0, -100, 1000, 100)

    def test_out_and_back_on_the_same_road(self):
        """A line that turns into a side road and comes back is one run (O-Bus 5 at Birkensiedlung)."""
        line = LineString([(1500, 0), (500, 0), (500, 50), (500, 0), (0, 0)])
        self.assertEqual(runs_inside(line, self.city), [(500, 1600)])

    def test_leaves_and_comes_back(self):
        line = LineString([(200, 0), (200, 300), (600, 300), (600, 0)])
        self.assertEqual(runs_inside(line, self.city), [(0, 100), (900, 1000)])


class StopOrder(unittest.TestCase):
    """Stops from OSM's relations (extract_osm_routes.py)."""

    STOPS = [("A", (0, 0)), ("B", (100, 0)), ("D", (300, 0)), ("End", (400, 0))]

    def test_late_stop_goes_back(self):  # bus 11, Karl-Höller-Straße after Salzburgarena
        stops, late = in_order([*self.STOPS, ("C", (200, 10))], "End")
        self.assertEqual([s[0] for s in stops], ["A", "B", "C", "D", "End"])
        self.assertEqual(late, ["C"])

    def test_others_stay(self):
        for last in ("End", "Elsewhere", "A"):  # also where the terminus has another name, or it's a loop
            self.assertEqual(in_order(self.STOPS, last), (self.STOPS, []))


class StopKinds(unittest.TestCase):
    """Stop positions and platforms of a relation, merged (Innsbruck's D and M)."""

    def merged(self, *stops):
        """stops: (role, name, x) along a straight street; "way" in the role: a platform that's a way."""
        nodes, ways, members = {}, {}, []
        for i, (role, name, x) in enumerate(stops):
            lon, lat = TO_LL.transform(80000 + x, 237000)
            kind, tags = "way" if "way" in role else "node", {"name": name}
            if kind == "way":
                ways[i] = {"id": i, "tags": tags, "geometry": [{"lon": lon, "lat": lat}] * 2}
            else:
                nodes[i] = {"id": i, "tags": tags, "lon": lon, "lat": lat}
            members.append({"type": kind, "ref": i, "role": role.split()[0]})
        report = []
        return [e["tags"]["name"] for e in stop_nodes({"members": members}, nodes, ways, report)], report

    def test_platform_ways(self):  # D: two stop positions, all platforms, some of them ways
        names, _ = self.merged(("stop", "A", 0), ("platform way", "A", 5), ("platform way", "B", 400), ("platform", "C", 800))
        self.assertEqual(names, ["A", "B", "C"])

    def test_missing_on_both_sides(self):  # M: one stop only as a stop position, the next only as a platform
        names, _ = self.merged(("stop", "A", 0), ("stop", "B", 400), ("stop", "D", 1200),
                               ("platform", "A", 0), ("platform", "C", 800), ("platform", "D", 1200))
        self.assertEqual(names, ["A", "B", "C", "D"])

    def test_two_names_for_one_place(self):  # K: Botanischer Garten and Botanikerstraße
        names, report = self.merged(("stop", "A", 0), ("stop", "B", 400), ("platform", "A", 0), ("platform", "X", 410))
        self.assertEqual((names, report), (["A", "B"], [("B", "X")]))


class SecondRoute(unittest.TestCase):
    """A line whose trips take turns between two routes (Innsbruck's T and R)."""

    def pieces(self, second):
        main = LineString([(0, 0), (3000, 0)])
        return second_route({"directions": {"0": {"line": main}, "1": {"line": main.reverse()}, "2": {"line": LineString(second)},
                                            "3": {"line": LineString(second).reverse()}}}, [(main, main)])

    def test_other_end(self):  # T to Rum Bahnhof: drawn once, its far end free
        (line, free), = self.pieces([(0, 0), (1000, 0), (1000, 900)])
        self.assertEqual(free, (False, True))
        self.assertLess(Point(line.coords[0]).distance(Point(1000, 0)), 45)
        self.assertLess(Point(line.coords[-1]).distance(Point(1000, 900)), 5)

    def test_way_round(self):  # R via Lönsstraße: leaves and comes back
        (_, free), = self.pieces([(0, 0), (1000, 0), (1000, 500), (2000, 500), (2000, 0), (3000, 0)])
        self.assertEqual(free, (False, False))


class Roman(unittest.TestCase):
    def test_districts(self):
        expected = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI XXII XXIII".split()
        self.assertEqual([roman(n) for n in range(1, 24)], expected)


class Names(unittest.TestCase):
    def test_straße_always(self):
        with per_map(SHORT_GASSE=False, SHORT_PLATZ=False):
            self.assertEqual(abbreviate("Alser Straße"), "Alser Str.")
            self.assertEqual(abbreviate("Zieglergasse"), "Zieglergasse")
            self.assertEqual(abbreviate("Karlsplatz"), "Karlsplatz")

    def test_gasse_on_posters(self):
        with per_map(SHORT_GASSE=True, SHORT_PLATZ=False):
            self.assertEqual(abbreviate("Zieglergasse"), "Zieglerg.")
            self.assertEqual(abbreviate("Lange Gasse"), "Lange G.")
            self.assertEqual(abbreviate("Gassergasse"), "Gasserg.")  # only at the end of a word
            self.assertEqual(abbreviate("Karlsplatz"), "Karlsplatz")

    def test_platz_and_bahnhof_on_a3(self):
        with per_map(SHORT_GASSE=True, SHORT_PLATZ=True):
            self.assertEqual(abbreviate("Karlsplatz"), "Karlspl.")
            self.assertEqual(abbreviate("Westbahnhof"), "Westbf.")
            self.assertEqual(abbreviate("Franz-Josefs-Bahnhof"), "Franz-Josefs-Bf.")
            self.assertEqual(abbreviate("Schwedenplatz"), "Schwedenpl.")

    def test_split_name(self):
        with per_map(SHORT_GASSE=False, SHORT_PLATZ=False):
            self.assertEqual(split_name("Stephansplatz"), ["Stephansplatz"])  # 13 letters: one line
            self.assertEqual(split_name("Burggasse-Stadthalle"), ["Burggasse-", "Stadthalle"])
            self.assertEqual(split_name("Museumsquartier"), ["Museumsquartier"])  # nowhere to split
            self.assertEqual(split_name("Johnstraße Nord"), ["Johnstr. Nord"])  # short once abbreviated
            self.assertEqual(split_name("Smart City/Peter-Tunner-Gasse"),  # "/" before "-" and " "
                             ["Smart City/", "Peter-Tunner-Gasse"])

    def test_tram_text(self):
        with per_map(SHORT_GASSE=True, SHORT_PLATZ=False):
            self.assertEqual(tram_text("Rankgasse")[0], ["Rankg."])
            options = tram_text("Mariahilfer Straße/Kaiserstraße")
            self.assertIn(["Mariahilfer Str./", "Kaiserstr."], options)  # split after the "/"
            for lines in options:  # nothing lost or added
                self.assertEqual("".join(lines).replace(" ", ""), "Mariahilfer Str./Kaiserstr.".replace(" ", ""))
            self.assertTrue(any(len(o) == 3 for o in tram_text("Dr.-Karl-Renner-Ring/Parlament Süd")))

    def test_bold_is_wider(self):
        self.assertGreater(font(17, True).getlength("Karlsplatz"), font(17, False).getlength("Karlsplatz"))


class Order(unittest.TestCase):
    def test_tram_lines(self):
        self.assertEqual(sorted(["D", "10", "2", "O", "1", "BB", "71"], key=line_order),
                         ["1", "2", "10", "71", "BB", "D", "O"])

    def test_bus_lines(self):
        self.assertEqual(sorted(["13B", "2A", "13A", "100A", "14A"], key=bus_order),
                         ["2A", "13A", "13B", "14A", "100A"])
        self.assertEqual(sorted(["31E", "4", "31", "30", "48S"], key=bus_order),  # Graz: plain numbers too
                         ["4", "30", "31", "31E", "48S"])


class TrackLevel(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(track_level({}), 0)
        self.assertEqual(track_level({"layer": "2"}), 2)
        self.assertEqual(track_level({"layer": "-1", "bridge": "yes"}), -1)  # layer wins
        self.assertEqual(track_level({"bridge": "yes"}), 1)
        self.assertEqual(track_level({"bridge": "viaduct"}), 1)
        self.assertEqual(track_level({"bridge": "no"}), 0)
        self.assertEqual(track_level({"tunnel": "yes"}), -1)
        self.assertEqual(track_level({"tunnel": "building_passage"}), -1)
        self.assertEqual(track_level({"layer": "1;2", "tunnel": "yes"}), -1)  # an unreadable layer is ignored


class Geometry(unittest.TestCase):
    def test_turn(self):
        self.assertAlmostEqual(turn(0, 0), 0)
        self.assertAlmostEqual(turn(0, math.pi), math.pi)
        self.assertAlmostEqual(turn(math.radians(350), math.radians(10)), math.radians(20))
        self.assertAlmostEqual(turn(math.radians(10), math.radians(350)), math.radians(20))

    def test_cumulative(self):
        self.assertEqual(list(cumulative(LineString([(0, 0), (3, 4), (3, 10)]))), [0, 5, 11])

    def test_left_normal(self):
        np.testing.assert_allclose(left_normal(LineString([(0, 0), (100, 0)]), 50), [0, 1], atol=1e-12)
        np.testing.assert_allclose(left_normal(LineString([(0, 0), (0, 100)]), 50), [-1, 0], atol=1e-12)

    def test_smooth_keeps_ends_and_straight_lines(self):
        straight = [(10.0 * i, 0.0) for i in range(30)]
        out = list(smooth(straight, sigma=30).coords)
        np.testing.assert_allclose(out, straight, atol=1e-9)
        zigzag = [(10.0 * i, 5.0 * (-1) ** i) for i in range(30)]
        out = np.array(smooth(zigzag, sigma=30).coords)
        np.testing.assert_allclose(out[[0, -1]], np.array(zigzag)[[0, -1]])  # ends don't move
        self.assertLess(np.abs(out[5:-5, 1]).max(), 1)  # the zigzag is smoothed out in the middle

    def test_smooth_uses_the_maps_setting(self):
        zigzag = [(10.0 * i, 5.0 * (-1) ** i) for i in range(30)]
        with per_map(SMOOTH=30):
            wide = np.abs(np.array(smooth(zigzag).coords)[10:-10, 1]).max()
        with per_map(SMOOTH=7.5):  # posters zoom in and smooth less
            narrow = np.abs(np.array(smooth(zigzag).coords)[10:-10, 1]).max()
        self.assertLess(wide, narrow)

    def test_displace(self):
        line = LineString([(float(x), 0.0) for x in range(0, 1001, 10)])
        moved = displace(line, 400, 600, lambda i, p: (p[0], 40.0), fade=100)
        xy = np.array(moved.coords)
        self.assertTrue(np.all(xy[40:61, 1] == 40))  # moved where asked
        self.assertTrue(np.all(xy[:30, 1] == 0) and np.all(xy[71:, 1] == 0))  # unchanged beyond the fade
        self.assertTrue(np.all(np.diff(xy[30:41, 1]) >= 0))  # and rising smoothly in between
        self.assertTrue(0 < xy[35, 1] < 40)
        self.assertIs(displace(line, 2000, 3000, lambda i, p: p), line)  # nothing to move

    def test_flag_runs(self):
        cum = [0, 10, 20, 30, 40, 50]
        self.assertEqual(flag_runs(cum, [True, True, False, False, True]), [(0, 20), (40, 50)])
        self.assertEqual(flag_runs(cum, [False] * 5), [])
        # a 10 m gap between two runs is closed when runs must be 15 m long
        self.assertEqual(flag_runs(cum, [True, True, False, True, True], shortest=15), [(0, 50)])

    def test_smooth_along(self):
        cum = np.arange(0, 200, 5.0)
        np.testing.assert_allclose(smooth_along(np.full((40, 2), 3.0), cum, 20), 3.0)  # constant stays
        step = np.where(cum < 100, 0.0, 1.0)[:, None]
        out = smooth_along(step, cum, 20)[:, 0]
        self.assertTrue(np.all(np.diff(out) >= -1e-12) and 0 < out[20] < 1)  # a step becomes a ramp

    def test_short_pieces(self):
        line = LineString([(float(x), 0.0) for x in range(100)])
        pieces = short_pieces([line], n=16)
        self.assertTrue(all(len(p.coords) <= 17 for p in pieces))
        self.assertAlmostEqual(sum(p.length for p in pieces), line.length)
        name = box(0, 0, 120, 20)  # a name's box stays whole: a number may lie inside it
        self.assertEqual(short_pieces([name]), [name])
        band = LineString([(0, 0), (1000, 0)]).buffer(5)  # a buffered line: its outline in pieces
        self.assertTrue(all(p.geom_type == "LineString" for p in short_pieces([band])))


class Distances(unittest.TestCase):
    """distances() and points_along() replace many single shapely calls: same results."""
    WIGGLE = LineString([(x, 30 * math.sin(x / 70)) for x in range(0, 2001, 7)])

    def test_same_as_shapely(self):
        rng = np.random.default_rng(1)
        xy = rng.uniform([-100, -100], [2100, 100], (500, 2))
        for geom in (self.WIGGLE, self.WIGGLE.union(LineString([(0, 50), (2000, 50)])),
                     box(500, -20, 700, 20), Point(1000, 0)):
            self.assertTrue(np.array_equal(distances(xy, geom), [Point(p).distance(geom) for p in xy]), geom.geom_type)

    def test_empty(self):
        d = distances([(0, 0)], LineString())
        self.assertTrue(np.isnan(d[0]))  # as Point(0, 0).distance(LineString())

    def test_overlap_sum(self):
        rng = np.random.default_rng(2)
        shapes = np.array([box(x, y, x + w, y + 8) for x, y, w in rng.uniform([0, 0, 5], [500, 500, 60], (300, 3))]
                          + [Point(250, 250).buffer(30), LineString([(0, 0), (500, 500)]), Point()])
        bounds = shapely.bounds(shapes)
        for b in (box(240, 240, 300, 260), box(-100, -100, -50, -50), box(0, 0, 500, 500)):
            self.assertEqual(overlap_sum(b, shapes, bounds), sum(b.intersection(o).area for o in shapes))

    def test_points_along(self):
        at = np.arange(0, self.WIGGLE.length, 10.0)
        exact = np.array([self.WIGGLE.interpolate(x).coords[0] for x in at])
        self.assertLess(np.abs(points_along(self.WIGGLE, at) - exact).max(), 1e-8)


class Colours(unittest.TestCase):
    def test_oklab_white_and_black(self):
        np.testing.assert_allclose(oklab("#ffffff"), [1, 0, 0], atol=1e-4)
        np.testing.assert_allclose(oklab("#000000"), [0, 0, 0], atol=1e-6)

    def test_round_trip(self):
        for c in ("#e3000f", "#a862a4", "#ef7c00", "#319f49", "#9d6830", "#159dd9", "#2a52be", "#c00808"):
            self.assertEqual(from_oklab(oklab(c)), c)

    def test_lighter_is_halfway_to_white(self):
        self.assertEqual(lighter("#000000"), "#808080")
        self.assertEqual(lighter("#ffffff"), "#ffffff")
        self.assertEqual(lighter("#c00808"), "#e08484")

    def test_darker_keeps_the_hue(self):
        for c in ("#e3000f", "#319f49", "#159dd9"):
            dark = darker(c)
            self.assertLess(oklab(dark)[0], oklab(c)[0])
            hue = lambda lab: math.atan2(lab[2], lab[1])  # noqa: E731
            self.assertAlmostEqual(hue(oklab(dark)), hue(oklab(c)), delta=0.05)


class CropPage(unittest.TestCase):
    """crop_page() on a made-up map: a square of lines, 1000 x 800 px."""

    def setUp(self):
        self.reach = [LineString([(0, 0), (1000, 0), (1000, 800), (0, 800), (0, 0)]),
                      LineString([(0, 0), (1000, 800)])]
        self.km = 130

    def crop(self, page_mm=None):
        report = []
        x, y, w, h = crop_page(self.reach, 1, page_mm, 300, 200, self.km, report, 2000, 1600)
        return x, y, w, h, report

    def test_contains_everything_with_margins(self):
        x, y, w, h, report = self.crop()
        self.assertLessEqual(x, -S.MARGIN)
        self.assertLessEqual(y, -S.MARGIN)
        self.assertGreaterEqual(x + w, 1000 + S.MARGIN)
        self.assertGreaterEqual(y + h, 800 + S.MARGIN + 50)  # and the credits below
        self.assertIn("larger on paper", report[0])

    def test_legend_at_the_bottom_left(self):
        """Salzburg's S-Bahn on A4 portrait: the panel clear of the lines, above the scale bar and credits."""
        x, y, w, h = crop_page(self.reach, 1, (210, 297), 300, 200, self.km, [], 2000, 1600, low=True)
        self.assertAlmostEqual(w / h, 210 / 297, places=3)
        top = legend_top(y + h, 1, 1, 200)
        panel = box(x + 50, top + 50, x + 350, top + 250)
        self.assertGreaterEqual(min(panel.distance(g) for g in self.reach), 12)
        self.assertLessEqual(top + 250, y + h - 110)

    def test_legend_and_scale_bar_are_clear(self):
        x, y, w, h, _ = self.crop()
        legend = box(x + 50, y + 50, x + 350, y + 250)
        scale = box(x + w - 75 - 5 * self.km, y + h - 110, x + w - 45, y + h - 55)
        for corner in (legend, scale):
            self.assertGreaterEqual(min(corner.distance(r) for r in self.reach), 12)

    def test_poster_has_the_papers_shape(self):
        x, y, w, h, _ = self.crop(page_mm=(841, 594))
        self.assertAlmostEqual(w / h, 841 / 594, places=6)


class NumbersBesideTheLine(unittest.TestCase):
    """Line numbers with no room on their stretch become a label beside it (user, 2026-12-21)."""

    def test_intervals(self):
        self.assertEqual(with_ranges("1 2 3 4 6".split()), ["1–4", "6"])
        self.assertEqual(with_ranges("3 5 6 7 8 9 10 12 14".split()), ["3", "5–10", "12", "14"])  # 12–14 would mean 13 too
        self.assertEqual(with_ranges("1 2 9".split()), ["1", "2", "9"])  # two aren't an interval
        self.assertEqual(with_ranges("13A 14A 15A".split()), ["13A", "14A", "15A"])

    def labels(self, forward=None, blocked=(), shown=()):
        edge, report = LineString([(100, 100), (130, 100)]), []
        out = segment_labels([(tuple("1236"), edge, forward or {}, "#c00", 5.5)], [], list(blocked),
                             edge.buffer(3), box(0, 0, 300, 200), shown, report)
        return "".join(out), report

    def test_label_beside_a_short_stretch(self):
        svg, _ = self.labels()
        self.assertIn(">1–3<", svg)
        self.assertNotIn("rotate", svg)  # both ways: no arrow

    def test_one_arrow_if_all_go_one_way(self):
        svg, _ = self.labels({n: False for n in "1236"})
        self.assertEqual(svg.count("rotate(180.0)"), 1)

    def test_an_arrow_for_one_line_has_no_space(self):
        """User, 2026-12-21: "1 3 ↙" reads as both, so an arrow for 3 only stands right behind it."""
        def gap(forward):  # from the end of the 6 to the start of its arrow
            svg, _ = self.labels(forward)
            six = float(svg.split('">6<')[0].rsplit('x="', 1)[1].split('"')[0])
            arrow = float(svg.rsplit("translate(", 1)[1].split(",")[0]) - 7
            return arrow - six - font(S.TRAM_NUMBER_SIZE, True).getlength("6") / 10
        self.assertLess(gap({"6": True}), 3)
        self.assertGreater(gap({n: True for n in "1236"}), 8)

    def test_rather_none_than_on_something_else(self):
        svg, report = self.labels(blocked=[box(0, 0, 300, 200)])
        self.assertEqual(svg, "")
        self.assertIn("1 2 3 6", report[-1])

    def test_only_on_the_cut_out(self):
        self.assertEqual(self.labels(shown=[box(50, 50, 200, 150)])[0], "")

    def test_name_only_south_of_its_stop(self):
        stop, wall = Point(100, 100), box(60, 103, 200, 200)  # south is taken, and yet
        for below, south in ((("Rathaus",), True), ((), False)):
            *_, top, _, _, _ = place_together([("Rathaus", [stop])], 17, box(0, 99, 300, 101), [wall],
                                              [("Rathaus", stop)], box(0, 0, 300, 300), below)[0]
            self.assertEqual(top >= 100, south)

    def test_cut_outs_are_as_wide_as_the_legend(self):
        a, b = inset_places([(0, 0, 715, 715, 3), (0, 0, 715, 715, 4.8)], box(50, 1000, 1590, 2000))
        self.assertEqual((a.bounds[0], b.bounds[2]), (50, 1590))
        self.assertLess(a.bounds[3], 1000)


class SharedStreets(unittest.TestCase):
    """Stripes where bus lines share a street (St. Pölten, 2026-12-25)."""

    def test_shared_stretch_once_and_crossing_ignored(self):
        from transit.steps.buses import same_street
        lines = {"1": [LineString([(0, 0), (1000, 0)])],
                 "2": [LineString([(400, 0), (1000, 0)])],
                 "3": [LineString([(200, -300), (200, 300)])]}  # only crosses line 1
        out = same_street(lines, ["1", "2", "3"])
        self.assertEqual([on for _, on in out], [("1", "2")])
        self.assertAlmostEqual(out[0][0].length, 600, delta=10)


if __name__ == "__main__":
    unittest.main()
