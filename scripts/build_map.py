#!/usr/bin/env python3
"""Draw one or more U-Bahn lines on an OSM background clipped to the city limits.

Usage (from the project folder):
  python3 -I scripts/build_map.py U4 assets/osm/<YYYY-MM-DD>
  python3 -I scripts/build_map.py U4,U6 assets/osm/<YYYY-MM-DD> stripes|parallel

The parallel map of all five lines is written to output/ubahn-wien.svg. Any
other map is a test and goes to work/, named after its lines.

Needs work/lines/<line>.json from extract_line.py. The last argument says how
to draw stretches where two lines run together.
Use parallel for the U-Bahn, whose lines run on separate tracks there. Stretches
with three or more lines are not supported. Later lines are drawn on top,
except at the stations in ON_TOP.
"""
import json
import math
import sys
from html import escape
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import ImageFont
from pyproj import Transformer
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import linemerge, polygonize, substring, unary_union

PX_PER_M = 0.13          # 130 px per km; the Stuttgart map has roughly 125
MARGIN = 60              # px around the city
STEP = 10                # m between samples of the line
SMOOTH = 30              # m, sigma of the smoothing along the line
TUNNEL_MATCH = 40        # m, how close an OSM track must be
MIN_RUN = 100            # m, shorter tunnel or open sections are absorbed
LABEL_GAPS = (5, 10, 16)  # px from the marker, tried in this order
OTHER_CLEAR = 12         # px, a label closer than this to another station is misleading
OTHER_COST = 15          # px² of overlap that each px too close counts as
FONT = "Ubuntu Sans"
FONT_FILE = "assets/fonts/UbuntuSans[wdth,wght].ttf"
LINE_W, CASING_W = 9, 12
CASING = {"U1": "#5a0006", "U2": "#42243f", "U3": "#5c3000", "U4": "#1d3d26", "U6": "#3b2813"}
SHARED_DIST = 25         # m, lines closer than this count as running together ...
SHARED_MIN = 200         # m, ... if it goes on for at least this long
SHARED_FADE = 250        # m, over which lines return to their own route
PARALLEL_GAP = 10.5      # px between the middles of parallel lines
# Exceptions at single stations, decided by the user.
# Lines that run beside each other there, although further apart than SHARED_DIST:
BESIDE = [("U2", "U4", "Karlsplatz")]
BESIDE_DIST, BESIDE_MIN = 90, 100  # m, used there instead of SHARED_DIST and SHARED_MIN
# (upper line, lower line, station), where the order of the lines is the other way round:
ON_TOP = [("U1", "U2", "Praterstern")]
# Labels that always go to the left of their station; the others make room for them:
LABEL_LEFT = {"Museumsquartier", "Burggasse-Stadthalle"}
DASH = 9                 # px, length of each stripe
BASE, OUTSIDE, GREEN, WATER = "#f2efe9", "#fafafa", "#d5e5cc", "#a9c8d6"
ROADS = [("secondary", 2.2), ("primary", 3.2), ("trunk", 4.2), ("motorway", 4.2)]

TO_M = Transformer.from_crs(4326, 31256, always_xy=True)


def metres(points):
    return [TO_M.transform(x, y) for x, y in points]


def load(osm, name):
    return json.loads((osm / f"{name}.json").read_text())["elements"]


def way(element):
    # Overpass uses null for points outside the query area.
    return metres((p["lon"], p["lat"]) for p in element.get("geometry") or [] if p)


def area(element):
    if element["type"] == "way":
        pts = way(element)
        return Polygon(pts).buffer(0) if len(pts) >= 4 and pts[0] == pts[-1] else Polygon()
    rings = {"outer": [], "inner": []}
    for m in element.get("members", []):
        if m["type"] == "way":
            pts = way(m)
            if len(pts) >= 2:
                rings["inner" if m.get("role") == "inner" else "outer"].append(LineString(pts))
    outer, inner = (unary_union(list(polygonize(unary_union(rings[k])))) if rings[k] else Polygon()
                    for k in ("outer", "inner"))
    return outer.difference(inner)


def background_area(osm, name, city, min_area, tolerance):
    merged = unary_union([a for a in map(area, load(osm, name)) if not a.is_empty])
    merged = merged.intersection(city)
    parts = [p for p in getattr(merged, "geoms", [merged]) if p.geom_type == "Polygon" and p.area >= min_area]
    return unary_union(parts).simplify(tolerance)


def smooth(pts):
    r = round(3 * SMOOTH / STEP)
    out = []
    for i in range(len(pts)):
        k = min(r, i, len(pts) - 1 - i)  # symmetric window, so ends don't move
        w = [math.exp(-0.5 * (j * STEP / SMOOTH) ** 2) for j in range(-k, k + 1)]
        out.append(tuple(sum(a * pts[i + j][c] for a, j in zip(w, range(-k, k + 1))) / sum(w) for c in (0, 1)))
    return LineString(out)


def cumulative(line):
    xy = np.array(line.coords)
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])


def left_normal(line, s):
    a, b = line.interpolate(max(s - STEP, 0)), line.interpolate(min(s + STEP, line.length))
    d = math.hypot(b.x - a.x, b.y - a.y)
    return np.array([-(b.y - a.y) / d, (b.x - a.x) / d])


def shared_runs(a, b, max_dist=SHARED_DIST, min_length=SHARED_MIN):
    """Stretches (start, end) along a that run close to b."""
    runs, start = [], None
    n = int(a.length // STEP)
    for i in range(n + 2):
        near = i <= n and a.interpolate(i * STEP).distance(b) <= max_dist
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
    half = PARALLEL_GAP / 2 / PX_PER_M if mode == "parallel" else 0
    cum = {k: cumulative(g) for k, g in lines.items()}
    move = {k: np.zeros((len(g.coords), 2)) for k, g in lines.items()}
    found = []
    for na, nb in combinations(lines, 2):
        a, b = lines[na], lines[nb]
        runs = shared_runs(a, b)
        for pair, point in beside:
            if pair == {na, nb}:
                runs += [r for r in shared_runs(a, b, BESIDE_DIST, BESIDE_MIN)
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
    for i in range(n):
        p = line.interpolate((i + 0.5) / n, normalized=True)
        dist, tunnel = min((g.distance(p), t) for g, t in tracks)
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


def font(size, bold):
    f = ImageFont.truetype(FONT_FILE, size * 10)  # 10x for accurate widths
    f.set_variation_by_name("Bold" if bold else "Regular")
    return f


def split_name(name):
    name = name.replace("straße", "str.").replace("Straße", "Str.")
    if len(name) <= 13:
        return [name]
    cuts = [i + 1 for i, c in enumerate(name) if c == "-"] or [i + 1 for i, c in enumerate(name) if c == " "]
    if not cuts:
        return [name]
    cut = min(cuts, key=lambda c: abs(c - len(name) / 2))
    return [name[:cut].strip(), name[cut:].strip()]


def place_label(marker, lines, size, bold, route, taken, frame, others, left_only=False):
    """Try eight positions around the marker, then the same ones further away.

    Besides overlaps, being close to another station's marker (others) counts
    against a position, because the label would seem to belong there.
    Returns (cost, overlap, anchor, x, top, box).
    """
    f = font(size, bold)
    w = max(f.getlength(s) for s in lines) / 10 + 4
    h = len(lines) * size * 1.1
    mx0, my0, mx1, my1 = marker.bounds
    x, y, hw, hh = (mx0 + mx1) / 2, (my0 + my1) / 2, (mx1 - mx0) / 2, (my1 - my0) / 2
    best = None
    for gap in LABEL_GAPS:
        g, v, c, d = hw + gap, hh + gap, (hw + gap) * 0.75, (hh + gap) * 0.75
        options = [("start", x + g, y - h / 2), ("end", x - g, y - h / 2),
                   ("start", x + c, y - d - h), ("start", x + c, y + d),
                   ("end", x - c, y - d - h), ("end", x - c, y + d),
                   ("middle", x, y - v - h), ("middle", x, y + v)]
        for anchor, ax, top in options[1:2] if left_only else options:
            left = {"start": ax, "end": ax - w, "middle": ax - w / 2}[anchor]
            b = box(left, top, left + w, top + h)
            overlap = b.intersection(route).area + sum(b.intersection(o).area for o in taken) + b.difference(frame).area
            cost = overlap + OTHER_COST * sum(max(0, OTHER_CLEAR - b.distance(o)) for o in others)
            if best is None or cost < best[0] - 0.01:
                best = (cost, overlap, anchor, ax, top, b)
        if best[0] <= 0.01:
            break
    return best


def main():
    names, osm = sys.argv[1].split(","), Path(sys.argv[2])
    mode = sys.argv[3] if len(sys.argv) > 3 else None
    if len(names) > 1 and mode not in ("stripes", "parallel"):
        sys.exit("Several lines need a last argument: stripes or parallel")
    data = {n: json.loads(Path(f"work/lines/{n}.json").read_text()) for n in names}
    color = {n: data[n]["color"] for n in names}
    tint = {n: "#" + "".join(f"{round(int(c[i:i + 2], 16) * .5 + 255 * .5):02x}" for i in (1, 3, 5))
            for n, c in color.items()}

    city = area(load(osm, "boundary")[0])
    if city.is_empty:
        sys.exit("The city boundary is not closed")
    x0, y0, x1, y1 = city.bounds
    width, height = (round((b - a) * PX_PER_M + 2 * MARGIN) for a, b in ((x0, x1), (y0, y1)))

    def px(p):
        return (p[0] - x0) * PX_PER_M + MARGIN, (y1 - p[1]) * PX_PER_M + MARGIN

    def path(geom):
        out = []
        for g in getattr(geom, "geoms", [geom]):
            if g.is_empty:
                continue
            rings = [g.exterior, *g.interiors] if g.geom_type == "Polygon" else [g]
            for r in rings:
                pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in map(px, r.coords))
                out.append("M" + pts + ("Z" if g.geom_type == "Polygon" else ""))
        return "".join(out)

    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" font-family="\'{FONT}\', Ubuntu, sans-serif">',
           f'<rect width="100%" height="100%" fill="{OUTSIDE}"/>',
           '<g id="background" fill-rule="evenodd" stroke-linejoin="round" stroke-linecap="round">',
           f'<path d="{path(city.simplify(5))}" fill="{BASE}"/>']
    svg.append(f'<path d="{path(background_area(osm, "green", city, 20000, 8))}" fill="{GREEN}"/>')
    svg.append(f'<path d="{path(background_area(osm, "water", city, 5000, 5))}" fill="{WATER}"/>')
    by_class = {}
    for e in load(osm, "roads"):
        if len(way(e)) >= 2 and e["tags"].get("tunnel") != "yes":
            by_class.setdefault(e["tags"]["highway"], []).append(LineString(way(e)))
    drawn = []
    for cls, w in ROADS:
        merged = unary_union(by_class.get(cls, [])).intersection(city)
        parts = [g for g in getattr(merged, "geoms", [merged]) if g.geom_type == "LineString"]
        drawn.append((path(linemerge(MultiLineString(parts)).simplify(5)), w))
    for d, w in drawn:
        svg.append(f'<path d="{d}" fill="none" stroke="#d9d4cc" stroke-width="{w + 1:.1f}"/>')
    for d, w in drawn:
        svg.append(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="{w}"/>')
    svg.append(f'<path d="{path(city.simplify(5))}" fill="none" stroke="#b48ad0" stroke-width="2.5"/></g>')

    # Tunnels and stations are matched to the real routes, then moved along
    # with the lines where those are shifted.
    real, report = {}, []
    for n in names:
        real[n], shift = centreline(data[n])
        report.append(f"{n}: {real[n].length:.0f} m, smoothing moved it by up to {shift:.1f} m")
    beside = []
    for na, nb, stop in BESIDE if mode == "parallel" else []:
        if na in real and nb in real:
            pos = next(pos for pos, s, _ in stations(data[na], real[na]) if s == stop)
            beside.append(({na, nb}, real[na].interpolate(pos)))
    lines, convert, shared = join_shared(real, mode, beside)
    tunnels, stops = {}, {}
    for n in names:
        runs, unmatched = tunnel_runs(osm, n, real[n])
        tunnels[n] = [(convert(n, a), convert(n, b)) for a, b, tunnel in runs if tunnel]
        found = stations(data[n], real[n])
        stops[n] = [(convert(n, pos), stop) for pos, stop, _ in found]
        report += [f"{n}: {len(found)} stations, up to {max(s[2] for s in found):.1f} m from the line; "
                   f"{unmatched:.0f} m without an OSM track",
                   "  " + " – ".join(s[1] for s in found),
                   f"  tunnels: {[(round(a), round(b)) for a, b in tunnels[n]]}"]

    def stroke(n, a, b, cap, inset=0):
        # inset (m) makes the outline shorter than the colour, which hides the seam
        # where a piece is drawn again on top of its own line.
        line = lines[n]
        part = path(substring(line, a, b))
        outline = path(substring(line, a + inset, b - inset))
        svg.append(f'<path d="{outline}" stroke="{CASING[n]}" stroke-width="{CASING_W}" stroke-linecap="{cap}"/>')
        svg.append(f'<path d="{part}" stroke="{color[n]}" stroke-width="{LINE_W}" stroke-linecap="{cap}"/>')
        for c, d in tunnels[n]:
            if min(b, d) > max(a, c):
                svg.append(f'<path d="{path(substring(line, max(a, c), min(b, d)))}" '
                           f'stroke="{tint[n]}" stroke-width="{LINE_W}"/>')

    def on_top(upper, lower, stop):
        """The piece of upper to draw again, around its crossing with lower near the station."""
        line, other = lines[upper], lines[lower]
        station = line.interpolate(next(pos for pos, s in stops[upper] if s == stop))
        crossings = line.intersection(other)
        points = [g.centroid for g in getattr(crossings, "geoms", [crossings]) if not g.is_empty]
        crossing = min(points, key=station.distance, default=None)
        if crossing is None or crossing.distance(station) > 300:
            sys.exit(f"{upper} and {lower} don't cross near {stop}")
        a = b = line.project(crossing)
        clear = (CASING_W + 1) / PX_PER_M
        while a > 0 and line.interpolate(a).distance(other) < clear:
            a -= STEP
        while b < line.length and line.interpolate(b).distance(other) < clear:
            b += STEP
        return max(a, 0), min(b, line.length)

    redrawn = []
    for n in names:
        line = lines[n]
        # With stripes, later lines appear as dashes on top of the earlier line.
        gaps = sorted(r[n] for r in shared if n in r and n != next(iter(r))) if mode == "stripes" else []
        edges = [0, *(v for g in gaps for v in g), line.length]
        svg.append(f'<g id="{n}" fill="none" stroke-linejoin="round">')
        for a, b in zip(edges[::2], edges[1::2]):
            stroke(n, a, b, "butt" if gaps else "round")
        for a, b in gaps:
            count = 2 * max(1, round((b - a) * PX_PER_M / DASH / 2)) + 1
            dash = (b - a) / count
            for j in range(1, count, 2):
                s, e = a + j * dash, a + (j + 1) * dash
                shade = tint[n] if any(c <= (s + e) / 2 <= d for c, d in tunnels[n]) else color[n]
                svg.append(f'<path d="{path(substring(line, s, e))}" stroke="{shade}" stroke-width="{LINE_W}"/>')
        svg.append("</g>")
        for upper, lower, stop in ON_TOP:
            if lower == n and upper in names[:names.index(n)]:
                a, b = on_top(upper, lower, stop)
                redrawn.append(f"{upper} over {lower} at {stop}: {round(a)}-{round(b)} m")
                svg.append(f'<g id="{upper}-{stop}" fill="none" stroke-linejoin="round">')
                stroke(upper, a, b, "butt", inset=2 / PX_PER_M)
                svg.append("</g>")

    # One marker per station name. Lines that stop at different points there
    # share a long marker.
    places = {}
    for n in names:
        for i, (pos, stop) in enumerate(stops[n]):
            place = places.setdefault(stop, {"points": [], "lines": [], "ends": []})
            place["points"].append(px(lines[n].interpolate(pos).coords[0]))
            place["lines"].append(n)
            if i in (0, len(stops[n]) - 1):
                place["ends"].append(n)
    for place in places.values():
        place["r"] = r = 8.5 if place["ends"] else 4.8
        pts = place["points"]
        if len(pts) > 1 and max(math.dist(p, q) for p, q in combinations(pts, 2)) < 3:
            pts = place["points"] = [tuple(np.mean(pts, axis=0))]
        if len(pts) > 2:
            ends = max(combinations(pts, 2), key=lambda pair: math.dist(*pair))
            if all(LineString(ends).distance(Point(q)) < r for q in pts):
                pts = place["points"] = list(ends)
        place["marker"] = (LineString(pts) if len(pts) > 1 else Point(pts[0])).buffer(r)

    route = unary_union([LineString([px(q) for q in g.coords]).buffer(CASING_W / 2 + 1) for g in lines.values()])
    frame = box(0, 0, width, height)
    taken = [place["marker"].buffer(2) for place in places.values()]
    dots, labels, problems, close = [], [], [], []

    def free(b):
        return b.intersection(route).area + sum(b.intersection(o).area for o in taken) <= 0.01

    def place_one(stop):
        place = places[stop]
        others = [v["marker"] for s, v in places.items() if s != stop]
        placed = [v["label"][-1] for s, v in places.items() if s != stop and "label" in v]
        return place_label(place["marker"], split_name(stop), 25 if place["ends"] else 17, bool(place["ends"]),
                           route, taken + placed, frame, others, stop in LABEL_LEFT)

    # Termini and their badges first, then LABEL_LEFT, then stations with several lines.
    order = sorted(places, key=lambda s: (not places[s]["ends"], s not in LABEL_LEFT, -len(places[s]["lines"])))
    for stop in order:
        place = places[stop]
        place["label"] = place_one(stop)
        b = place["label"][-1]
        for j, n in enumerate(place["ends"]):
            bx = b.centroid.x - 22 + 50 * j
            options = [(by, box(bx, by, bx + 44, by + 30)) for by in (b.bounds[1] - 34, b.bounds[3] + 4)]
            by, badge = next((o for o in options if free(o[1]) and not o[1].intersects(b)), options[0])
            if not free(badge):
                problems.append(f"badge {n} at {stop}")
            taken.append(badge)
            labels.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="44" height="30" fill="{color[n]}" stroke="none"/>'
                          f'<text x="{bx + 22:.1f}" y="{by + 22.5:.1f}" font-size="22" font-weight="700" '
                          f'text-anchor="middle" fill="#fff" stroke="none">{n}</text>')

    # Then let each label (except at termini, because of the badges) move to a
    # better position now that all the others are known.
    for _ in range(10):
        moved = False
        for stop in order:
            if places[stop]["ends"]:
                continue
            new = place_one(stop)
            old_box = places[stop]["label"][-1]
            others = [v["marker"] for s, v in places.items() if s != stop]
            placed = [v["label"][-1] for s, v in places.items() if s != stop]
            old_cost = (old_box.intersection(route).area + old_box.difference(frame).area
                        + sum(old_box.intersection(o).area for o in taken + placed)
                        + OTHER_COST * sum(max(0, OTHER_CLEAR - old_box.distance(o)) for o in others))
            if new[0] < old_cost - 0.01:
                places[stop]["label"] = new
                moved = True
        if not moved:
            break

    for stop in order:
        place = places[stop]
        end, r, pts = bool(place["ends"]), place["r"], place["points"]
        size, outline = (25, 3) if end else (17, 2)
        _, _, anchor, ax, top, b = place["label"]
        placed = [v["label"][-1] for s, v in places.items() if s != stop]
        overlap = (b.intersection(route).area + b.difference(frame).area
                   + sum(b.intersection(o).area for o in taken + placed))
        if overlap > 0.01:
            problems.append(f"{stop} ({overlap:.0f} px²)")
        for s, v in places.items():
            if s != stop and b.distance(v["marker"]) < OTHER_CLEAR:
                close.append(f"{stop}: {b.distance(v['marker']):.1f} px from {s} "
                             f"({b.distance(place['marker']):.1f} px from its own)")
        spans = "".join(f'<tspan x="{ax:.1f}" y="{top + size * (0.86 + 1.1 * k):.1f}">{escape(s)}</tspan>'
                        for k, s in enumerate(split_name(stop)))
        labels.append(f'<text font-size="{size}" font-weight="{700 if end else 400}" '
                      f'text-anchor="{anchor}">{spans}</text>')
        if len(pts) == 1:
            dots.append(f'<circle cx="{pts[0][0]:.1f}" cy="{pts[0][1]:.1f}" r="{r}" stroke-width="{outline}"/>')
        else:
            d = "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
            for stroke, w in (("#000", 2 * r + outline), ("#fff", 2 * r - outline)):
                dots.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{w:.1f}" '
                            'stroke-linecap="round" stroke-linejoin="round"/>')
    svg.append('<g id="stations" fill="#fff" stroke="#000">' + "".join(dots) + "</g>")
    svg.append('<g id="labels" fill="#000" stroke="#fff" stroke-width="3.5" stroke-linejoin="round" '
               'paint-order="stroke">' + "".join(labels) + "</g>")

    listed = sorted(names)  # names itself is in drawing order
    title = f"U-Bahn-Linie {names[0]}" if len(names) == 1 else \
        "U-Bahn-Linien " + ", ".join(listed[:-1]) + " und " + listed[-1]
    title_size = min(36, 36 * 560 / (font(36, False).getlength(title) / 10))
    rows = [([color[n]], [CASING[n]], f"{n}  {stops[n][0][1]} – {stops[n][-1][1]}") for n in listed]
    rows.append(([tint[n] for n in listed], [CASING[n] for n in listed], "im Tunnel"))
    svg.append(f'<g id="legend"><rect x="50" y="50" width="640" height="{230 + 50 * len(rows)}" rx="24" fill="#fff"/>'
               '<text x="370" y="150" font-size="90" font-weight="700" text-anchor="middle">Wien</text>'
               f'<text x="370" y="205" font-size="{title_size:.3g}" text-anchor="middle">{title}</text>'
               '<path d="M90 232H650" stroke="#000" stroke-width="1.5"/>')
    for k, (fills, casings, text) in enumerate(rows):
        yy, w = 280 + 50 * k, 70 / len(fills)
        for j, (fill, casing) in enumerate(zip(fills, casings)):
            svg.append(f'<path d="M{95 + j * w:.1f} {yy}h{w:.1f}" stroke="{casing}" stroke-width="{CASING_W}"/>'
                       f'<path d="M{95 + j * w:.1f} {yy}h{w:.1f}" stroke="{fill}" stroke-width="{LINE_W}"/>')
        svg.append(f'<text x="185" y="{yy + 9}" font-size="26">{escape(text)}</text>')
    svg.append("</g>")
    km = 1000 * PX_PER_M
    sx, sy = width - 60 - 5 * km, height - 70
    svg.append('<g id="scale" font-size="24" font-weight="700" text-anchor="middle">')
    for k in range(5):
        svg.append(f'<rect x="{sx + k * km:.1f}" y="{sy}" width="{km:.1f}" height="12" '
                   f'fill="{"#000" if k % 2 == 0 else "#fff"}" stroke="#000"/>')
    svg.append(f'<text x="{sx:.1f}" y="{sy - 10}">0</text><text x="{sx + 2.5 * km:.1f}" y="{sy - 10}">Kilometer</text>'
               f'<text x="{sx + 5 * km:.1f}" y="{sy - 10}">5</text></g>')
    svg.append(f'<text id="credits" x="50" y="{height - 25}" font-size="20" fill="#333">'
               'Hintergrund und Tunnel: © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright · '
               'Linien und Stationen: Datenquelle: Stadt Wien - https://data.wien.gv.at '
               '(Wiener Linien – Fahrplandaten GTFS Wien), bearbeitet, '
               'CC BY 4.0, https://creativecommons.org/licenses/by/4.0/deed.de</text></svg>')

    if listed == sorted(CASING) and mode == "parallel":
        out = Path("output/ubahn-wien.svg")
    else:
        suffix = f"-{mode}" if len(names) > 1 else ""
        out = Path("work") / ("-".join(listed).lower() + suffix + ".svg")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(svg))
    print(f"{out}: {width} x {height} px, {out.stat().st_size / 1e6:.1f} MB")
    print("\n".join(report))
    print("shared:", [{k: (round(s), round(e)) for k, (s, e) in r.items()} for r in shared] or "none")
    print("drawn again on top:", redrawn or "none")
    print("several lines:", {s: v["lines"] for s, v in places.items() if len(v["lines"]) > 1} or "none")
    print("overlaps:", problems or "none")
    print("labels close to another station:", close or "none")


if __name__ == "__main__":
    main()
