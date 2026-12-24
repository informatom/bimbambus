"""Trams and buses: routes, turning loops, shared track, moving beside other lines, stops."""
import heapq
import math

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.ops import substring, unary_union

from transit.osm import metres, load, track_level
from transit.geometry import smooth, cumulative, left_normal, turn, heading, displace, moved_point
from transit.metro import shared_runs
from transit.settings import *  # noqa: F403
from transit import settings as S


def tram_colors(n):
    """A tram-like line's colour and outline: the trams', or the O-Bus's where a city has both (Linz)."""
    return (S.OBUS_COLOR, S.OBUS_CASING) if n in S.OBUS_LINES else (S.TRAM_COLOR, S.TRAM_CASING)


class Tracks:
    """OSM's tram tracks as a network that can only be used in the direction of travel. For the
    O-Bus, the roads its routes run on (S.TRAM_LAYERS), where buses keep to one-way streets and
    roundabouts, unless they may go both ways (oneway:bus or oneway:psv = no)."""

    def __init__(self, osm, layers=None):
        self.edges, points, self.out = [], {}, {}
        ways = [w for layer in layers or S.TRAM_LAYERS if osm is None or (osm / f"{layer}.json").exists() for w in load(osm, layer)]
        for w in {w.get("id", k): w for k, w in enumerate(ways)}.values():  # a way can be in two layers
            tags, ids = w.get("tags", {}), w.get("nodes")
            if not ids or not ("railway" in tags or tags.get("highway", "platform") != "platform"):
                continue  # the route relations, their stops and platforms
            points.update(zip(ids, metres((q["lon"], q["lat"]) for q in w["geometry"])))
            preferred = tags.get("railway:preferred_direction")
            one_way = (tags.get("oneway") in ("yes", "-1") or preferred in ("forward", "backward")
                       or tags.get("junction") in ("roundabout", "circular"))
            if "no" in (tags.get("oneway:bus"), tags.get("oneway:psv")):
                one_way = False
            backward = one_way and (tags.get("oneway") == "-1" or tags.get("oneway") != "yes" and preferred == "backward")
            for a, b in zip(ids, ids[1:]):
                if a != b and not backward:
                    self.edges.append((a, b, tags))
                if a != b and (backward or not one_way):
                    self.edges.append((b, a, tags))
        self.lines = [LineString([points[a], points[b]]) for a, b, _ in self.edges]
        self.angle = [math.atan2(points[b][1] - points[a][1], points[b][0] - points[a][0]) for a, b, _ in self.edges]
        for k, (a, _, _) in enumerate(self.edges):
            self.out.setdefault(a, []).append(k)
        self.tree = shapely.STRtree(self.lines)
        in_tunnel = [e[2].get("tunnel") == "yes" for e in self.edges]
        self.tunnels = unary_union([g for g, x in zip(self.lines, in_tunnel) if x])
        self.surface = unary_union([g for g, x in zip(self.lines, in_tunnel) if not x])

    def near(self, point, angle, radius=20):
        return {int(k): self.lines[k].distance(point) for k in self.tree.query(point.buffer(radius))
                if self.lines[k].distance(point) <= radius and turn(self.angle[k], angle) < math.radians(50)}

    def route(self, starts, goals, guide=None, avoid=None, limit=4000):
        """Cheapest way from one of the starts to one of the goals ({edge: extra cost}), without
        sharp turns. With a guide, it stays close to that line. Returns (cost, edges)."""
        queue, done, best = [(3 * d, k, -1) for k, d in starts.items()], {}, None
        heapq.heapify(queue)
        while queue:
            cost, k, before = heapq.heappop(queue)
            if best and cost >= best[0]:
                break
            if k in done:
                continue
            done[k] = before
            if k in goals and (best is None or cost + 3 * goals[k] < best[0]):
                best = cost + 3 * goals[k], k
            for m in self.out.get(self.edges[k][1], ()):
                if avoid and avoid(m):
                    continue
                if m in done or self.edges[m][1] == self.edges[k][0] or turn(self.angle[m], self.angle[k]) > math.radians(S.LOOP_TURN):
                    continue
                g = self.lines[m]
                away = min(g.interpolate(0.5, normalized=True).distance(guide), 30) if guide else 0
                if cost + g.length * (1 + away / 4) <= limit:
                    heapq.heappush(queue, (cost + g.length * (1 + away / 4), m, k))
        if best is None:
            return None
        way_ = [best[1]]
        while done[way_[-1]] != -1:
            way_.append(done[way_[-1]])
        return best[0], way_[::-1]


def split_point(arrive, depart):
    """Where two directions stop running side by side near an end: positions on both."""
    beside, s = 0, arrive.length
    while s > max(arrive.length - LOOP_MAX, 0):
        q = arrive.interpolate(s)
        at = depart.project(q)
        parallel = (q.distance(depart) <= LOOP_CLOSE and at < LOOP_MAX
                    and turn(heading(arrive, s), heading(depart, at) + math.pi) < math.radians(30))
        beside = beside + 3 if parallel else 0
        if beside >= LOOP_SIDE:
            s += LOOP_SIDE - 3
            return s, depart.project(arrive.interpolate(s))
        s -= 3
    return None


def turning_loop(tracks, arrive, depart, s, t, tunnel=None):
    """The whole way round at an end: from position s on arrive, past the arrival
    and departure stops, to position t on depart. tunnel: True if the stops must be
    in a tunnel, False if the loop can't use one, None for either. Returns (line, tunnel flag per
    vertex, True if it follows OSM's tracks)."""
    end, start = Point(arrive.coords[-1]), Point(depart.coords[0])
    way_in, way_out = substring(arrive, s, arrive.length), substring(depart, 0, t)
    at_end, at_start = tracks.near(end, heading(arrive, arrive.length)), tracks.near(start, heading(depart, 0))
    def in_tunnel(k):
        return tracks.edges[k][2].get("tunnel") == "yes"

    if tunnel is not None:
        at_end, at_start = ({k: d for k, d in v.items() if in_tunnel(k) == tunnel} for v in (at_end, at_start))
    avoid = in_tunnel if tunnel is False else None
    # Several tracks can be close to the arrival stop: try each of them and
    # keep the cheapest way round.
    path_, best = None, math.inf
    from_split = tracks.near(arrive.interpolate(s), heading(arrive, s))
    to_split = tracks.near(depart.interpolate(t), heading(depart, t))
    for k, away in at_end.items():
        first = tracks.route(from_split, {k: away}, way_in if way_in.length > 1 else None, avoid)
        if not first or first[0] >= best:
            continue
        # If both stops are on the same piece of track, the tram only has to go round
        # if it would otherwise have to drive backwards.
        if k in at_start and tracks.lines[k].project(start) >= tracks.lines[k].project(end) - 1:
            second = 0, [k]
        else:
            goals = {g: d for g, d in at_start.items() if g != k}
            second = tracks.route({k: 0}, goals, None, avoid) if goals else None
        third = second and tracks.route({second[1][-1]: 0}, to_split, way_out if way_out.length > 1 else None,
                                        avoid)
        if third and first[0] + second[0] + third[0] < best:
            best = first[0] + second[0] + third[0]
            path_ = first[1] + second[1][1:] + third[1][1:]
    # O-Buses also run on batteries (user, 2026-12-21), so where they turn may have no wires, and the
    # way round along the wires can be a long detour (14 at Polizeidirektion: 2.4 km).
    if path_ and sum(tracks.lines[k].length for k in path_) > way_in.length + way_out.length + LOOP_DETOUR:
        path_ = None
    if path_:
        coords = [tracks.lines[path_[0]].coords[0]] + [tracks.lines[k].coords[1] for k in path_]
        raw = LineString(coords)
        bounds = np.cumsum([tracks.lines[k].length for k in path_])
        # Start and end exactly where the two directions separate.
        a = tracks.lines[path_[0]].project(arrive.interpolate(s))
        last = tracks.lines[path_[-1]]
        b = raw.length - last.length + last.project(depart.interpolate(t))
    else:
        raw = LineString([*way_in.coords, *way_out.coords])
        a, b, bounds = 0, raw.length, None
    if b - a < 2 * LOOP_STEP:
        return None
    n = max(round((b - a) / LOOP_STEP), 4)
    at = np.linspace(a, b, n + 1)
    line = smooth([(q.x, q.y) for q in (raw.interpolate(x) for x in at)], LOOP_SMOOTH, LOOP_STEP)
    if bounds is None:
        return line, [False] * (n + 1), False
    flags = [tracks.edges[path_[min(int(np.searchsorted(bounds, x)), len(path_) - 1)]][2].get("tunnel") == "yes"
             for x in at]
    return line, flags, True


def tram_route(data, tracks, name, cut=None):
    """The main line, a line for each stretch where direction 1 takes another
    route, and the turning loops as (line, tunnel flags, follows OSM, end stop).
    Without tracks (buses), there are no loops. A bus line that runs one way only (Graz 48S) has
    one direction, which then stands for both. cut: cut_at_city()'s result, for a line that leaves the
    city: no loop where it's cut."""
    dirs = data["directions"]
    d0, d1 = (dirs.get(d, dirs["0"])["line"] for d in ("0", "1"))
    ranges, loops = {"0": [0, d0.length], "1": [0, d1.length]}, []
    for x, y, arrive, depart in (("0", "1", d0, d1), ("1", "0", d1, d0)):
        if tracks is None or name in S.NO_LOOPS:
            continue
        stop = dirs[x]["stops"][-1]["name"]
        if stop == CUT.get(name) or cut and cut[x][1]:
            continue
        s, t = split_point(arrive, depart) or (arrive.length, 0)
        loop = turning_loop(tracks, arrive, depart, s, t, name in LOOP_TUNNEL[stop] if stop in LOOP_TUNNEL else None)
        if loop:
            loops.append((*loop, stop))
            ranges[x][1], ranges[y][0] = s, t
    (a0, b0), (a1, b1) = ranges["0"], ranges["1"]
    d0, d1 = substring(d0, a0, b0), substring(d1, a1, b1)
    n, pts = round(d0.length / STEP), []
    for i in range(n + 1):
        p = d0.interpolate(i / n, normalized=True)
        q = d1.interpolate(d1.project(p))
        pts.append(((p.x + q.x) / 2, (p.y + q.y) / 2) if p.distance(q) <= TRAM_APART else (p.x, p.y))
    line = smooth(pts)
    far = [i * STEP for i in range(int(d1.length // STEP) + 1) if d1.interpolate(i * STEP).distance(d0) > TRAM_APART]
    runs = []
    # A bus's other direction that only crosses the main line is still on its own street (9A at
    # Gatterholzgasse, user); for trams, every return to the main line ends a stretch.
    join = BUS_BRANCH_GAP if tracks is None else STEP
    for s in far:
        if runs and s - runs[-1][1] <= join:
            runs[-1][1] = s
        else:
            runs.append([s, s])
    branches = []
    for s, e in runs:
        if e - s >= TRAM_BRANCH_MIN:
            s, e = max(s - 40, 0), min(e + 40, d1.length)
            mid = [d1.interpolate(x) for x in np.arange(s, e, STEP)]
            mid = [line.interpolate(line.project(mid[0])), *mid, line.interpolate(line.project(mid[-1]))]
            branches.append(smooth([(p.x, p.y) for p in mid]))
    return line, branches, loops


def move_beside(line, metros, width=None, under=None, min_length=TRAM_BESIDE_MIN):
    """Move a tram line off the U-Bahn lines it would cover, on the side where it mostly runs.
    width: of the moved line with its outline (px), TRAM_CASING_W if not given. under:
    the same for each line in metros, CASING_W if not given."""
    moved = []
    for name, metro in metros.items():
        under_w = (under or {}).get(name, CASING_W)
        clear = ((under_w + (S.TRAM_CASING_W if width is None else width)) / 2 + 0.5) / S.PX_PER_M
        if line.distance(metro) > clear:  # for speed; shared_runs would find nothing
            continue
        for s, e in shared_runs(line, metro, clear, min_length):
            def parts(xy):
                at = metro.project(Point(xy))
                q = metro.interpolate(at)
                return np.array([q.x, q.y]), left_normal(metro, at)

            total = 0
            for xy, pos in zip(line.coords, cumulative(line)):
                if s <= pos <= e:
                    q, normal = parts(xy)
                    total += np.dot(np.array(xy) - q, normal)
            side = 1 if total >= 0 else -1

            def target(i, xy):
                q, normal = parts(xy)
                return q + side * clear * normal

            line = smooth([tuple(q) for q in displace(line, s, e, target).coords])
            moved.append(f"{round(s)}-{round(e)} m beside {name}")
    return line, moved


def real_crossing(q, real, s_lines, limit=250):
    """Where a tram or bus really crosses the S-Bahn, for a crossing q of the drawn lines: the crossing
    of the real routes closest to q, with the S-Bahn line there, or (None, None) if none is within
    limit. Drawn lines are moved beside each other, so q can be some way off."""
    found = []
    for v in s_lines.values():
        x = real.intersection(v["real"])
        found += [] if x.is_empty else [(c.centroid, v) for c in getattr(x, "geoms", [x])]
    at, v = min(found, key=lambda c: q.distance(c[0]), default=(None, None))
    return (at, v) if at is not None and at.distance(q) < limit else (None, None)


def around_line(line, q, other, width):
    """(start, end) of the piece of line around its crossing q with other, which is
    width px wide with its outline: as far as they're closer than both outlines need."""
    pos = line.project(q)
    a = b = pos
    clear = ((CASING_W + width) / 2 + 1) / S.PX_PER_M
    while pos - a < 200 and a > 0 and line.interpolate(a).distance(other) < clear:
        a -= STEP
    while b - pos < 200 and b < line.length and line.interpolate(b).distance(other) < clear:
        b += STEP
    return max(a, 0), min(b, line.length)


def follow(piece, earlier, min_length=None, bridge=0, fade=100, within=None):
    """Put a line exactly on the earlier lines wherever they really run on the same
    track. earlier: (piece, how close they have to be). They have to run together for
    min_length (TRAM_SHARED_MIN if not given). Stretches less than bridge apart are
    joined. The line returns to its own route over fade. within: (start, end) on the
    real line, if only that part may follow."""
    real, drawn = piece
    cum_real, cum_drawn = cumulative(real), cumulative(drawn)
    for other, limit in earlier:
        if real.distance(other[0]) > limit:
            continue
        other_real, other_drawn = cumulative(other[0]), cumulative(other[1])  # once per line, for speed
        runs = []
        for s, e in shared_runs(real, other[0], limit, min_length or TRAM_SHARED_MIN):
            if within:
                s, e = max(s, within[0]), min(e, within[1])
                if e <= s:
                    continue
            if runs and s - runs[-1][1] < bridge:
                runs[-1][1] = e
            else:
                runs.append([s, e])
        for s, e in runs:
            def target(i, xy):
                pos = other[0].project(Point(real.coords[i]))
                q = other[1].interpolate(float(np.interp(pos, other_real, other_drawn)))
                return q.x, q.y

            a, b = np.interp([s, e], cum_real, cum_drawn)
            drawn = displace(drawn, a, b, target, fade)
            cum_drawn = cumulative(drawn)
    return real, drawn


def ease_join(line, a, b):
    """Replace the line from a to b by a curve that keeps both ends and the line's
    direction there, where a line joins another one at an angle. Keeps the vertices."""
    def towards(p, q):
        v = np.array([q.x - p.x, q.y - p.y])
        return v / (np.hypot(*v) or 1)

    p0, p1 = line.interpolate(a), line.interpolate(b)
    t0 = towards(line.interpolate(max(a - 2 * STEP, 0)), p0)
    t1 = towards(p1, line.interpolate(min(b + 2 * STEP, line.length)))
    d = p0.distance(p1)
    xy, cum = np.array(line.coords), cumulative(line)
    for i, pos in enumerate(cum):
        if a < pos < b:
            u = (pos - a) / (b - a)
            xy[i] = ((2 * u**3 - 3 * u**2 + 1) * np.array([p0.x, p0.y]) + (u**3 - 2 * u**2 + u) * d * t0
                     + (-2 * u**3 + 3 * u**2) * np.array([p1.x, p1.y]) + (u**3 - u**2) * d * t1)
    return LineString(xy)


def attach(branch, line, ends_only=False, free=(False, False)):
    """Bend both ends of a branch or loop so that they meet the line, which may
    have been moved. Loops only meet one of its two ends (ends_only).
    free: ends that stay where they are, as the line ends there (second_route())."""
    cum, xy = cumulative(branch), np.array(branch.coords)
    total, new = cum[-1], xy.copy()
    tips = [Point(line.coords[0]), Point(line.coords[-1])]
    middle = Point((xy[0] + xy[-1]) / 2)
    for end in (0, -1):
        if free[end]:
            continue
        target = min(tips, key=middle.distance) if ends_only else line.interpolate(line.project(Point(xy[end])))
        edge = np.array([target.x, target.y]) - xy[end]
        fade = min(max(30, 4 * np.hypot(*edge)) if ends_only else SHARED_FADE, total / 2)
        for i, pos in enumerate(cum):
            gap = pos if end == 0 else total - pos
            if gap < fade:
                new[i] += edge * (1 + math.cos(math.pi * gap / fade)) / 2
    return LineString(new)


def in_parts(piece, tracks, flags=None):
    """Split the drawn line into [(part, in tunnel)]. Without flags, the nearest track decides."""
    real, drawn = piece
    shortest = 20 if flags else MIN_RUN
    if flags is None:
        flags = []
        for xy in real.coords:
            q = Point(xy)
            d = q.distance(tracks.tunnels)
            flags.append(d <= TRAM_TUNNEL_MATCH and d <= q.distance(tracks.surface) + 1)
    cum, runs = cumulative(drawn), []
    for i in range(len(cum) - 1):
        if runs and runs[-1][2] == flags[i]:
            runs[-1][1] = cum[i + 1]
        else:
            runs.append([cum[i], cum[i + 1], flags[i]])
    while len(runs) > 1 and min(b - a for a, b, _ in runs) < shortest:
        k = min(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        runs[k][2] = not runs[k][2]
        joined = []
        for run in runs:
            if joined and joined[-1][2] == run[2]:
                joined[-1][1] = run[1]
            else:
                joined.append(run)
        runs = joined
    return [(substring(drawn, a, b), tunnel) for a, b, tunnel in runs]


def second_route(data, pieces):
    """The stretches of a line's second route (directions 2 and 3: trips take turns between two routes,
    Innsbruck's T and R) that aren't on its pieces yet. pieces: (real, drawn) so far. Returns, for each,
    its line and whether its start and its end are where the line ends, so that they join nothing."""
    found, done = [], [g for g, _ in pieces] + [data["directions"][d]["line"] for d in ("0", "1") if d in data["directions"]]
    for d in ("2", "3"):
        if d not in data["directions"]:
            continue
        way, runs = data["directions"][d]["line"], []
        for i in range(int(way.length // STEP) + 1):
            if min(way.interpolate(i * STEP).distance(g) for g in done) > TRAM_APART:
                if runs and i * STEP - runs[-1][1] <= BUS_BRANCH_GAP:
                    runs[-1][1] = i * STEP
                else:
                    runs.append([i * STEP, i * STEP])
        for s, e in runs:
            if e - s >= TRAM_BRANCH_MIN:
                s, e = max(s - 40, 0), min(e + 40, way.length)
                free = (s == 0, e == way.length)
                pts = [way.interpolate(x) for x in (*np.arange(s, e, STEP), e)]
                for k in (0, -1):
                    if not free[k]:
                        near = min(done, key=pts[k].distance)
                        pts.insert(0 if k == 0 else len(pts), near.interpolate(near.project(pts[k])))
                found.append((smooth([(p.x, p.y) for p in pts]), free))
        done.append(way)
    return found


def tram_stops(data, pieces, merge=None):
    """(name, point) per stop. Both directions share one marker on the main line.
    Elsewhere, such as in loops, they only do if they're at the same place. merge (m):
    on the main line too, only stops this close along it share one (buses: their two
    directions can be on different streets, and the main line can run out to an end
    and back between them, as 58A between both Montecuccoliplatz stops)."""
    found = {}
    for d in data["directions"].values():
        for s in d["stops"]:
            p = Point(metres([(s["lon"], s["lat"])])[0])
            k = min(range(len(pieces)), key=lambda i: pieces[i][0].distance(p))
            found.setdefault((s["name"], k), []).append(pieces[k][0].project(p))
    result = []
    for (name, k), positions in found.items():
        groups = []
        for pos in sorted(positions):
            if groups and ((k == 0 and (merge is None or pos - groups[-1][-1] <= merge))
                           or pos - groups[-1][-1] <= 15):
                groups[-1].append(pos)
            else:
                groups.append([pos])
        result += [(name, moved_point(pieces[k], sum(g) / len(g))) for g in groups]
    return result


def crossing_stops(trams):
    """Stops where enough lines meet and their routes split or cross.

    Lines that only run along the same track don't count: a stop then has just
    two neighbouring stops, however many lines there are.
    """
    lines_at, next_to = {}, {}
    for n, data in trams.items():
        for d in data["directions"].values():
            names = [s["name"] for s in d["stops"]]
            names = [s for i, s in enumerate(names) if i == 0 or s != names[i - 1]]
            for i, s in enumerate(names):
                lines_at.setdefault(s, set()).add(n)
                next_to.setdefault(s, set()).update(names[max(i - 1, 0):i] + names[i + 1:i + 2])
    return [s for s in lines_at if len(lines_at[s]) >= TRAM_NAME_LINES and len(next_to[s]) >= 3]


def bus_s_top(q, s_real, bus_real, s_level, rails, roads, bus_ways=None):
    """Which is on top where a bus crosses the S-Bahn at q (real routes): ("S" or "bus", why),
    or (None, "unclear"). A bridge only counts if it crosses the other one there.
    bus_ways: the bus routes' own OSM ways, where buses come from OSM (Graz). Their bridges and
    tunnels count like main roads', and a way that shares a point with the railway there is a level
    crossing, where the S-Bahn is drawn on top (user, 2026-12-20)."""
    around = q.buffer(30)
    for g, tags in rails.near(q, 30):
        if track_level(tags) > 0 and g.intersection(around).intersects(bus_real):
            return "S", "railway bridge"
    for g, tags in roads.near(q, 15) + (bus_ways.near(q, 15) if bus_ways else []):
        if g.intersection(around).intersects(s_real.buffer(15)):
            if track_level(tags) > 0:
                return "bus", "road bridge"
            if track_level(tags) < 0:
                return "S", "road tunnel"
    if bus_ways:
        rail_points = {c for g, _ in rails.near(q, 30) for c in g.coords}
        if any(c in rail_points for g, _ in bus_ways.near(q, 30) for c in g.coords):
            return "S", "level crossing"
    if s_level < 0:
        return "bus", "S-Bahn in a tunnel"
    if any(tags.get("cutting") not in (None, "no") for _, tags in rails.near(q, 20)):
        return "bus", "railway in a cutting"
    if s_level > 0:
        return "S", "S-Bahn track higher"
    return None, "unclear"
