"""Geometry along lines: smoothing, distances along a line, normals, moving pieces sideways."""
import math

import numpy as np
import shapely
from shapely.geometry import LineString

from transit.settings import *  # noqa: F403
from transit import settings as S


def smooth(pts, sigma=None, step=STEP):
    sigma = sigma or S.SMOOTH
    r = round(3 * sigma / step)
    out = []
    for i in range(len(pts)):
        k = min(r, i, len(pts) - 1 - i)  # symmetric window, so ends don't move
        w = [math.exp(-0.5 * (j * step / sigma) ** 2) for j in range(-k, k + 1)]
        out.append(tuple(sum(a * pts[i + j][c] for a, j in zip(w, range(-k, k + 1))) / sum(w) for c in (0, 1)))
    return LineString(out)


def segment_tree(geom):
    """An index of the geometry's pieces, with lines cut into their segments, so that
    the distance from many points to it is fast: the distance to a line is the
    smallest distance to one of its segments, exactly as shapely computes it."""
    pieces = []
    for g in shapely.get_parts(geom):
        if g.geom_type == "LineString":
            xy = shapely.get_coordinates(g)
            pieces += list(shapely.linestrings(np.stack([xy[:-1], xy[1:]], axis=1)))
        else:
            pieces.append(g)  # points and areas as they are (inside an area, the distance is 0)
    return shapely.STRtree(pieces)


def distances(xy, geom, tree=None):
    """The distance from each point (rows of xy) to the geometry, the same as
    Point(p).distance(geom), but in one go."""
    points = shapely.points(np.asarray(xy, float))
    if geom.is_empty:
        return np.full(len(points), np.nan)
    idx, d = (tree or segment_tree(geom)).query_nearest(points, return_distance=True, all_matches=False)
    out = np.full(len(points), np.inf)
    out[idx[0]] = d
    return out


def overlap_sum(b, shapes, bounds):
    """sum(b.intersection(o).area for o in shapes), the same number, but only for the
    shapes whose box meets b's: the others add 0. shapes: an array, bounds: shapely.bounds(shapes)."""
    x0, y0, x1, y1 = b.bounds
    hit = np.flatnonzero((bounds[:, 0] <= x1) & (bounds[:, 2] >= x0) & (bounds[:, 1] <= y1) & (bounds[:, 3] >= y0))
    return sum(shapely.area(shapely.intersection(b, shapes[hit])).tolist()) if len(hit) else 0


def points_along(line, at):
    """The points at these distances along the line, as an array. Within about 1e-9 m
    of line.interpolate(), but without walking along the line for each point."""
    xy, cum = np.array(line.coords), cumulative(line)
    return np.column_stack([np.interp(at, cum, xy[:, 0]), np.interp(at, cum, xy[:, 1])])


def cumulative(line):
    xy = np.array(line.coords)
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])


def left_normal(line, s):
    a, b = line.interpolate(max(s - STEP, 0)), line.interpolate(min(s + STEP, line.length))
    d = math.hypot(b.x - a.x, b.y - a.y)
    return np.array([-(b.y - a.y) / d, (b.x - a.x) / d])


def turn(a, b):
    """Angle between two directions (0 to pi)."""
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


def heading(line, s):
    a, b = line.interpolate(max(s - 6, 0)), line.interpolate(min(s + 6, line.length))
    return math.atan2(b.y - a.y, b.x - a.x)


def displace(line, s, e, target, fade=SHARED_FADE):
    """Move the part of a line from s to e to target(i, point). It returns to its route over fade."""
    cum, xy = cumulative(line), np.array(line.coords)
    inside = [i for i, pos in enumerate(cum) if s <= pos <= e]
    if not inside:
        return line
    shift = {i: np.array(target(i, xy[i])) - xy[i] for i in inside}
    for i, pos in enumerate(cum):
        if i in shift:
            xy[i] += shift[i]
        else:
            gap, edge = (s - pos, shift[inside[0]]) if pos < s else (pos - e, shift[inside[-1]])
            if gap < fade:
                xy[i] += edge * (1 + math.cos(math.pi * gap / fade)) / 2
    return LineString(xy)


def moved_point(piece, pos):
    """The point on the drawn line for a position on the real one. Both have the same vertices."""
    real, drawn = piece
    return drawn.interpolate(float(np.interp(pos, cumulative(real), cumulative(drawn))))


def densify(piece, flags, step=5):
    """The piece with vertices at most step m apart (the real line gets the same new
    vertices), and its tunnel flags (None, or one per vertex) for the new vertices."""
    r, d = np.array(piece[0].coords), np.array(piece[1].coords)
    seg = np.hypot(*np.diff(d, axis=0).T)
    out_r, out_d, src = [r[0]], [d[0]], [0]
    for i, length in enumerate(seg):
        k = math.ceil(length / step)  # 0 for a point that is there twice
        for j in range(1, k + 1):
            out_r.append(r[i] + j / k * (r[i + 1] - r[i]))
            out_d.append(d[i] + j / k * (d[i + 1] - d[i]))
            src.append(i)
    new_flags = None if flags is None else [flags[src[j + 1]] for j in range(len(src) - 1)] + [flags[-1]]
    return (LineString(out_r), LineString(out_d)), new_flags


def smooth_along(values, cum, sigma):
    """Gaussian smoothing of values (one row per vertex) along a line."""
    out, lo, hi = np.empty_like(values), 0, 0
    for i, c in enumerate(cum):
        while cum[lo] < c - 3 * sigma:
            lo += 1
        while hi < len(cum) and cum[hi] <= c + 3 * sigma:
            hi += 1
        w = np.exp(-0.5 * ((cum[lo:hi] - c) / sigma) ** 2)
        out[i] = w @ values[lo:hi] / w.sum()
    return out


def flag_runs(cum, flags, shortest=0):
    """(start, end) of the stretches where flags (one per vertex, for the piece after it)
    are true. Runs shorter than shortest take on the flag of the runs beside them."""
    runs = []
    for i in range(len(cum) - 1):
        if runs and runs[-1][2] == flags[i]:
            runs[-1][1] = cum[i + 1]
        else:
            runs.append([cum[i], cum[i + 1], flags[i]])
    while shortest and len(runs) > 1 and min(b - a for a, b, _ in runs) < shortest:
        k = min(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        runs[k][2] = not runs[k][2]
        joined = []
        for run in runs:
            if joined and joined[-1][2] == run[2]:
                joined[-1][1] = run[1]
            else:
                joined.append(run)
        runs = joined
    return [(a, b) for a, b, f in runs if f]


def short_pieces(geoms, n=16):
    """Lines and outlines in pieces of at most n points, so that a spatial index finds the
    nearest one quickly: a long line has a large bounding box and is near everything."""
    out = []
    for geom in geoms:
        for g in getattr(geom, "geoms", [geom]):
            x0, y0, x1, y1 = g.bounds
            if g.geom_type == "Polygon" and max(x1 - x0, y1 - y0) < 300:  # names and dots stay whole
                out.append(g)  # (a number can lie inside a name's box, far from its outline)
                continue
            if g.geom_type == "Polygon":  # buffered lines: too narrow for a number inside
                rings = [g.exterior, *g.interiors]
            elif g.geom_type == "LineString":
                rings = [g]
            else:
                out.append(g)
                continue
            for r in rings:
                c = np.asarray(r.coords)
                out += [LineString(c[k:k + n + 1]) for k in range(0, max(len(c) - 1, 1), n) if len(c[k:k + n + 1]) > 1]
    return out
