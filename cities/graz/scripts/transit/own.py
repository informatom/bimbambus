"""The colour poster: every tram line on its own track, and their colours."""
import math
import sys
from itertools import combinations

import numpy as np
from scipy.spatial import cKDTree
import shapely
from shapely.geometry import LineString, Point

from transit.geometry import cumulative, left_normal, densify, smooth_along
from transit.colours import oklab
from transit.settings import *  # noqa: F403
from transit import settings as S


def own_tracks(tram_lines, tram_flags, order, metros):
    """Give every tram line its own track where lines share one (`farben`).

    follow() has put lines on the same track onto one path. Here they are moved side
    by side, OWN_CASING_W apart. In each bundle, a line goes on the side where it
    leaves the others; two lines that come in on one side and leave on the other
    swap once, in the middle of the track they really share (the same place for
    all lines there, so that a line crosses several at once). Lines stay apart until they are OWN_KEEP away from
    each other. Beside a U-Bahn line (see move_beside), a bundle grows away from it
    instead of around its middle. Returns the moved pieces and flags, metres side by
    side and metres in the same bundle for each pair of lines, and a function that
    gives a stop's points on all lines through it.
    """
    gap = OWN_CASING_W / S.PX_PER_M  # m between the middles of neighbouring lines
    keep = OWN_KEEP * gap
    rank = {n: i for i, n in enumerate(order)}
    pieces, flags = {}, {}
    for n in order:
        done = [densify(q, f) for q, f in zip(tram_lines[n], tram_flags[n])]
        pieces[n], flags[n] = [q for q, _ in done], [f for _, f in done]

    # Every vertex of every piece, and every segment.
    owner, xy_all, tan_all, cum_all, ranges = [], [], [], [], {}
    for n in order:
        for k, (_, drawn) in enumerate(pieces[n]):
            xy = np.array(drawn.coords)
            t = np.gradient(xy, axis=0)
            ranges[n, k] = (len(owner), len(owner) + len(xy))
            owner += [(n, k)] * len(xy)
            xy_all.append(xy)
            tan_all.append(t / np.linalg.norm(t, axis=1)[:, None])
            cum_all.append(cumulative(drawn))
    XY, TAN, CUM = np.vstack(xy_all), np.vstack(tan_all), np.concatenate(cum_all)
    line_of = np.array([rank[n] for n, _ in owner])
    last = np.zeros(len(XY), bool)
    last[[hi - 1 for _, hi in ranges.values()]] = True
    first = np.flatnonzero(~last)  # segment i runs from vertex i to i + 1
    A, B = XY[first], XY[first + 1]
    seg_len = np.hypot(*(B - A).T)
    seg_dir = (B - A) / seg_len[:, None]
    tree = shapely.STRtree(shapely.linestrings(np.stack([A, B], axis=1)))
    vi, si = tree.query(shapely.points(XY), predicate="dwithin", distance=keep)
    si_v = first[si]
    ok = (line_of[vi] != line_of[si_v]) & (np.abs(np.sum(TAN[vi] * seg_dir[si], axis=1)) > 0.8)
    vi, si, si_v = vi[ok], si[ok], si_v[ok]
    t = np.clip(np.sum((XY[vi] - A[si]) * seg_dir[si], axis=1), 0, seg_len[si])
    foot = A[si] + t[:, None] * seg_dir[si]
    dist = np.hypot(*(foot - XY[vi]).T)
    normal = np.stack([-TAN[:, 1], TAN[:, 0]], axis=1)  # left of the direction of travel
    lateral = np.sum((foot - XY[vi]) * normal[vi], axis=1)
    orient = np.sign(np.sum(TAN[vi] * seg_dir[si], axis=1))
    # near[v][m] = (piece of m, position on it, direction against v's line, distance, sideways)
    near = [{} for _ in XY]
    for j in np.lexsort((dist, line_of[si_v], vi)):
        v, (m, k) = vi[j], owner[si_v[j]]
        if m not in near[v]:
            near[v][m] = (k, CUM[si_v[j]] + t[j], orient[j], dist[j], lateral[j])

    # Keep only stretches that include enough really shared track (the rest are
    # lines on nearby streets) and stay parallel. Record which side each pair is on.
    # (a, b) -> [(piece of a, from, to, side at start, side at end, where they swap)]: side 1 if b is left of a.
    # Both lines record the pair: a line may be in several pieces (main line and loop) along one stretch.
    runs = {}
    trees = {}
    for n in order:
        idx = np.flatnonzero(line_of == rank[n])
        trees[n] = (cKDTree(XY[idx]), idx)

    def leaving(x, y, v, ahead):
        """Where x goes next to the end of a stretch at vertex v, apart from y (None if it doesn't,
        or if it goes round y on both sides, as a turning loop that y runs through: then the
        side doesn't matter there, and the other end of the stretch decides)."""
        tree_x, idx = trees[x]
        g = idx[tree_x.query_ball_point(XY[v], OWN_LOOK)]
        # Ahead, or turning away sharply (9 leaving 43 in Hernals turns by more than 90 degrees).
        g = [u for u in g if y not in near[u] and np.hypot(*(XY[u] - XY[v])) > 2 * OWN_EPS
             and (XY[u] - XY[v]) @ ahead > -0.5 * np.hypot(*(XY[u] - XY[v]))]
        # Only x's piece there, if it goes on: not its other direction on a street nearby (2 and 9 in Hernals).
        k = owner[v][1] if owner[v][0] == x else near[v][x][0]
        own = [u for u in g if owner[u][1] == k]
        g = own or g
        return XY[g].mean(axis=0) - XY[v] if g else None

    # The vertices of each line's turning loops (pieces with tunnel flags, see tram_route).
    loop_trees = {}
    for n in order:
        idx = np.array([u for (m, k), (lo, hi) in ranges.items() if m == n and flags[n][k] is not None
                        for u in range(lo, hi)], int)
        if len(idx):
            loop_trees[n] = (cKDTree(XY[idx]), idx)

    def around(x, v):
        """True if x's turning loop goes round the line at vertex v, on both sides, within
        OWN_LOOK: the other line runs through it (5 and O at Praterstern)."""
        if x not in loop_trees:
            return False
        tree_x, idx = loop_trees[x]
        g = idx[tree_x.query_ball_point(XY[v], OWN_LOOK)]
        across = (XY[g] - XY[v]) @ np.array([-TAN[v][1], TAN[v][0]]) if len(g) else np.zeros(0)
        n_left, n_right = int(np.sum(across > 2 * OWN_EPS)), int(np.sum(across < -2 * OWN_EPS))
        return min(n_left, n_right) >= 0.2 * (n_left + n_right) > 0

    def side(a, b, v, inside):
        """1 if b is left of a (seen along a) where their stretch ends at v, -1 if right, 0 if unclear.
        Also 0 if one goes round the other there: then the side doesn't matter, and the other end decides.
        Where they go next decides first; only if that's unclear, how far apart they are at v (where
        one line has just crossed the other, as 31 and 1 near Schottenring, that would be wrong).
        Directions are seen along the shared track, from the vertex inside to v (OWN_END metres): at v,
        a line may already have turned (2 at Dornbach, which would hide where 10 goes)."""
        if around(a, v) or around(b, v):
            return 0.0
        chord = XY[v] - XY[inside]
        ahead = chord / np.hypot(*chord) if np.hypot(*chord) > 1 else TAN[v] * (1 if inside <= v else -1)
        travel = ahead if ahead @ TAN[v] >= 0 else -ahead
        da, db = leaving(a, b, v, ahead), leaving(b, a, v, ahead)  # one of them ends here
        cross = lambda p, q: p[0] * q[1] - p[1] * q[0]
        for d, sign in ((db, 1), (da, -1)):
            if d is not None and abs(cross(travel, d)) > 0.2 * np.hypot(*d):
                return sign * float(np.sign(cross(travel, d)))
        lat = near[v][b][4]
        return float(np.sign(lat)) if abs(lat) > 2 * OWN_EPS else 0.0

    back = round(OWN_END / 5)  # vertices, which densify() puts 5 m apart
    for (n, k), (lo, hi) in ranges.items():
        for m in {m for v in range(lo, hi) for m in near[v]}:
            inside = [m in near[v] for v in range(lo, hi)]
            i = 0
            while i < hi - lo:
                if not inside[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < hi - lo and inside[j + 1]:
                    j += 1
                same = [u for u in range(i, j + 1) if near[lo + u][m][3] <= OWN_EPS]
                core = sum(CUM[lo + u + 1] - CUM[lo + u] for u in same if u < j)
                if core < OWN_MIN:
                    for u in range(i, j + 1):
                        del near[lo + u][m]
                else:
                    runs.setdefault((n, m), []).append(
                        (k, CUM[lo + i], CUM[lo + j], side(n, m, lo + i, lo + min(i + back, j)), side(n, m, lo + j, lo + max(j - back, i)),
                         (CUM[lo + same[0]] + CUM[lo + same[-1]]) / 2))
                i = j + 1

    def lookup(a, b, k, pos):
        """Length of a's stretch with b at pos, and 1 if b is left of a there (0 if unclear)."""
        for k2, p0, p1, s0, s1, swap in runs.get((a, b), []):
            if k2 == k and p0 - 20 <= pos <= p1 + 20:
                return p1 - p0, (s0 if pos < swap else s1) if s0 and s1 and s0 != s1 else s0 or s1
        return -1, 0

    def prefer(a, b, at_a, at_b):
        """1 if b is left of a, seen along a. Uses the longer view of the stretch, a's or b's."""
        length_a, side_a = lookup(a, b, *at_a[:2])
        length_b, side_b = lookup(b, a, *at_b[:2])
        side_b *= -at_a[2] * at_b[2]  # a left of b (along b) is b left of a (along a) if they go the same way
        known = [(length, side) for length, side in ((length_a, side_a), (length_b, side_b)) if side]
        return max(known)[1] if known else from_main(a, b, at_a[0]) or 1

    def from_main(a, b, k):
        """For a stretch where neither line knows the side: the side b has on a's main line
        where a's piece k (another direction's street, or a loop) leaves it, so that they keep
        their order there (62 and the Badner Bahn in Meidling, on both streets). 0 if unknown."""
        if k == 0:
            return 0
        start = ranges[a, k][0]
        main = pieces[a][0][1]
        at = main.project(Point(XY[start]))
        lo, hi = ranges[a, 0]
        u = lo + int(np.argmin(np.abs(CUM[lo:hi] - at)))
        best = None
        for k2, p0, p1, s0, s1, swap in runs.get((a, b), []):
            gap_ = max(p0 - at, at - p1, 0)
            if k2 == 0 and gap_ <= OWN_LOOK and (best is None or gap_ < best[0]):
                best = (gap_, s0 if at < swap else s1) if s0 and s1 else (gap_, s0 or s1)
        if not best or not best[1]:
            return 0
        return best[1] * (1 if TAN[start] @ TAN[u] >= 0 else -1)  # the same side of the street

    # The U-Bahn line closest to each vertex, if it runs alongside.
    points = shapely.points(XY)
    metro_dist, metro_side = np.full(len(XY), np.inf), np.zeros(len(XY))
    for metro in metros.values():
        d = shapely.distance(points, metro)
        for v in np.flatnonzero(d < metro_dist):
            if d[v] * S.PX_PER_M > CASING_W / 2 + 8 * OWN_CASING_W or not near[v]:
                continue
            at = metro.project(points[v])
            q, (nx, ny) = metro.interpolate(at), left_normal(metro, at)
            if abs(TAN[v] @ np.array([ny, -nx])) > 0.8:
                metro_dist[v], metro_side[v] = d[v], np.sign((np.array([q.x, q.y]) - XY[v]) @ normal[v])

    # The slot of every vertex in its bundle, and how far that moves it.
    shift, beside, together = np.zeros_like(XY), {}, {}
    for v in range(len(XY)):
        if not near[v]:
            continue
        n, k = owner[v]
        where = {n: (k, CUM[v], 1)} | {m: e[:3] for m, e in near[v].items()}
        ref = min(where, key=rank.get)
        o_ref = where[ref][2]
        left = dict.fromkeys(where, 0)
        for x, y in combinations(where, 2):
            a, b = (x, y) if rank[x] < rank[y] else (y, x)
            left[b if prefer(a, b, where[a], where[b]) * where[a][2] * o_ref > 0 else a] += 1
        bundle = sorted(where, key=lambda x: (-left[x], rank[x]))
        slot, size = bundle.index(n), len(bundle)
        middle = (size - 1) / 2
        if metro_dist[v] * S.PX_PER_M < CASING_W / 2 + size * OWN_CASING_W + 1:
            middle = 0 if metro_side[v] * o_ref > 0 else size - 1  # the line next to the U-Bahn stays put
        shift[v] = (middle - slot) * gap * o_ref * normal[v]
        step = CUM[v + 1] - CUM[v] if not last[v] else 0
        for m in bundle[max(slot - 1, 0):slot] + bundle[slot + 1:slot + 2]:
            beside[frozenset((n, m))] = beside.get(frozenset((n, m)), 0) + step
        for m in bundle:
            if m != n:
                together[frozenset((n, m))] = together.get(frozenset((n, m)), 0) + step

    moved, new_flags = {}, flags
    for n in order:
        moved[n] = []
        for k, (real, _) in enumerate(pieces[n]):
            lo, hi = ranges[n, k]
            new = XY[lo:hi] + smooth_along(shift[lo:hi], CUM[lo:hi], OWN_SMOOTH)
            moved[n].append((real, LineString(new)))

    def stop_points(n, q, lines_with_stop):
        """The points of a stop at q (on n's path before moving) on every line through it that stops there."""
        tree_n, idx = trees[n]
        v = idx[tree_n.query((q.x, q.y))[1]]
        found = []
        for m, e in [(n, (owner[v][1], CUM[v])), *((m, e[:2]) for m, e in near[v].items() if e[3] <= OWN_EPS)]:
            if m in lines_with_stop:
                lo, hi = ranges[m, e[0]]
                drawn = np.array(moved[m][e[0]][1].coords)
                found.append(Point([float(np.interp(e[1], CUM[lo:hi], drawn[:, c])) for c in (0, 1)]))
        return found

    # To check: pairs of lines that cross twice within OWN_TWICE metres.
    twice = []
    for a, b in combinations(order, 2):
        if frozenset((a, b)) not in together:
            continue
        points = []
        for _, ga in moved[a]:
            for _, gb in moved[b]:
                x = ga.intersection(gb)
                points += [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]
        for p, q in combinations(points, 2):
            if 5 < p.distance(q) < OWN_TWICE:
                twice.append(f"{a}/{b} ({p.distance(q):.0f} m)")
                break
    return moved, new_flags, beside, together, stop_points, twice


def spread_colours(beside, together, lines, palette, fixed):
    """One colour per line from a larger palette. Lines side by side (for at least
    OWN_NEXT_MIN metres) must differ. Lines that share track at all should differ too
    (2 plus 1 per km together, if not). Each colour should be used about equally often,
    and none close to a fixed line beside it (the Badner Bahn). Local search from
    several starts; the result is always the same."""
    near = {n: set() for n in lines}
    for p, m in beside.items():
        if m >= OWN_NEXT_MIN:
            a, b = tuple(p)
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
    soft = {n: {} for n in lines}
    for p, m in together.items():
        a, b = tuple(p)
        if m >= OWN_NEXT_MIN and a in soft and b in soft and b not in near[a]:
            soft[a][b] = soft[b][a] = 2 + m / 1000
    close = {c: {f for f in set(fixed.values()) if np.linalg.norm(oklab(c) - oklab(f)) < 0.12} for c in palette}
    mean = len(lines) / len(palette)

    def cost(n, c, col):
        counts = sum(col[m] == c for m in lines if m != n)
        return (1000 * sum(col.get(m, fixed.get(m)) == c for m in near[n])
                + 50 * sum(fixed[m] in close[c] for m in near[n] if m in fixed)
                + sum(w for m, w in soft[n].items() if col[m] == c)
                + 0.5 * ((counts + 1 - mean) ** 2 - (counts - mean) ** 2))

    def total(col):
        counts = [sum(v == c for v in col.values()) for c in palette]
        return (sum(1000 * (col[n] == col.get(m, fixed.get(m)) and (m in fixed or n < m)) for n in lines for m in near[n])
                + sum(50 * (fixed[m] in close[col[n]]) for n in lines for m in near[n] if m in fixed)
                + sum(w for n in lines for m, w in soft[n].items() if n < m and col[n] == col[m])
                + 0.5 * sum((k - mean) ** 2 for k in counts))

    best, best_cost = None, math.inf
    for seed in SPREAD_SEEDS:
        rng = np.random.default_rng(seed)
        col = {n: palette[int(rng.integers(len(palette)))] for n in lines}
        for _ in range(SPREAD_ROUNDS):
            changed = False
            for n in rng.permutation(lines):
                now = {c: cost(n, c, col) for c in palette}
                c = min(palette, key=lambda c: (now[c], palette.index(c)))
                if now[c] < now[col[n]] - 1e-9:
                    col[n], changed = c, True
            if not changed:
                break
        if total(col) < best_cost - 1e-9:
            best, best_cost = dict(col), total(col)
    pairs = [tuple(p) for p, m in beside.items() if m >= OWN_NEXT_MIN]
    clash = [f"{a}/{b}" for a, b in pairs if best.get(a, fixed.get(a)) == best.get(b, fixed.get(b))]
    if clash:
        sys.exit(f"Lines side by side with the same colour: {clash}")
    same = sorted(f"{a}/{b}" for a in lines for b in soft[a] if a < b and best[a] == best[b])
    return best, pairs, same
