#!/usr/bin/env python3
"""Draw a walking sheet: A4, the walk with its height profile, on a background with contour lines.

    python3 -I scripts/build_sheet.py 2        # output/firenze-2-a4.svg
    python3 -I scripts/build_sheet.py 1 west   # one page of a sheet that has two: output/firenze-1-west-a4.svg

What's on it comes from assets/walks/<sheet>.json; the walk itself from route_walk.py. All sizes are in mm on paper."""
import json
import math
import sys
from html import escape
from pathlib import Path

import numpy as np
from PIL import ImageFont
from scipy.ndimage import gaussian_filter
from shapely import STRtree, affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import linemerge, polygonize, substring, unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
from route_walk import ROOT, public, walk  # noqa: E402
from transit.osm import area, load, way  # noqa: E402
from transit.settings import FONT, FONT_FILE, TO_M  # noqa: E402

PAGE_W, PAGE_H = 210, 297
MAP = box(8, 8, 202, 252)            # the map's frame on the page
PROFILE = box(8, 255, 202, 283)      # the strip with the heights
WALK, BUS, TRAM, WATER = "#7a2f9e", "#2a52be", "#C00808", "#a9c8d6"
RAIL, FUNICULAR = "#333", "#e07800"
CONTOUR, CONTOUR_50 = "#d3b48c", "#b88a55"
LAND = {"forest": "#cfe3c4", "orchard": "#e4ecd3", "vineyard": "#e4ecd3", "meadow": "#e6efd9", "grass": "#dcebd0", "farmland": "#f3f0dd",
        "cemetery": "#d9e4d0", "residential": "#ebe7e1", "commercial": "#ebe7e1", "retail": "#ebe7e1", "industrial": "#e9e2e2",
        "railway": "#e4e1de"}
STREETS = [("path", .22), ("small", .55), ("tertiary", .85), ("main", 1.15)]  # width of the white line
CLASS = {**dict.fromkeys(("primary", "secondary", "primary_link", "secondary_link"), "main"), "tertiary": "tertiary",
         **dict.fromkeys(("residential", "unclassified", "living_street", "pedestrian", "tertiary_link"), "small")}
NAME, SMALL, STREET = 3.0, 2.5, 2.0  # font sizes; 1 mm is 2.83 pt
NEAR = 150                           # m, fountains and toilets this close to the walk


def width(text, size, bold=False):
    f = ImageFont.truetype(str(ROOT / FONT_FILE), 100)
    f.set_variation_by_name("Bold" if bold else "Regular")
    return f.getlength(text) * size / 100


def contour(z, x, y, level):
    """The lines at one height through a grid (marching squares). z[i, j] is the height at (x[j], y[i])."""
    a = z >= level
    kind = a[:-1, :-1] * 1 + a[:-1, 1:] * 2 + a[1:, 1:] * 4 + a[1:, :-1] * 8
    ends = {1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)], 5: [(3, 0), (1, 2)], 6: [(0, 2)], 7: [(3, 2)],
            8: [(2, 3)], 9: [(0, 2)], 10: [(0, 1), (2, 3)], 11: [(1, 2)], 12: [(1, 3)], 13: [(0, 1)], 14: [(0, 3)]}

    def cut(i, j, side):
        (i0, j0), (i1, j1) = {0: ((i, j), (i, j + 1)), 1: ((i, j + 1), (i + 1, j + 1)),
                              2: ((i + 1, j), (i + 1, j + 1)), 3: ((i, j), (i + 1, j))}[side]
        t = (level - z[i0, j0]) / (z[i1, j1] - z[i0, j0])
        return round(x[j0] + t * (x[j1] - x[j0]), 3), round(y[i0] + t * (y[i1] - y[i0]), 3)
    segments = []
    for i, j in zip(*np.nonzero((kind > 0) & (kind < 15))):
        for s, e in ends[int(kind[i, j])]:
            p, q = cut(i, j, s), cut(i, j, e)
            if p != q:
                segments.append((p, q))
    merged = linemerge(segments) if segments else MultiLineString()
    return list(getattr(merged, "geoms", [merged]))


def sea(coast, frame):
    """The sea inside a frame. The coastline runs with the water on its right; frame and lines in m, north up."""
    lines = [LineString(c) for c in coast]
    faces = list(polygonize(unary_union([frame.exterior, *(g.intersection(frame) for g in lines)])))
    wet, tree = [0] * len(faces), STRtree(faces)
    for c in coast:  # each piece says what's on its right and on its left; on narrow quays some are wrong, so the longer side wins
        for (x0, y0), (x1, y1) in zip(c, c[1:]):
            d = math.hypot(x1 - x0, y1 - y0)
            for side in (.3, -.3) if d else ():
                p = Point((x0 + x1) / 2 + (y1 - y0) / d * side, (y0 + y1) / 2 - (x1 - x0) / d * side)
                for i in tree.query(p, predicate="within"):
                    wet[i] += d if side > 0 else -d
    return unary_union([f for f, v in zip(faces, wet) if v > 0])


def path(geom, close=False):
    out = []
    for g in getattr(geom, "geoms", [geom]):
        if g.is_empty or g.geom_type not in ("Polygon", "LineString"):
            continue
        for r in [g.exterior, *g.interiors] if g.geom_type == "Polygon" else [g]:
            out.append("M" + " ".join(f"{a:.2f},{b:.2f}" for a, b in r.coords) + ("Z" if g.geom_type == "Polygon" else ""))
    return "".join(out)


def text(x, y, s, size, fill="#000", anchor="start", weight=400, halo=True, extra=""):
    h = f'stroke="#fff" stroke-width="{size * .28:.2f}" stroke-linejoin="round" paint-order="stroke" stroke-opacity=".85" ' if halo else ""
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" '
            f'{h}{extra}>{escape(s)}</text>')


def eye(x, y, r=1.75):
    """The icon for a place with a view."""
    return (f'<g transform="translate({x:.2f},{y:.2f}) scale({r / 1.75:.3f})"><circle r="1.75" fill="{WALK}" stroke="#fff" stroke-width=".3"/>'
            '<path d="M-1.25 0Q0 -1.35 1.25 0Q0 1.35 -1.25 0Z" fill="#fff"/><circle r=".45" fill="' + WALK + '"/></g>')


def drop(x, y, r=1):
    """The icon for a drinking fountain."""
    return (f'<path transform="translate({x:.2f},{y:.2f}) scale({r})" d="M0 -1.5C.55 -.65 1.05 -.1 1.05 .5A1.05 1.05 0 0 1 -1.05 .5C-1.05 -.1 -.55 -.65 0 -1.5Z" '
            'fill="#1976c5" stroke="#fff" stroke-width=".25"/>')


def toilet(x, y):
    return (f'<rect x="{x - 1.7:.2f}" y="{y - 1.1:.2f}" width="3.4" height="2.2" rx=".4" fill="#555" stroke="#fff" stroke-width=".25"/>'
            + text(x, y + .6, "WC", 1.7, "#fff", "middle", 700, False))


def number(x, y, n, r=1.9):
    return (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="#fff" stroke="{WALK}" stroke-width=".55"/>'
            + text(x, y + .85, str(n), 2.4, "#000", "middle", 700, False))


class Labels:
    """Finds a free place for each name: taken holds what names must not cover, with a weight."""
    def __init__(self, frame):
        self.frame, self.taken, self.problems = frame, [], []

    def add(self, geom, weight=10):
        self.taken.append((geom, weight))

    def cost(self, b):
        c = 1000 * b.difference(self.frame).area
        for g, w in self.taken:
            if g.intersects(b):
                c += w * b.intersection(g).area
        return c

    def place(self, x, y, s, size, gap, bold=False):
        """Around a point. Returns (x, y of the baseline, anchor)."""
        w, h, best = width(s, size, bold), size * .95, None
        for far in (0, .8, 1.8, 3.2):
            g = gap + far
            for k, (cx, cy) in enumerate(((g, -h / 2), (-g - w, -h / 2), (-w / 2, -g - h), (-w / 2, g), (g * .7, -g * .7 - h),
                                          (g * .7, g * .7), (-g * .7 - w, -g * .7 - h), (-g * .7 - w, g * .7))):
                b = box(x + cx, y + cy, x + cx + w, y + cy + h)
                c = self.cost(b.buffer(.25)) + k * .05 + far
                if best is None or c < best[0]:
                    best = c, b
        c, b = best
        if c > 8:
            self.problems.append((s, round(c, 1)))
        self.add(b)
        return b.bounds[0], b.bounds[3] - h * .22


def lines_of(osm, layer, refs):
    """The ways that the lines' relations run on: way id -> (line in m, set of line names)."""
    el = load(osm, layer)
    ways = {e["id"]: e for e in el if e["type"] == "way"}
    out = {}
    for r in el:
        if r["type"] == "relation" and (n := r["tags"]["ref"].split()[0]) in refs:
            for m in r["members"]:
                if m["type"] == "way" and m["ref"] in ways and m["role"] in ("", "forward", "backward") \
                        and ways[m["ref"]].get("tags", {}).get("public_transport") is None:
                    out.setdefault(m["ref"], (LineString(way(ways[m["ref"]])), set()))[1].add(n)
    return out


def stops_of(osm, layer, refs):
    """The lines' stops: name -> its places in m."""
    el = load(osm, layer)
    nodes = {e["id"]: e for e in el if e["type"] == "node"}
    out = {}
    for r in el:
        if r["type"] == "relation" and r["tags"]["ref"].split()[0] in refs:
            for m in r["members"]:
                e = nodes.get(m["ref"]) if m["type"] == "node" else None
                if e and m["role"].startswith("stop") and e.get("tags", {}).get("name"):
                    out.setdefault(e["tags"]["name"], {})[e["id"]] = TO_M.transform(e["lon"], e["lat"])
    return {k: list(v.values()) for k, v in out.items()}


def turn_page():
    """Landscape instead of portrait."""
    global PAGE_W, PAGE_H, MAP, PROFILE
    PAGE_W, PAGE_H, MAP, PROFILE = 297, 210, box(8, 8, 289, 165), box(8, 168, 289, 196)


def draw(sheet, page=None):
    w = walk(sheet)
    data, osm = w["data"], w["osm"]
    if page:  # a page has its own middle, legend corner and words for the legend
        data = w["data"] = data | next(p for p in data["pages"] if p["file"] == page)
    if data.get("landscape"):
        turn_page()
    k = 1000 / data["scale"]  # mm per m
    cx, cy = TO_M.transform(*data["centre"])
    mx, my = MAP.centroid.x, MAP.centroid.y

    def px(p):
        return mx + (p[0] - cx) * k, my - (p[1] - cy) * k

    def onto(g):
        """A geometry in m, on the page."""
        return affinity.affine_transform(g, [k, 0, 0, -k, mx - cx * k, my + cy * k])

    def clip(g):
        return g.intersection(MAP)
    labels, svg = Labels(MAP.buffer(-.8)), []
    svg += [f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_W}mm" height="{PAGE_H}mm" viewBox="0 0 {PAGE_W} {PAGE_H}" '
            f'font-family="\'{FONT}\', Ubuntu, sans-serif">', '<rect width="100%" height="100%" fill="#fff"/>',
            f'<clipPath id="frame"><path d="{path(MAP)}"/></clipPath><g clip-path="url(#frame)"><path d="{path(MAP)}" fill="#f5f2ec"/>', '<g id="background" fill-rule="evenodd" stroke-linejoin="round" stroke-linecap="round">']

    # The ground
    kinds = {}
    for e in load(osm, "landuse"):
        kinds.setdefault(LAND[e["tags"]["landuse"]], []).append(onto(area(e)))
    for e in load(osm, "green"):
        t = e["tags"]
        kinds.setdefault("#cfe3c4" if t.get("natural") else "#d8eacb", []).append(onto(area(e)))
    towns = [LAND[x] for x in ("residential", "industrial", "railway")]
    for colour in sorted(kinds, key=lambda c: (c not in towns, c == "#d8eacb", c)):
        svg.append(f'<path d="{path(clip(unary_union([g for g in kinds[colour] if not g.is_empty])).simplify(.05))}" fill="{colour}"/>')
    water = clip(unary_union([onto(area(e)) for e in load(osm, "water") if e["tags"].get("natural") == "water"]))
    if data.get("coast"):
        around = box(cx - 150 / k, cy - 150 / k, cx + 150 / k, cy + 150 / k).intersection(box(*(
            v for lon, lat in data["coast"] for v in TO_M.transform(lon, lat))))  # not beyond the downloaded box
        water = unary_union([water, clip(onto(sea([way(e) for e in load(osm, "coast")], around)))])
    svg.append(f'<path id="water" d="{path(water.simplify(.04))}" fill="{WATER}"/>')
    streams = [onto(LineString(way(e))) for e in load(osm, "water")
               if e["tags"].get("waterway") in ("stream", "canal") and not e["tags"].get("tunnel") and len(way(e)) > 1]
    svg.append(f'<path d="{path(clip(unary_union(streams)))}" fill="none" stroke="{WATER}" stroke-width=".35"/>')

    # Contour lines, every 10 m, not on the water, over the whole map (portrait or landscape)
    half_w, half_h = (MAP.bounds[2] - MAP.bounds[0]) / 2, (MAP.bounds[3] - MAP.bounds[1]) / 2
    x0, y0, x1, y1 = (cx - (half_w + .5) / k, cy - (half_h + .5) / k, cx + (half_w + .5) / k, cy + (half_h + .5) / k)
    gx, gy = np.arange(x0, x1 + 10, 10), np.arange(y0, y1 + 10, 10)
    smooth = gaussian_filter(w["heights"].z, 1.3)
    z = w["heights"].at(*(v.ravel() for v in np.meshgrid(gx, gy)), smooth).reshape(len(gy), len(gx))
    numbers = []
    for level in range(math.ceil(z.min() / 10) * 10, int(z.max()) + 1, 10):
        rings = [onto(g) for g in contour(z, gx, gy, level + 1e-6) if g.length > 250]
        g = clip(unary_union(rings)).difference(water)
        svg.append(f'<path d="{path(g.simplify(.03))}" fill="none" stroke="{CONTOUR if level % 50 else CONTOUR_50}" stroke-width="{.12 if level % 50 else .28}"/>')
        if level >= 60:
            numbers += [(level, part) for part in getattr(g, "geoms", [g]) if part.geom_type == "LineString" and part.length > 30]

    # Streets and paths
    ways = {}
    for e in load(osm, "paths"):
        t = e["tags"]
        cls = CLASS.get(t["highway"], "path")
        if cls == "path" and not public(t) or t.get("tunnel") == "yes" or t.get("area") == "yes" or len(way(e)) < 2:
            continue
        ways.setdefault(cls, []).append(onto(LineString(way(e))))
    drawn = {c: clip(unary_union(g)) for c, g in ways.items()}
    svg.append(f'<path id="paths" d="{path(drawn["path"].simplify(.03))}" fill="none" stroke="#b9b1a6" stroke-width=".18"/>')
    for c, wide in STREETS[1:]:
        svg.append(f'<path d="{path(drawn[c].simplify(.03))}" fill="none" stroke="#c9c2b8" stroke-width="{wide + .22:.2f}"/>')
    for c, wide in STREETS[1:]:
        svg.append(f'<path d="{path(drawn[c].simplify(.03))}" fill="none" stroke="#fff" stroke-width="{wide}"/>')
    walls = clip(unary_union([onto(LineString(way(e))) for e in load(osm, "walls") if len(way(e)) > 1]))
    svg.append(f'<path id="walls" d="{path(walls)}" fill="none" stroke="#8a6d55" stroke-width=".55"/>')
    rails = clip(unary_union([onto(LineString(way(e))) for e in load(osm, "rail") if e["type"] == "way" and len(way(e)) > 1]))
    look = f'stroke="{RAIL}" stroke-width=".5"' if data.get("trains") else 'stroke="#777" stroke-width=".25"'
    svg.append(f'<path id="rail" d="{path(rails.simplify(.03))}" fill="none" {look}/></g>')

    # Buses and trams
    feet = [px(p) for p in w["xy"]]
    route = LineString(feet)
    if w["rides"]:  # only what's walked
        ends = [0, *(v for r in w["rides"] for v in r), len(feet) - 1]
        route = MultiLineString([feet[a:b + 1] for a, b in zip(ends[::2], ends[1::2]) if b > a])
    svg.append('<g id="lines" fill="none" stroke-linejoin="round" stroke-linecap="round">')
    buses, trams = lines_of(osm, "bus_routes", data["buses"]), lines_of(osm, "tram_routes", data["trams"]) if data["trams"] else {}
    bus = clip(unary_union([onto(g) for g, _ in buses.values()]))
    svg.append(f'<path id="bus" d="{path(bus.simplify(.03))}" stroke="{BUS}" stroke-width=".5"/>')
    tram = clip(unary_union([onto(g) for g, _ in trams.values()]))
    svg.append(f'<path d="{path(tram.simplify(.03))}" stroke="#5e0404" stroke-width="1.25"/><path id="tram" d="{path(tram.simplify(.03))}" stroke="{TRAM}" stroke-width=".95"/>')
    for a, b in w["rides"]:
        d = path(LineString(feet[a:b + 1]))
        svg.append(f'<path d="{d}" stroke="#000" stroke-width="1.5"/><path id="funicular" d="{d}" stroke="{FUNICULAR}" stroke-width="1.1"/>')
        labels.add(LineString(feet[a:b + 1]).buffer(.9), 12)
    svg.append(f'<path d="{path(route.simplify(.03))}" stroke="#fff" stroke-width="1.7" stroke-opacity=".8"/>'
               f'<path id="walk" d="{path(route.simplify(.03))}" stroke="{WALK}" stroke-width="1.05"/>')
    for at in np.arange(9, route.length - 4, 17):  # which way it goes
        p, q = route.interpolate(at - .6), route.interpolate(at + .6)
        turn = math.degrees(math.atan2(q.y - p.y, q.x - p.x))
        svg.append(f'<path transform="translate({(p.x + q.x) / 2:.2f},{(p.y + q.y) / 2:.2f}) rotate({turn:.0f})" d="M-.35 -.36L.3 0L-.35 .36" stroke="#fff" stroke-width=".28"/>')
    svg.append("</g>")
    labels.add(route.buffer(.9), 12)
    labels.add(tram.buffer(.7), 6)
    labels.add(bus.buffer(.3), 1.5)
    labels.add(water, .3)

    # The legend, in the corner where the walk doesn't go
    walked = LineString(w["xy"])
    toilets = any(e["tags"].get("amenity") == "toilets" and e["tags"].get("access") not in ("private", "customers", "no") and walked.distance(Point(TO_M.transform(c["lon"], c["lat"]))) < NEAR
                  for e in load(osm, "places") for c in [e.get("center", e)])
    rows = legend_rows(data, not walls.is_empty, toilets)
    panel = corner(data["legend"], 62, 34.6 + 4.3 * len(rows))
    labels.add(panel, 1000)

    # Stops, icons and the numbered places
    icons, over = [], []
    for name, at in stops_of(osm, "bus_routes", data["buses"]).items():
        for p in map(px, at):
            if MAP.buffer(-1).contains(Point(p)) and not panel.contains(Point(p)):
                icons.append(f'<circle cx="{p[0]:.2f}" cy="{p[1]:.2f}" r=".48" fill="#fff" stroke="{BUS}" stroke-width=".25"/>')
    line_m = LineString(w["xy"])
    tram_stops = {}
    for name, at in (stops_of(osm, "tram_routes", data["trams"]) if data["trams"] else {}).items():
        p = px(np.mean(at, axis=0))
        if MAP.buffer(-1.5).contains(Point(p)):
            tram_stops[name] = p
            icons.append(f'<circle cx="{p[0]:.2f}" cy="{p[1]:.2f}" r=".8" fill="#fff" stroke="#000" stroke-width=".35"/>')
            labels.add(Point(p).buffer(1), 20)
    every = [m for m in w["marks"] if m.get("name")]
    for i, m in enumerate(every, 1):
        m["n"], m["p"] = i, px(m["xy"])
    marks = [m for m in every if MAP.contains(Point(m["p"]))]
    for m in marks:
        labels.add(Point(m["p"]).buffer(2.1), 50)
    views, wells = [], []
    for e in load(osm, "places"):
        t, c = e["tags"], e.get("center", e)
        q = TO_M.transform(c["lon"], c["lat"])
        p, far = px(q), line_m.distance(Point(q))
        if not MAP.buffer(-2).contains(Point(p)) or panel.buffer(2).contains(Point(p)):
            continue
        if t.get("tourism") == "viewpoint" and e["id"] not in data["private_views"]:
            views.append((p, far))
        elif t.get("amenity") in ("drinking_water", "toilets") and far < NEAR and t.get("access") not in ("private", "customers", "no"):
            wells.append((t["amenity"], p))
    kept = []
    for p, far in sorted(views, key=lambda v: v[1]):  # two close together are one icon, and none lies on a number
        q = Point(p)
        host = next((m for m in marks if math.dist(m["p"], p) < 4.2), None)
        if host:  # beside its number
            if host.get("eye"):
                continue
            host["eye"] = True
            spots = [(host["p"][0] + 3.7 * math.cos(a), host["p"][1] + 3.7 * math.sin(a)) for a in np.arange(0, 6.2, .39)]
            p = min(spots, key=lambda s: labels.cost(Point(s).buffer(1.8)) + .3 * math.dist(s, p))
        elif any(math.dist(p, o) < 4 for o in kept):
            continue
        kept.append(p)
        icons.append(eye(*p, 1.75 if far < 60 or host else 1.35))
        labels.add(Point(p).buffer(1.9), 40)
    shown = []
    for kind, p in wells:
        host = next((m for m in marks if math.dist(m["p"], p) < 3.5), None)
        if host and kind == "toilets":  # under a number: beside it
            spots = [(host["p"][0] + 4.4 * math.cos(v), host["p"][1] + 3.6 * math.sin(v)) for v in np.arange(0, 6.2, .39)]
            p = min(spots, key=lambda q: labels.cost(Point(q).buffer(1.5)))
        if any(math.dist(p, o) < 3 for o in shown) or labels.cost(Point(p).buffer(1)) > 60:
            continue
        shown.append(p)
        icons.append((drop if kind == "drinking_water" else toilet)(*p))
        labels.add(Point(p).buffer(1.3), 25)
    over += [number(*m["p"], m["n"]) for m in marks]

    # Names: the walk's places first, then the tram stops, the sights, the areas
    for m in marks:
        x, y = labels.place(*m["p"], m["name"], NAME, 2.4, True)
        over.append(text(x, y, m["name"], NAME, weight=700))
    first = [name.split(" - ")[0] for name in tram_stops]
    for name, p in tram_stops.items():
        parts = name.split(" - ")  # "Novoli - Torre degli Agli": the second part, if several stops begin with the first
        short = parts[-1 if first.count(parts[0]) > 1 else 0].split(" (")[0].replace(" Università", "")
        if any(m.get("tram") and math.dist(m["p"], p) < 5 for m in marks):
            continue
        x, y = labels.place(*p, short, SMALL, 1.2)
        over.append(text(x, y, short, SMALL))
    for name, lat, lon, kind, *turn in data["names"]:
        p = px(TO_M.transform(lon, lat))
        if not MAP.contains(Point(p)):
            continue
        if kind == "sight":
            over.append(f'<rect x="{p[0] - .6:.2f}" y="{p[1] - .6:.2f}" width="1.2" height="1.2" fill="#555"/>')
            labels.add(Point(p).buffer(.8), 20)
            x, y = labels.place(*p, name, SMALL, 1)
            over.append(text(x, y, name, SMALL, "#333"))
            continue
        fill, size = {"green": ("#3f7a3a", 3), "water": ("#3b7391", 3.6), "area": ("#8a6fa8", 3.4)}[kind]
        long = width(name, size) * 1.12
        turn = turn[0] if turn else 0
        spots = [(dx, dy) for dx in np.arange(-6, 6.1, 1.5) for dy in np.arange(-5, 5.1, 1.25)] if not turn else [(0, 0)]
        b = {s: affinity.rotate(box(p[0] + s[0] - long / 2, p[1] + s[1] - size * .7, p[0] + s[0] + long / 2, p[1] + s[1] + size * .2), turn) for s in spots}
        s = min(spots, key=lambda s: labels.cost(b[s]) + .2 * math.hypot(*s))
        if not MAP.contains(b[s]):  # cut by the edge: it's on the other page
            continue
        labels.add(b[s])
        x, y = p[0] + s[0], p[1] + s[1]
        over.append(text(x, y, name, size, fill, "middle", extra=f'font-style="italic" letter-spacing=".1em" transform="rotate({turn} {x:.2f} {y:.2f})"', halo=not turn))

    # The lines' numbers, on their longest stretches
    for lines, colour, size, apart in ((trams, TRAM, 2.5, 45), (buses, BUS, 2.1, 38)):
        groups, set_ = {}, []
        for g, names in lines.values():
            groups.setdefault(tuple(sorted(names)), []).append(clip(onto(g)))
        for names, gs in groups.items():
            merged = unary_union(gs)
            merged = linemerge(merged) if merged.geom_type == "MultiLineString" else merged
            for g in sorted(getattr(merged, "geoms", [merged]), key=lambda g: -g.length):
                label = " ".join(names)
                wide = width(label, size, True) + 1
                for f in (np.arange(.5 * wide, g.length, 3) if g.geom_type == "LineString" and g.length > wide * 1.2 else ()):
                    p = g.interpolate(f)
                    b = box(p.x - wide / 2, p.y - size * .6, p.x + wide / 2, p.y + size * .6)
                    if any(n == names and math.dist(q, (p.x, p.y)) < apart for n, q in set_) or not labels.frame.contains(b) \
                            or any(q.intersects(b) for q, weight in labels.taken if weight >= 10):
                        continue
                    set_.append((names, (p.x, p.y)))
                    labels.add(b, 40)
                    over.append(f'<rect x="{b.bounds[0]:.2f}" y="{b.bounds[1]:.2f}" width="{wide:.2f}" height="{size * 1.2:.2f}" rx=".5" fill="{colour}" stroke="#fff" stroke-width=".2"/>'
                                + text(p.x, p.y + size * .36, label, size, "#fff", "middle", 700, False))

    # Street names along the walk
    runs, xy = [], [px(p) for p in w["xy"]]
    for i in range(1, len(xy)):
        n = w["street"][i].get("name")
        if runs and runs[-1][0] == n:
            runs[-1][2] = i
        else:
            runs.append([n, i - 1, i])
    done = {}
    for n, i, j in runs:
        g = LineString(xy[i:j + 1]) if n else None
        long = width(n, STREET) + 1 if n else 0
        if not n or g.length < long or done.get(n, 0) > 1:
            continue
        best = None
        for at in np.arange(0, g.length - long + .01, 1.5):
            part = substring(g, at, at + long).simplify(.25)
            a, b = np.array(part.coords[0]), np.array(part.coords[-1])
            bend = part.length / max(math.dist(a, b), .1)
            if bend > 1.06:
                continue
            for side in (1.15, -1.15):
                if b[0] < a[0]:
                    part = LineString(part.coords[::-1])
                base = part.offset_curve(side + STREET * .72 if side > 0 else side)  # y goes down: a positive offset is below
                if base.geom_type != "LineString" or base.length < long - 1:
                    continue
                strip = base.buffer(-STREET * .8, cap_style="flat", single_sided=True)
                c = labels.cost(strip) + 40 * (bend - 1)
                if best is None or c < best[0]:
                    best = c, base, strip
        if best and best[0] < 6:
            done[n] = done.get(n, 0) + 1
            labels.add(best[2])
            ident = f"street{len(done)}-{done[n]}"
            over.append(f'<path id="{ident}" d="{path(best[1])}" fill="none"/><text font-size="{STREET}" fill="#333" stroke="#fff" stroke-width=".5" '
                        f'paint-order="stroke" stroke-opacity=".8" stroke-linejoin="round"><textPath href="#{ident}" startOffset="50%" text-anchor="middle">{escape(n)}</textPath></text>')

    # Heights on the contour lines
    placed = []
    for level, g in sorted(numbers, key=lambda v: (v[0] % 50 != 0, -v[1].length)):
        for at in np.arange(5, g.length - 5, 6):
            p, q, m_ = g.interpolate(at - 1.6), g.interpolate(at + 1.6), g.interpolate(at)
            b = Point(m_).buffer(1.9)
            if any(math.dist(o, (m_.x, m_.y)) < (22 if level % 50 == 0 else 30) for o in placed) or math.dist((p.x, p.y), (q.x, q.y)) < 3 \
                    or not labels.frame.contains(b) or any(t.intersects(b) for t, weight in labels.taken if weight > 2):
                continue
            placed.append((m_.x, m_.y))
            turn = (math.degrees(math.atan2(q.y - p.y, q.x - p.x)) + 90) % 180 - 90
            icons.append(text(m_.x, m_.y + .6, str(level), 1.7, "#94652f", "middle", extra=f'transform="rotate({turn:.0f} {m_.x:.2f} {m_.y:.2f})"'))
            break
    svg += ['<g id="icons">', *icons, "</g>", '<g id="names">', *over, "</g></g>"]
    svg.append(f'<path d="{path(MAP)}" fill="none" stroke="#777" stroke-width=".3"/>')
    svg += legend(panel, rows, data, w, k) + profile(w, every, [m for m, p in zip(w["at"], w["xy"]) if MAP.contains(Point(px(p)))] if page else None)
    svg.append(text(8, PAGE_H - 9.5, "Karte und Linien: © OpenStreetMap contributors (ODbL), www.openstreetmap.org/copyright · Höhen: TINITALY 1.1, Tarquini u. a., INGV (CC BY 4.0), "
                    "doi.org/10.13127/tinitaly/1.1", 1.95, "#444", halo=False))
    svg.append(text(8, PAGE_H - 6.7, data["dates"] + " · maps.mittenin.at", 1.95, "#444", halo=False) + "</svg>")
    out = ROOT / f"output/firenze-{sheet}{f'-{page}' if page else ''}-a4.svg"
    out.write_text("\n".join(svg), encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size / 1e6:.1f} MB; names that touch something: {labels.problems or 'none'}; street names: {len(done)}")


def corner(where, wide, high):
    """The legend's box in a corner of the map: "sw", "ne" and so on."""
    x0, y0, x1, y1 = MAP.buffer(-2.5, join_style="mitre").bounds
    x, y = x0 if "w" in where else x1 - wide, y0 if "n" in where else y1 - high
    return box(x, y, x + wide, y + high)


def legend_rows(data, walls, toilets=True):
    """What the legend explains: only what's on this sheet. Each row is a drawing (from its left end, x and y) and its words."""
    def line(x, y, colour, wide, casing=None):
        return (f'<path d="M{x} {y}h9" stroke="{casing}" stroke-width="{wide + .3}"/>' if casing else "") + \
            f'<path d="M{x} {y}h9" stroke="{colour}" stroke-width="{wide}"/>'

    def stop(x, y, r, colour, wide):
        return f'<circle cx="{x + 4.5}" cy="{y}" r="{r}" fill="#fff" stroke="{colour}" stroke-width="{wide}"/>'
    rows = [(lambda x, y: line(x, y, WALK, 1.05) + f'<path d="M{x + 4.2} {y - .36}l.65 .36l-.65 .36" fill="none" stroke="#fff" stroke-width=".28"/>',
             "Der Weg, mit nummerierten Orten")]
    if data["trams"]:
        rows.append((lambda x, y: line(x, y, TRAM, .95, "#5e0404") + stop(x, y, .8, "#000", .35), "Straßenbahn " + ", ".join(data["trams"])))
    if data.get("trains"):
        rows.append((lambda x, y: line(x, y, RAIL, .5), "Bahn"))
    if any(p.get("ride") for p in data["points"]):
        rows.append((lambda x, y: line(x, y, FUNICULAR, 1.1, "#000"), data["ride_words"]))
    if data["buses"]:
        rows.append((lambda x, y: line(x, y, BUS, .5) + stop(x, y, .48, BUS, .25), "Bus " + ", ".join(data["buses"])))
    rows += [(lambda x, y: eye(x + 4.5, y), "Aussicht (klein: abseits des Weges)"),
             (lambda x, y: drop(x + 4.5, y), "Trinkbrunnen")]
    if toilets:
        rows.append((lambda x, y: toilet(x + 4.5, y), "Toilette"))
    if walls:
        rows.append((lambda x, y: line(x, y, "#8a6d55", .55), "Stadtmauer"))
    rows.append((lambda x, y: f'<path d="M{x} {y - .8}h9" stroke="{CONTOUR_50}" stroke-width=".28"/><path d="M{x} {y + .8}h9" stroke="{CONTOUR}" stroke-width=".12"/>',
                 "Höhenlinien, alle 50 m und alle 10 m"))
    return rows


def legend(panel, rows, data, w, k):
    x0, y0, x1, y1 = panel.bounds
    out = [f'<g id="legend"><rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="2.5" fill="#fff" fill-opacity=".95" stroke="#aaa" stroke-width=".2"/>']
    title, sub = data["title"].split(": ")
    size = min(5, round(5 * (x1 - x0 - 8) / width(sub, 5, True), 2))  # a long title gets smaller
    out.append(text(x0 + 4, y0 + 8, sub, size, weight=700, halo=False))
    out.append(text(x0 + 4, y0 + 12.5, f"{title.split()[0]}, Blatt {title.split()[1]}" + (f", {data['words']}" if data.get("words") else ""), 3, "#555", halo=False))
    km = f"{w['foot'] / 1000:.1f}".replace(".", ",")
    out.append(text(x0 + 4, y0 + 17.6, f"{km} km{' zu Fuß' if w['rides'] else ''}, {round(w['climb'], -1):.0f} m bergauf", 3.2, WALK, weight=700, halo=False))
    y = y0 + 24

    for sample, words in rows:
        out += [sample(x0 + 4, y), text(x0 + 16, y + .9, words, 2.5, halo=False)]
        y += 4.3
    y += 2.5
    for i in range(5):  # 500 m
        out.append(f'<rect x="{x0 + 4 + i * 100 * k:.2f}" y="{y}" width="{100 * k:.2f}" height="1" fill="{"#fff" if i % 2 else "#000"}" stroke="#000" stroke-width=".15"/>')
    for m, s, a in ((0, "0", "start"), (500, "500 m", "middle")):
        out.append(text(x0 + 4 + m * k, y - .8, s, 2.1, anchor=a, halo=False))
    out.append(text(x0 + 4, y + 3.8, f"Maßstab 1:{data['scale']:,}".replace(",", ".") + ", Norden ist oben", 2.1, "#555", halo=False))
    return out + ["</g>"]


def profile(w, marks, here=None):
    """The strip with the heights along the walk; here: the metres that this page shows, which are darker."""
    x0, y0, x1, y1 = PROFILE.bounds
    left, right, base, top = x0 + 11, x1 - 4, y1 - 5, y0 + 7
    step = 50 if w["h"].max() <= 200 else 100
    low, high = 0, math.ceil(w["h"].max() / step) * step
    end = w["at"][-1]

    def at(m, h):
        return left + (right - left) * m / end, base - (base - top) * (h - low) / (high - low)
    out = ['<g id="profile">']
    line = " ".join("{:.2f},{:.2f}".format(*at(m, h)) for m, h in zip(w["s"], w["h"]))
    out.append(f'<path d="M{left},{base} {line} {right},{base}Z" fill="{WALK}" fill-opacity=".18"/>')
    if here:
        part = [(m, h) for m, h in zip(w["s"], w["h"]) if min(here) <= m <= max(here)]
        out.append(f'<path d="M{at(part[0][0], 0)[0]:.2f},{base} ' + " ".join("{:.2f},{:.2f}".format(*at(*p)) for p in part)
                   + f' {at(part[-1][0], 0)[0]:.2f},{base}Z" fill="{WALK}" fill-opacity=".25"/>')
    for a, b in w["rides_m"]:  # the funicular's part, in its colour
        part = [(m, h) for m, h in zip(w["s"], w["h"]) if a <= m <= b]
        out.append(f'<path d="M{at(a, 0)[0]:.2f},{base} ' + " ".join("{:.2f},{:.2f}".format(*at(*p)) for p in part)
                   + f' {at(b, 0)[0]:.2f},{base}Z" fill="{FUNICULAR}" fill-opacity=".6"/>')
    for h in range(low, high + 1, step):
        y = at(0, h)[1]
        out.append(f'<path d="M{left} {y:.2f}H{right}" stroke="#bbb" stroke-width=".12"/>' + text(left - 3, y + .7, f"{h} m", 2, "#555", "end", halo=False))
    out.append(f'<path d="M{line}" fill="none" stroke="{WALK}" stroke-width=".5" stroke-linejoin="round"/>')
    for km in range(0, int(end / 1000) + 1):
        x = at(km * 1000, 0)[0]
        out.append(f'<path d="M{x:.2f} {base}v1" stroke="#555" stroke-width=".2"/>' + text(x, base + 3.4, f"{km} km" if km else "0", 2, "#555", "middle", halo=False))
    for m in marks:
        x, y = at(m["at"], m["height"])
        out.append(f'<path d="M{x:.2f} {y - 1.2:.2f}V{base}" stroke="{WALK}" stroke-width=".15" stroke-dasharray=".6 .5"/>' + number(x, y - 3, m["n"], 1.7))
    return out + ["</g>"]


if __name__ == "__main__":
    draw(*sys.argv[1:])
