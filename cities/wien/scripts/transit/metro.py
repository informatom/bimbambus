"""The U-Bahn: one line from both directions, lines that run together, stations and tunnels."""
import math
from itertools import combinations

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.ops import substring

from transit.osm import metres, load, way
from transit.geometry import smooth, cumulative, left_normal, distances, points_along
from transit.settings import *  # noqa: F403
from transit import settings as S


def shared_runs(a, b, max_dist=SHARED_DIST, min_length=SHARED_MIN):
    """Stretches (start, end) along a that run close to b."""
    runs, start = [], None
    n = int(a.length // STEP)
    at = np.arange(n + 1) * STEP
    d = distances(points_along(a, at), b)
    for i in np.flatnonzero(np.abs(d - max_dist) < 1e-6):  # too close to the limit to be sure: exactly
        d[i] = a.interpolate(at[i]).distance(b)
    for i in range(n + 2):
        near = i <= n and d[i] <= max_dist
        if near and start is None:
            start = i * STEP
        elif not near and start is not None:
            if (i - 1) * STEP - start >= min_length:
                runs.append((start, (i - 1) * STEP))
            start = None
    return runs


def join_shared(lines, mode, beside=()):
    """Move lines that run together onto one path (stripes) or side by side (parallel).

    beside lists extra places as ({line, line}, point), see BESIDE.
    Returns the new lines, a function that converts positions from the old to
    the new lines, and the shared sections as {line: (start, end)} (new positions).
    """
    half = PARALLEL_GAP / 2 / S.PX_PER_M if mode == "parallel" else 0
    cum = {k: cumulative(g) for k, g in lines.items()}
    move = {k: np.zeros((len(g.coords), 2)) for k, g in lines.items()}
    found = []
    for na, nb in combinations(lines, 2):
        a, b = lines[na], lines[nb]
        runs = shared_runs(a, b)
        for pair, point in beside:
            if pair == {na, nb}:
                runs += [r for r in shared_runs(a, b, S.BESIDE_DIST, BESIDE_MIN)
                         if substring(a, *r).distance(point) < 100]
        for sa, ea in runs:
            ta, tb = b.project(a.interpolate(sa)), b.project(a.interpolate(ea))
            # Which side of a is b on, just before the shared section? Keep it
            # there; if b leaves on the other side, they cross after the section.
            before = min(max(ta + (150 if ta > tb else -150), 0), b.length)
            s0 = max(sa - 150, 0)
            pa, pb = a.interpolate(s0), b.interpolate(before)
            side = 1 if np.dot([pb.x - pa.x, pb.y - pa.y], left_normal(a, s0)) >= 0 else -1

            def target(point, other, sign):
                q = other.interpolate(other.project(point))
                mid = np.array([(point.x + q.x) / 2, (point.y + q.y) / 2])
                return mid + sign * half * left_normal(a, a.project(point)) - [point.x, point.y]

            ranges = {na: (sa, ea), nb: (min(ta, tb), max(ta, tb))}
            for name, other, sign in ((na, b, -side), (nb, a, side)):
                g, (s, e) = lines[name], ranges[name]
                first, last = (target(g.interpolate(x), other, sign) for x in (s, e))
                for i, pos in enumerate(cum[name]):
                    if s <= pos <= e:
                        move[name][i] += target(Point(g.coords[i]), other, sign)
                    else:
                        gap, edge = (s - pos, first) if pos < s else (pos - e, last)
                        if gap < SHARED_FADE:
                            move[name][i] += edge * (1 + math.cos(math.pi * gap / SHARED_FADE)) / 2
            found.append(ranges)
    new = {k: smooth([tuple(q) for q in np.array(g.coords) + move[k]]) if move[k].any() else g
           for k, g in lines.items()}
    new_cum = {k: cumulative(g) for k, g in new.items()}

    def convert(name, pos):
        return float(np.interp(pos, cum[name], new_cum[name]))

    return new, convert, [{k: (convert(k, s), convert(k, e)) for k, (s, e) in r.items()} for r in found]


def centreline(data):
    """Average both directions, then smooth. Both ends stay where they are."""
    d0, d1 = (LineString(metres(data["directions"][d]["shape"])) for d in ("0", "1"))
    n = round(d0.length / STEP)
    pts = []
    for i in range(n + 1):
        p = d0.interpolate(i / n, normalized=True)
        q = d1.interpolate(d1.project(p))
        pts.append(((p.x + q.x) / 2, (p.y + q.y) / 2))
    line = smooth(pts)
    return line, max(Point(p).distance(line) for p in pts)


def stations(data, line):
    by_name = {}
    for d in data["directions"].values():
        for s in d["stops"]:
            by_name.setdefault(s["name"], []).append(metres([(s["lon"], s["lat"])])[0])
    result = []
    for name, pts in by_name.items():
        p = Point(sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))
        result.append((line.project(p), name, p.distance(line)))
    return sorted(result)


def tunnel_runs(osm, name, line):
    """(start, end, in_tunnel) along the line, from the nearest OSM track of this line."""
    tracks = [(LineString(way(e)), e["tags"].get("tunnel") == "yes")
              for e in load(osm, "subway")
              if name in (e["tags"].get("ref"), e["tags"].get("name")) and len(way(e)) >= 2]
    n, flags, unmatched = round(line.length / STEP), [], 0
    points = shapely.line_interpolate_point(line, (np.arange(n) + 0.5) / n, normalized=True)
    d = np.array([shapely.distance(points, g) for g, _ in tracks])
    nearest = d.min(axis=0)
    # The nearest track's tag; if several are as near, not in a tunnel if one of them isn't.
    in_tunnel = np.array([t for _, t in tracks])
    tunnels = ~((d == nearest) & ~in_tunnel[:, None]).any(axis=0)
    for dist, tunnel in zip(nearest, tunnels):
        tunnel = bool(tunnel)
        if dist > TUNNEL_MATCH:
            unmatched += 1
            tunnel = flags[-1] if flags else False
        flags.append(tunnel)
    step = line.length / n
    runs = []
    for i, f in enumerate(flags):
        if runs and runs[-1][2] == f:
            runs[-1][1] = (i + 1) * step
        else:
            runs.append([i * step, (i + 1) * step, f])
    while len(runs) > 1 and min(b - a for a, b, _ in runs) < MIN_RUN:
        k = min(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        runs[k][2] = not runs[k][2]
        joined = []
        for run in runs:
            if joined and joined[-1][2] == run[2]:
                joined[-1][1] = run[1]
            else:
                joined.append(run)
        runs = joined
    return runs, unmatched * step
