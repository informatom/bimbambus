"""The larger helpers (lines that run together, trams beside the U-Bahn, turning loops,
own tracks, placing names) on small made-up networks, in metres or px."""
import math
import unittest
from unittest import mock

import numpy as np
from shapely.geometry import LineString, Point, box

from tests import per_map
from transit import settings as S
from transit.labels import place_label, place_together
from transit.metro import join_shared, shared_runs
from transit.own import own_tracks
from transit.trams import Tracks, attach, follow, move_beside, real_crossing, split_point, turning_loop


def dense(*points, step=10):
    """A line through the points with a vertex every step m, as the scripts make them."""
    raw = LineString(points)
    n = max(round(raw.length / step), 1)
    return LineString([raw.interpolate(raw.length * i / n).coords[0] for i in range(n + 1)])


def y_at(line, x):
    """Where a line that runs from left to right is at x."""
    hit = line.intersection(LineString([(x, -1e4), (x, 1e4)]))
    return hit.y if hit.geom_type == "Point" else min(g.y for g in hit.geoms)


# A line along the x axis, and one that comes from above, runs 5 m from it from
# x = 600 to 1400 and goes back up.
STRAIGHT = dense((0, 0), (2000, 0))
JOINS = dense((0, 300), (600, 5), (1400, 5), (2000, 300))


class SharedRuns(unittest.TestCase):
    def test_one_run_where_close(self):
        runs = shared_runs(STRAIGHT, JOINS)
        self.assertEqual(len(runs), 1)
        s, e = runs[0]
        self.assertTrue(500 < s < 600 and 1400 < e < 1500, runs)

    def test_too_short(self):
        touch = dense((0, 300), (900, 5), (1050, 5), (2000, 300))
        self.assertEqual(shared_runs(STRAIGHT, touch, min_length=300), [])
        self.assertEqual(len(shared_runs(STRAIGHT, touch, min_length=100)), 1)

    def test_far_apart(self):
        self.assertEqual(shared_runs(STRAIGHT, dense((0, 100), (2000, 100))), [])


class JoinShared(unittest.TestCase):
    def test_parallel(self):
        with per_map(PX_PER_M=0.13, SMOOTH=30):
            new, convert, sections = join_shared({"a": STRAIGHT, "b": JOINS}, "parallel")
        apart = S.PARALLEL_GAP / 0.13
        # Side by side in the middle, b above a as it comes from above, around their middle.
        ya, yb = y_at(new["a"], 1000), y_at(new["b"], 1000)
        self.assertAlmostEqual(yb - ya, apart, delta=1)
        self.assertAlmostEqual((ya + yb) / 2, 2.5, delta=1)
        # Unchanged far from the shared section.
        self.assertEqual(new["a"].coords[0], STRAIGHT.coords[0])
        self.assertAlmostEqual(y_at(new["a"], 100), 0, delta=0.01)
        # It moves over SHARED_FADE (250 m), not with a step (about 0.5 with only the smoothing).
        xy = np.array(new["a"].coords)
        self.assertLess(np.abs(np.diff(xy[:, 1]) / np.diff(xy[:, 0])).max(), 0.3)
        self.assertEqual(len(sections), 1)
        self.assertEqual(set(sections[0]), {"a", "b"})
        positions = [convert("a", x) for x in range(0, 2001, 50)]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(convert("a", 0), 0)

    def test_stripes(self):
        new, _, _ = join_shared({"a": STRAIGHT, "b": JOINS}, "stripes")
        self.assertLess(abs(y_at(new["a"], 1000) - y_at(new["b"], 1000)), 0.5)

    def test_beside_only_at_its_place(self):
        """Lines 60 m apart are only moved where BESIDE says so."""
        near = dense((0, 300), (800, 60), (1200, 60), (2000, 300))
        lines = {"a": STRAIGHT, "b": near}
        with per_map(PX_PER_M=0.13, BESIDE_DIST=90):
            new, _, _ = join_shared(lines, "parallel")
            self.assertIs(new["a"], STRAIGHT)
            new, _, _ = join_shared(lines, "parallel", [({"a", "b"}, Point(3000, 0))])
            self.assertIs(new["a"], STRAIGHT)
            new, _, _ = join_shared(lines, "parallel", [({"a", "b"}, Point(1000, 0))])
            self.assertAlmostEqual(y_at(new["b"], 1000) - y_at(new["a"], 1000), S.PARALLEL_GAP / 0.13, delta=1)


class MoveBeside(unittest.TestCase):
    METRO = dense((-1000, 0), (3000, 0))

    def clear(self):
        return ((S.CASING_W + S.TRAM_CASING_W) / 2 + 0.5) / S.PX_PER_M

    def test_moved_to_its_side(self):
        with per_map(PX_PER_M=0.13, TRAM_CASING_W=5.5):
            for side in (1, -1):
                tram = dense((0, 300 * side), (500, 5 * side), (1500, 5 * side), (2000, 300 * side))
                moved_line, moved = move_beside(tram, {"U1": self.METRO})
                self.assertEqual(len(moved), 1)
                self.assertIn("beside U1", moved[0])
                self.assertAlmostEqual(y_at(moved_line, 1000), side * self.clear(), delta=0.5)
                self.assertEqual(moved_line.coords[0], tram.coords[0])

    def test_short_or_far_stays(self):
        with per_map(PX_PER_M=0.13, TRAM_CASING_W=5.5):
            short = dense((0, 1000), (945, 1000), (950, 5), (1050, 5), (1055, 1000), (2000, 1000))  # about 230 m close
            far = dense((0, 300), (2000, 300))
            for tram in (short, far):
                line, moved = move_beside(tram, {"U1": self.METRO})
                self.assertIs(line, tram)
                self.assertEqual(moved, [])


class Follow(unittest.TestCase):
    def test_onto_the_earlier_drawn_line(self):
        # The earlier line was moved 50 m up (beside something); a line on its track follows it.
        earlier = (STRAIGHT, dense((0, 50), (2000, 50)))
        real, drawn = follow((JOINS, JOINS), [(earlier, 25)])
        self.assertIs(real, JOINS)
        self.assertAlmostEqual(y_at(drawn, 1000), 50, delta=0.01)
        self.assertEqual(drawn.coords[0], JOINS.coords[0])
        self.assertEqual(drawn.coords[-1], JOINS.coords[-1])

    def test_within(self):
        earlier = (STRAIGHT, dense((0, 50), (2000, 50)))
        start = JOINS.project(Point(1300, 5))
        _, drawn = follow((JOINS, JOINS), [(earlier, 25)], within=(start, JOINS.length))
        self.assertAlmostEqual(y_at(drawn, 800), 5, delta=0.01)  # before the part that may follow
        self.assertAlmostEqual(y_at(drawn, 1350), 50, delta=0.01)

    def test_too_far(self):
        far = (dense((0, -100), (2000, -100)),) * 2
        _, drawn = follow((JOINS, JOINS), [(far, 25)])
        self.assertIs(drawn, JOINS)


class Attach(unittest.TestCase):
    def test_both_ends_meet_the_line(self):
        branch = dense((0, 20), (0, 300), (500, 300), (500, 20))
        new = attach(branch, STRAIGHT)
        self.assertAlmostEqual(Point(new.coords[0]).distance(Point(0, 0)), 0, delta=1e-6)
        self.assertAlmostEqual(Point(new.coords[-1]).distance(Point(500, 0)), 0, delta=1e-6)
        self.assertAlmostEqual(y_at(new, 250), 300, delta=1e-6)  # far from the ends, unchanged

    def test_loop_meets_the_nearer_end(self):
        line = dense((0, 0), (1000, 0))
        loop = dense((1010, 5), (1060, 5), (1060, -5), (1010, -5))
        new = attach(loop, line, ends_only=True)
        self.assertEqual(new.coords[0], (1000, 0))
        self.assertEqual(new.coords[-1], (1000, 0))


class LongWayRound(unittest.TestCase):
    def test_detour_is_not_the_loop(self):
        """A way round of over LOOP_DETOUR isn't where the bus turns (O-Bus 14 at Polizeidirektion)."""
        for side, follows in ((100, True), (600, False)):
            ring = [(0, 0), (1000, 0), (1000 + side, 0), (1000 + side, 40), (1000, 40), (0, 40)]
            elements = [{"tags": {"highway": "primary", "oneway": "yes"}, "nodes": list(range(6)),
                         "geometry": [{"lon": x, "lat": y} for x, y in ring]}]
            with mock.patch("transit.trams.load", lambda osm, name: elements), \
                    mock.patch("transit.trams.metres", lambda points: [tuple(p) for p in points]), per_map(LOOP_TURN=120):
                arrive, depart = LineString([(0, 0), (1000, 0)]), LineString([(1000, 40), (0, 40)])
                loop = turning_loop(Tracks(None), arrive, depart, 1000, 0)
            self.assertEqual(loop[2], follows, side)


class RealCrossing(unittest.TestCase):
    def test_closest_real_crossing(self):
        """The levels count where the real routes cross, not where the moved lines do."""
        rail = {"S3": {"real": LineString([(0, 0), (1000, 0)])}}
        bus = LineString([(100, 50), (100, -50), (900, -50), (900, 50)])
        at, v = real_crossing(Point(150, 5), bus, rail)
        self.assertEqual((at.x, at.y), (100, 0))
        self.assertIs(v, rail["S3"])
        self.assertEqual(real_crossing(Point(500, 0), bus, rail), (None, None))


def track_elements(loop_tags=None, levels=False):
    """OSM ways (with metres as lon and lat): one-way tracks east along y = 0 and
    west along y = 40, joined at x = 1000 by a loop round to the left. With levels,
    also a tunnel at almost the same place, with a larger loop (as at Schottentor)."""
    ways, node = [], [0]

    def way(points, **tags):
        ids = list(range(node[0], node[0] + len(points)))
        node[0] += len(points) - 1  # the next way starts at this one's last node
        ways.append({"tags": {"railway": "tram", "oneway": "yes", **tags}, "nodes": ids,
                     "geometry": [{"lon": x, "lat": y} for x, y in points]})

    def network(y0, y1, reach, **tags):
        r = (y1 - y0) / 2
        way([(x, y0) for x in range(0, 1001, 50)] + [(1000 + reach, y0)] * (reach > 0), **tags)
        way([(1000 + reach + r * math.sin(a), y0 + r - r * math.cos(a)) for a in np.linspace(0, math.pi, 13)],
            **{**tags, **(loop_tags or {})})
        way([(1000 + reach, y1)] * (reach > 0) + [(x, y1) for x in range(1000, -1, -50)], **tags)
        node[0] += 1  # not joined to the next network

    network(0, 40, 0)
    if levels:
        network(1, 39, 50, tunnel="yes")
    return ways


def tracks(loop_tags=None, levels=False):
    with mock.patch("transit.trams.load", lambda osm, name: track_elements(loop_tags, levels)), \
            mock.patch("transit.trams.metres", lambda pts: list(pts)):
        return Tracks(None)


class TurningLoop(unittest.TestCase):
    ARRIVE = dense((0, 0), (980, 0))     # GTFS: the last stop at x = 980 ...
    DEPART = dense((980, 40), (0, 40))   # ... the first one back on the other track

    def test_follows_the_tracks_round(self):
        line, flags, follows = turning_loop(tracks(), self.ARRIVE, self.DEPART, 700, 280)
        self.assertTrue(follows)
        self.assertFalse(any(flags))
        self.assertLess(Point(line.coords[0]).distance(Point(700, 0)), 1)
        self.assertLess(Point(line.coords[-1]).distance(Point(700, 40)), 1)
        self.assertGreater(line.bounds[2], 1015)  # round the loop, not straight across
        self.assertLess(line.bounds[2], 1021)

    def test_tunnel(self):
        net = tracks({"tunnel": "yes"})
        _, flags, follows = turning_loop(net, self.ARRIVE, self.DEPART, 700, 280)
        self.assertTrue(follows and any(flags) and not all(flags))
        # Without tunnels there is no way round: the directions are just joined.
        line, flags, follows = turning_loop(net, self.ARRIVE, self.DEPART, 700, 280, tunnel=False)
        self.assertFalse(follows)
        self.assertLess(line.bounds[2], 1000)

    def test_levels(self):
        """Distance can't tell the levels apart: tunnel says which loop."""
        net = tracks(levels=True)
        for tunnel, reach in ((True, 1069), (False, 1019)):
            line, flags, follows = turning_loop(net, self.ARRIVE, self.DEPART, 700, 280, tunnel)
            self.assertTrue(follows)
            self.assertAlmostEqual(line.bounds[2], reach, delta=2)
            self.assertEqual(flags[len(flags) // 2], tunnel)

    def test_split_point(self):
        """Directions side by side (6 m) until 200 m before the end."""
        arrive = dense((0, 0), (800, 0), (1000, -100))
        depart = dense((1000, 106), (800, 6), (0, 6))
        s, t = split_point(arrive, depart)
        self.assertLess(abs(arrive.interpolate(s).x - 800), 15)
        self.assertLess(abs(depart.interpolate(t).x - 800), 15)
        self.assertIsNone(split_point(arrive, dense((1000, 300), (0, 300))))


class OwnTracks(unittest.TestCase):
    METRO = {"U1": dense((0, 5000), (2000, 5000))}

    def run_two(self, a_side, b_side_out):
        """Two lines on one path from x = 300 to 1300: a comes from below (a_side -1) and
        b from above, a leaves on the side a_side, b on b_side_out."""
        a = dense((0, -300), (300, 0), (1300, 0), (1600, 300 * a_side))
        b = dense((0, 300), (300, 0), (1300, 0), (1600, 300 * b_side_out))
        lines = {"a": [(a, a)], "b": [(b, b)]}
        with per_map(PX_PER_M=0.26):
            return own_tracks(lines, {"a": [None], "b": [None]}, ["a", "b"], self.METRO)

    def test_side_by_side_without_crossing(self):
        moved, _, beside, together, _, twice = self.run_two(-1, 1)
        gap = S.OWN_CASING_W / 0.26
        ya, yb = y_at(moved["a"][0][1], 800), y_at(moved["b"][0][1], 800)
        self.assertAlmostEqual(ya, -gap / 2, delta=0.5)
        self.assertAlmostEqual(yb, gap / 2, delta=0.5)
        self.assertTrue(moved["a"][0][1].intersection(moved["b"][0][1]).is_empty)
        self.assertGreater(together[frozenset("ab")], 1000)
        self.assertGreater(beside[frozenset("ab")], 1000)
        self.assertEqual(twice, [])

    def test_swap_once_in_the_middle(self):
        moved, *_ = self.run_two(1, -1)
        cross = moved["a"][0][1].intersection(moved["b"][0][1])
        self.assertEqual(cross.geom_type, "Point")
        self.assertLess(abs(cross.x - 800), 100)


FAR = LineString([(-1e4, -1e4), (-1e4 + 1, -1e4)])  # a route nowhere near
FRAME = box(0, 0, 1000, 1000)


class PlaceLabel(unittest.TestCase):
    MARKER = Point(500, 500).buffer(4)

    def place(self, **kw):
        args = dict(marker=self.MARKER, lines=["Station"], size=17, bold=False, route=FAR, taken=[],
                    frame=FRAME, others=[])
        return place_label(**{**args, **kw})

    def test_free(self):
        cost, overlap, anchor, *_, b = self.place()
        self.assertEqual((cost, overlap, anchor), (0, 0, "start"))  # right of the marker
        self.assertFalse(b.intersects(self.MARKER))

    def test_avoids_taken_line_and_frame(self):
        right = box(505, 400, 700, 600)
        for kw in (dict(taken=[right]), dict(route=right.boundary.union(right.centroid.buffer(80))),
                   dict(frame=box(0, 0, 520, 1000))):
            _, overlap, *_, b = self.place(**kw)
            self.assertEqual(overlap, 0, kw)
            self.assertLess(b.bounds[2], 505, kw)

    def test_other_station_close(self):
        cost, *_, b = self.place(others=[Point(560, 500).buffer(4)])
        self.assertEqual(cost, 0)
        self.assertGreaterEqual(b.distance(Point(560, 500).buffer(4)), S.OTHER_CLEAR)

    def test_left(self):
        self.assertEqual(self.place(left_side=True)[2], "end")
        self.assertEqual(self.place(left_only=True)[2], "end")


class PlaceTogether(unittest.TestCase):
    def test_names_along_a_line(self):
        """Seven stops 30 px apart on a line: the names keep clear of the line,
        of each other and of the other stops."""
        dots = [(f"Stop {i}", Point(200 + 30 * i, 500)) for i in range(7)]
        route = LineString([(100, 500), (500, 500)]).buffer(2)
        items = [(n, [q]) for n, q in dots]
        result = place_together(items, 11, route, [box(-50, -50, -40, -40)], dots, FRAME)
        self.assertEqual(result, place_together(items, 11, route, [box(-50, -50, -40, -40)], dots, FRAME))
        boxes = [r[5] for r in result]
        for (name, q), r, b in zip(dots, result, boxes):
            self.assertEqual(r[0], name)
            self.assertEqual(r[6], 0, name)  # no overlap with other names
            self.assertLess(b.intersection(route).area, 1, name)
            self.assertLessEqual(b.distance(q), min(b.distance(p) for m, p in dots if m != name), name)
        self.assertTrue(all(not a.intersects(b) for i, a in enumerate(boxes) for b in boxes[i + 1:]))


if __name__ == "__main__":
    unittest.main()
