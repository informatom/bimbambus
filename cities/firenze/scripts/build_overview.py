#!/usr/bin/env python3
"""Draw sheet 0, the overview: A4 landscape, all tram lines, the walks in the city, the day trips on a small map, and a table.

    python3 -I scripts/build_overview.py        # output/firenze-0-a4.svg

What's on it comes from assets/walks/0.json; the walks and the table's figures from route_walk.py. All sizes are in mm on paper."""
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from shapely import affinity
from shapely.geometry import LineString, Point, box
from shapely.ops import linemerge, nearest_points, unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_sheet as sheet  # noqa: E402
from build_sheet import BUS, CLASS, CONTOUR, CONTOUR_50, LAND, RAIL, TRAM, WATER, Labels, lines_of, path, stops_of, text, width  # noqa: E402
from route_walk import ROOT, Heights, shortest, walk  # noqa: E402
from transit.osm import area, load, way  # noqa: E402
from transit.settings import FONT, TO_M  # noqa: E402

STREETS = [("small", .22), ("tertiary", .4), ("main", .65)]
WIDE = 1.35      # the walks
SHARED = .45     # mm, walks this close together share a stroke
DASH = 2.2


def shared(a, b):
    """The part of a that runs along b, without mere crossings."""
    g = a.intersection(b.buffer(SHARED))
    g = linemerge(g) if g.geom_type == "MultiLineString" else g
    return unary_union([p for p in getattr(g, "geoms", [g]) if p.geom_type == "LineString" and p.length > 4 * SHARED])


def badge(x, y, n, colour, r=2.9):
    return (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{colour}" stroke="#fff" stroke-width="{r * .15:.2f}"/>'
            + text(x, y + r * .45, n, round(r * 1.3, 2), "#fff", "middle", 700, False))


def start(x, y, colour):
    return (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.6" fill="{colour}" stroke="#fff" stroke-width=".3"/>'
            f'<path d="M{x - .55:.2f} {y - .85:.2f}L{x + .95:.2f} {y:.2f}L{x - .55:.2f} {y + .85:.2f}Z" fill="#fff"/>')


def finish(x, y, colour):
    return (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.6" fill="{colour}" stroke="#fff" stroke-width=".3"/>'
            f'<rect x="{x - .65:.2f}" y="{y - .65:.2f}" width="1.3" height="1.3" fill="#fff"/>')


def rails_of(osm):
    return load(osm, "region_rail") + load(osm, "region_branch")


def railway(osm, stops):
    """The way of a train over the region's main lines, by these places (in m)."""
    graph, at = {}, {}
    for w in rails_of(osm):
        for n, p in zip(w["nodes"], way(w)):
            at[n] = p
        for a, b in zip(w["nodes"], w["nodes"][1:]):
            if a in at and b in at:
                d = math.dist(at[a], at[b])
                graph.setdefault(a, []).append((b, d, w["id"], d))
                graph.setdefault(b, []).append((a, d, w["id"], d))
    places = list(graph)
    for i, j in cKDTree([at[n] for n in places]).query_pairs(8):  # from one track to the one beside it
        a, b = places[i], places[j]
        graph[a].append((b, 8, 0, 100))
        graph[b].append((a, 8, 0, 100))
    nodes = [min(graph, key=lambda n: math.dist(at[n], p)) for p in stops]
    for n, p in zip(nodes, stops):
        if math.dist(at[n], p) > 1000:
            raise ValueError(f"no railway line within 1 km of {TO_M.transform(*p, direction='INVERSE')}")
    out = [at[nodes[0]]]
    for a, b in zip(nodes, nodes[1:]):
        out += [at[n] for n, _ in shortest(graph, a, b)]
    return LineString(out)


def region(data, osm, panel):
    """The small map of the day trips, in its panel."""
    r, colour = data["region"], {w["sheet"]: w["colour"] for w in data["walks"]}
    x0, y0, x1, y1 = panel.bounds
    frame = box(x0 + 1.5, y0 + 6.5, x1 - 1.5, y1 - 1.5)
    w, s, e, n = r["box"]
    (ax, ay), (bx, by) = TO_M.transform(w, s), TO_M.transform(e, n)
    k = min((frame.bounds[2] - frame.bounds[0]) / (bx - ax), (frame.bounds[3] - frame.bounds[1]) / (by - ay))
    cx, cy, mx, my = (ax + bx) / 2, (ay + by) / 2, frame.centroid.x, frame.centroid.y

    def px(lat, lon):
        x, y = TO_M.transform(lon, lat)
        return mx + (x - cx) * k, my - (y - cy) * k

    def onto(g):
        return affinity.affine_transform(g, [k, 0, 0, -k, mx - cx * k, my + cy * k])
    out = [f'<g id="region"><rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="2.5" fill="#fff" stroke="#aaa" stroke-width=".2"/>',
           text(x0 + 3, y0 + 4.6, "Tagesausflüge mit dem Zug", 3, weight=700, halo=False), f'<path d="{path(frame)}" fill="#f5f2ec"/>']
    around = box(cx - 47000, cy - 28500, cx + 47000, cy + 28500)
    water = onto(sheet.sea([way(c) for c in load(osm, "region_coast") if len(way(c)) > 1], around)).intersection(frame)
    out.append(f'<path id="region-sea" d="{path(water.simplify(.05))}" fill="{WATER}"/>')
    rails = unary_union([onto(LineString(way(v))) for v in rails_of(osm) if len(way(v)) > 1]).intersection(frame)
    out.append(f'<path d="{path(rails.simplify(.05))}" fill="none" stroke="#aaa" stroke-width=".25"/>')
    labels, hub = Labels(frame.buffer(-.5)), r["hub"]
    trips = []
    for t in r["trips"]:
        stops = [TO_M.transform(lon, lat) for lat, lon in [hub[1:], *t["via"], t["to"], *([t["end"]] if t["end"] != t["to"] else [])]]
        g = onto(railway(osm, stops)).simplify(.05)
        trips.append((t, g))
        labels.add(g.buffer(.5), 10)
        out.append(f'<path class="trip" d="{path(g)}" fill="none" stroke="{RAIL}" stroke-width=".7" stroke-linejoin="round"/>')
    top = []
    for t, g in trips:
        p, q = px(*t["to"]), px(*t["end"])
        spots = [((p[0] + q[0]) / 2 + 5 * math.cos(a), (p[1] + q[1]) / 2 + 5 * math.sin(a)) for a in np.arange(0, 6.2, .39)]
        c = min(spots, key=lambda s: labels.cost(Point(s).buffer(2.4)) - .5 * (t["sheet"] == "5") * (s[0] - p[0]) + .5 * (t["sheet"] == "4") * (s[1] - p[1]) * -1)
        labels.add(Point(c).buffer(2.4), 50)
        top.append(badge(*c, t["sheet"], colour[t["sheet"]], 2.3))
    tracks = unary_union([g for _, g in trips])
    points = [(n_, nearest_points(tracks, Point(px(a, b)))[0].coords[0]) for n_, a, b in [hub, *r["names"]]]  # on their line
    for _, p in points:
        labels.add(Point(p).buffer(.8), 20)
        top.append(f'<circle cx="{p[0]:.2f}" cy="{p[1]:.2f}" r=".65" fill="#fff" stroke="#000" stroke-width=".3"/>')
    for name, p in points:
        bold = name == hub[0]
        x, y = labels.place(*p, name, 2.3, 1, bold)
        top.append(text(x, y, name, 2.3, weight=700 if bold else 400))
    p = px(43.62, 10.24)
    top.append(text(p[0], p[1], "Mar Ligure", 2.2, "#3b7391", "middle", extra=f'font-style="italic" transform="rotate(75 {p[0]:.2f} {p[1]:.2f})"', halo=False))
    x, y = frame.bounds[2] - 3 - 20000 * k, frame.bounds[3] - 2.5
    top.append(f'<path d="M{x:.2f} {y - .8:.2f}v.8h{20000 * k:.2f}v-.8" fill="none" stroke="#000" stroke-width=".25"/>'
               + text(x + 10000 * k, y - 1, "20 km", 2, anchor="middle"))
    return out + top + ["</g>"], labels.problems


def table(data, walks):
    x0, y0, x1, y1 = sheet.PROFILE.bounds
    columns = [(x0 + 8, "start", "Blatt und Weg"), (x0 + 79, "end", "zu Fuß"), (x0 + 98, "end", "bergauf"), (x0 + 122, "end", "höchster Punkt"),
               (x0 + 130, "start", "Start"), (x0 + 192, "start", "Ziel")]
    high = (y1 - y0) / 6
    out = ['<g id="table">'] + [text(x, y0 + 3, s, 2.4, "#555", a, halo=False) for x, a, s in columns]
    for i, (v, w) in enumerate(zip(data["walks"], walks), 1):
        y = y0 + high * (i + .5)
        out.append(f'<path d="M{x0} {y - high / 2:.2f}H{x1}" stroke="#bbb" stroke-width=".15"/>' + badge(x0 + 3, y, v["sheet"], v["colour"], 1.9))
        cells = [w["data"]["title"].split(": ")[1], f"{w['foot'] / 1000:.1f} km".replace(".", ","), f"{round(w['climb'], -1):.0f} m",
                 f"{w['h'].max():.0f} m", v["start"], v["end"]]
        for j, ((x, a, _), s) in enumerate(zip(columns, cells)):
            out.append(text(x, y + 1, s, 2.8, anchor=a, weight=400 if j else 700, halo=False))
    return out + ["</g>"]


def figures(n):
    """What the overview needs of a walk."""
    w = walk(n)
    return {key: w[key] for key in ("data", "xy", "foot", "climb", "h")}


def draw():
    data = json.loads((ROOT / "assets/walks/0.json").read_text())
    osm = ROOT / data["osm"]
    pool = ProcessPoolExecutor()  # the walks take longest: all at once, while the background is drawn
    todo = [pool.submit(figures, v["sheet"]) for v in data["walks"]]
    sheet.turn_page()
    MAP = sheet.MAP
    k, (cx, cy) = 1000 / data["scale"], TO_M.transform(*data["centre"])
    mx, my = MAP.centroid.x, MAP.centroid.y

    def px(p):
        return mx + (p[0] - cx) * k, my - (p[1] - cy) * k

    def at(lat, lon):
        return px(TO_M.transform(lon, lat))

    def onto(g):
        return affinity.affine_transform(g, [k, 0, 0, -k, mx - cx * k, my + cy * k])

    def lines(layer, keep=lambda t: True):
        return unary_union([onto(LineString(way(e))) for e in load(osm, layer) if e["type"] == "way" and len(way(e)) > 1 and keep(e["tags"])]).intersection(MAP)

    labels = Labels(MAP.buffer(-.8))
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet.PAGE_W}mm" height="{sheet.PAGE_H}mm" viewBox="0 0 {sheet.PAGE_W} {sheet.PAGE_H}" '
           f'font-family="\'{FONT}\', Ubuntu, sans-serif">', '<rect width="100%" height="100%" fill="#fff"/>',
           f'<clipPath id="frame"><path d="{path(MAP)}"/></clipPath><g clip-path="url(#frame)"><path d="{path(MAP)}" fill="#f5f2ec"/>',
           '<g id="background" fill-rule="evenodd" stroke-linejoin="round" stroke-linecap="round">']

    # The ground, the water, the contour lines every 50 m, the bigger streets
    kinds = {}
    for e in load(osm, "landuse"):
        kinds.setdefault(LAND[e["tags"]["landuse"]], []).append(onto(area(e)))
    for e in load(osm, "green"):
        kinds.setdefault("#cfe3c4" if e["tags"].get("natural") else "#d8eacb", []).append(onto(area(e)))
    towns = [LAND[x] for x in ("residential", "industrial", "railway")]
    for colour in sorted(kinds, key=lambda c: (c not in towns, c == "#d8eacb", c)):
        g = unary_union([g for g in kinds[colour] if not g.is_empty]).intersection(MAP).simplify(.06)
        g = unary_union([p for p in getattr(g, "geoms", [g]) if p.area > .3])
        svg.append(f'<path d="{path(g)}" fill="{colour}"/>')
    water = unary_union([onto(area(e)) for e in load(osm, "water") if e["tags"].get("natural") == "water"]).intersection(MAP)
    svg.append(f'<path id="water" d="{path(water.simplify(.04))}" fill="{WATER}"/>')
    heights = Heights(ROOT / data["dem"])
    x0, y0, x1, y1 = (cx - 141 / k, cy - 79 / k, cx + 141 / k, cy + 79 / k)
    gx, gy = np.arange(x0, x1 + 25, 25), np.arange(y0, y1 + 25, 25)
    z = heights.at(*(v.ravel() for v in np.meshgrid(gx, gy)), gaussian_filter(heights.z, 4)).reshape(len(gy), len(gx))
    numbers = []
    for level in range(50, int(z.max()) + 1, 50):
        g = unary_union([onto(c) for c in sheet.contour(z, gx, gy, level + 1e-6) if c.length > 900]).intersection(MAP).difference(water)
        svg.append(f'<path d="{path(g.simplify(.04))}" fill="none" stroke="{CONTOUR if level % 100 else CONTOUR_50}" stroke-width="{.14 if level % 100 else .25}"/>')
        numbers += [(level, p) for p in getattr(g, "geoms", [g]) if level % 100 == 0 and p.geom_type == "LineString" and p.length > 25]
    streets = {c: lines("paths", lambda t, c=c: (CLASS.get(t["highway"]) or "main") == c and t.get("tunnel") != "yes") for c, _ in STREETS}
    for c, wide in STREETS:
        svg.append(f'<path d="{path(streets[c].simplify(.04))}" fill="none" stroke="#c9c2b8" stroke-width="{wide + .16:.2f}"/>')
    for c, wide in STREETS:
        svg.append(f'<path d="{path(streets[c].simplify(.04))}" fill="none" stroke="#fff" stroke-width="{wide}"/>')
    rail = lines("rail")
    svg.append(f'<path id="rail" d="{path(rail.simplify(.04))}" fill="none" stroke="{RAIL}" stroke-width=".45"/></g>')

    # The sheets' outlines
    walks, outlines = [t.result() for t in todo], []
    for v, w in zip(data["walks"][:3], walks):
        d = w["data"]
        half = (140.5, 78.5) if d.get("landscape") else (97, 122)
        for page in d.get("pages", [d]):
            a, b = px(TO_M.transform(*page["centre"]))
            f = d["scale"] / data["scale"]
            b_ = box(a - half[0] * f, b - half[1] * f, a + half[0] * f, b + half[1] * f)
            labels.add(b_.exterior.buffer(.3), .8)
            outlines.append(f'<path class="outline" d="{path(b_)}" fill="none" stroke="{v["colour"]}" stroke-width=".35" stroke-dasharray="1.6 1"/>')
    svg += outlines

    # Buses, trams, walks
    buses, trams = lines_of(osm, "bus_routes", data["buses"]), lines_of(osm, "tram_routes", data["trams"])
    bus, tram = (unary_union([onto(g) for g, _ in v.values()]).intersection(MAP) for v in (buses, trams))
    svg.append('<g id="lines" fill="none" stroke-linejoin="round" stroke-linecap="round">')
    svg.append(f'<path id="bus" d="{path(bus.simplify(.03))}" stroke="{BUS}" stroke-width=".45"/>')
    feet = [LineString([px(p) for p in w["xy"]]).simplify(.05) for w in walks[:3]]
    for g in feet:
        svg.append(f'<path d="{path(g)}" stroke="#fff" stroke-width="{WIDE + .6}" stroke-opacity=".85"/>')
    for v, g in zip(data["walks"], feet):
        svg.append(f'<path class="walk" d="{path(g)}" stroke="{v["colour"]}" stroke-width="{WIDE}"/>')
    for i, a in enumerate(feet):  # striped where two share a path: the later one's stroke in both colours
        for j in range(i + 1, 3):
            s = shared(feet[j], a)
            if not s.is_empty:
                svg.append(f'<g class="shared" stroke-linecap="butt" stroke-width="{WIDE}"><path d="{path(s)}" stroke="{data["walks"][j]["colour"]}"/>'
                           f'<path d="{path(s)}" stroke="{data["walks"][i]["colour"]}" stroke-dasharray="{DASH} {DASH}"/></g>')
    svg.append(f'<path d="{path(tram.simplify(.03))}" stroke="#5e0404" stroke-width="1.25"/><path id="tram" d="{path(tram.simplify(.03))}" stroke="{TRAM}" stroke-width=".95"/></g>')
    for g in feet:
        labels.add(g.buffer(.8), 10)
    tram_box = tram.buffer(.7)
    labels.add(tram_box, 10)
    labels.add(bus.buffer(.25), 1)
    labels.add(rail.buffer(.2), 1)

    # The panels
    rows = legend_rows(data)
    panel = sheet.corner("sw", 106, 5 + 4.3 * len(rows))  # low and wide: the T1 ends right above it
    small = sheet.corner("se", 82, 56)
    labels.add(panel, 1000)
    labels.add(small, 1000)
    icons, over = [], []

    # Stops, stations, the walks' numbers, starts and ends
    def free(p, margin=1.5):
        return MAP.buffer(-margin).contains(Point(p)) and not panel.buffer(1).contains(Point(p)) and not small.buffer(1).contains(Point(p))
    for places in stops_of(osm, "bus_routes", data["buses"]).values():
        p = px(np.mean(places, axis=0))
        q = min((px(v) for v in places), key=lambda v: math.dist(v, p))
        if free(q):
            icons.append(f'<circle cx="{q[0]:.2f}" cy="{q[1]:.2f}" r=".32" fill="#fff" stroke="{BUS}" stroke-width=".18"/>')
    stations = {}
    for e in load(osm, "rail"):
        if e["type"] == "node" and free(p := at(e["lat"], e["lon"])):
            stations[e["tags"]["name"]] = p
            icons.append(f'<rect x="{p[0] - .8:.2f}" y="{p[1] - .8:.2f}" width="1.6" height="1.6" fill="#fff" stroke="#000" stroke-width=".35"/>')
            labels.add(Point(p).buffer(1), 20)
    stops = {}
    for name, places in stops_of(osm, "tram_routes", data["trams"]).items():
        p = px(np.mean(places, axis=0))
        stops[name] = p
        icons.append(f'<circle cx="{p[0]:.2f}" cy="{p[1]:.2f}" r=".7" fill="#fff" stroke="#000" stroke-width=".3"/>')
        labels.add(Point(p).buffer(.9), 20)
    ends = {}
    for v, g in zip(data["walks"], feet):
        for p, mark, kind in ((g.coords[0], start, "start"), (g.coords[-1], finish, "finish")):
            n = sum(math.dist(p, o) < 2.5 for o in ends.values())  # two walks end at one place: side by side
            q = (p[0] + 3.3 * n, p[1])
            ends[v["sheet"], kind] = q
            over.append(mark(*q, v["colour"]))
            labels.add(Point(q).buffer(1.8), 50)
        p = at(*v["badge"])
        over.append(badge(*p, v["sheet"], v["colour"]))
        labels.add(Point(p).buffer(3.2), 50)

    # Names
    for kind_ in ("place", "stop", "sight", "station", "area"):
        if kind_ == "stop":
            first = [n.split(" - ")[0] for n in stops]
            crowd = {n: sum(math.dist(p, o) < 12 for o in stops.values()) for n, p in stops.items()}
            for name, p in sorted(stops.items(), key=lambda v: (not any(s in v[0] for s in data["stops"]), -crowd[v[0]])):  # those set by hand, then the crowded ones
                parts = name.split(" - ")
                short = parts[-1 if first.count(parts[0]) > 1 else 0].split(" (")[0].replace(" Università", "")
                if short in data["stops"]:  # by hand: mm from the stop to the last line's middle or left end, the anchor, the lines
                    dx, dy, anchor, *rows_ = data["stops"][short]
                    for i, row in enumerate(rows_[::-1]):
                        x, y, long = p[0] + dx, p[1] + dy - 1.9 * i, width(row, 1.9)
                        left = x - (long / 2 if anchor == "middle" else 0)
                        labels.add(box(left, y - 1.4, left + long, y + .4))
                        over.append(text(x, y, row, 1.9, anchor=anchor))
                    continue
                x, y = labels.place(*p, short, 1.9, .95)
                over.append(text(x, y, short, 1.9))
        elif kind_ == "station":
            for name, p in stations.items():
                short = name.replace("Firenze ", "")
                if short in ("Rovezzano", "Santa Maria Novella") or any(short == n.split(" - ")[0] and math.dist(p, o) < 6 for n, o in stops.items()):
                    continue
                x, y = labels.place(*p, short, 1.9, 1.2)
                over.append(text(x, y, short, 1.9, "#333", extra='font-style="italic"'))
        for name, lat, lon, kind, *fixed in data["names"]:
            p = at(lat, lon)
            if fixed:  # its place given by hand, in mm from the point to the name's left end
                if kind_ == "place":
                    x, y, size_ = p[0] + fixed[0], p[1] + fixed[1], 3 if name == "Settignano" else 2.5
                    labels.add(box(x, y - 2, x + width(name, size_, True), y + .5))
                    over.append(text(x, y, name, size_, weight=700))
                continue
            if kind == kind_ == "sight":
                over.append(f'<rect x="{p[0] - .5:.2f}" y="{p[1] - .5:.2f}" width="1" height="1" fill="#555"/>')
                labels.add(Point(p).buffer(.7), 20)
            if kind == kind_ in ("place", "sight"):
                size = (3 if name in ("Fiesole", "Settignano", "Rovezzano") else 2.5) if kind == "place" else 2.1
                x, y = labels.place(*p, name, size, 2 if kind == "place" else .9, kind == "place")
                over.append(text(x, y, name, size, "#000" if kind == "place" else "#333", weight=700 if kind == "place" else 400))
            elif kind_ == "area" and kind in ("area", "green", "water"):
                fill, size = {"green": ("#3f7a3a", 2.5), "water": ("#3b7391", 3), "area": ("#8a6fa8", 2.8)}[kind]
                long = width(name, size) * 1.12
                spots = [(dx, dy) for dx in np.arange(-9, 9.1, 1) for dy in np.arange(-6, 6.1, 1)]
                b = {s: box(p[0] + s[0] - long / 2, p[1] + s[1] - size * .7, p[0] + s[0] + long / 2, p[1] + s[1] + size * .2) for s in spots}
                s = min(spots, key=lambda s: labels.cost(b[s]) + .15 * math.hypot(*s))
                if labels.cost(b[s]) > 8:
                    labels.problems.append((name, round(labels.cost(b[s]), 1)))
                labels.add(b[s])
                over.append(text(p[0] + s[0], p[1] + s[1], name, size, fill, "middle", extra='font-style="italic" letter-spacing=".1em"'))

    # The lines' numbers
    for lines_, colour, size, apart in ((trams, TRAM, 2.2, 32), (buses, BUS, 1.9, 30)):
        groups, set_ = {}, []
        for g, names in lines_.values():
            groups.setdefault(tuple(sorted(names, key=lambda n: (len(n), n))), []).append(onto(g).intersection(MAP))
        for names, gs in groups.items():
            merged = unary_union(gs)
            merged = linemerge(merged) if merged.geom_type == "MultiLineString" else merged
            label = " ".join(names)
            wide = width(label, size, True) + .9
            for g in sorted(getattr(merged, "geoms", [merged]), key=lambda g: -g.length):
                for f in (np.arange(.5 * wide, g.length, 1.5) if g.geom_type == "LineString" and g.length > wide * .8 else ()):
                    p = g.interpolate(f)
                    b = box(p.x - wide / 2, p.y - size * .6, p.x + wide / 2, p.y + size * .6)
                    if any(n == names and math.dist(q, (p.x, p.y)) < apart for n, q in set_) or not labels.frame.contains(b) \
                            or any(q.intersects(b) for q, weight in labels.taken if weight >= 10 and q is not tram_box):
                        continue
                    set_.append((names, (p.x, p.y)))
                    labels.add(b, 40)
                    over.append(f'<rect x="{b.bounds[0]:.2f}" y="{b.bounds[1]:.2f}" width="{wide:.2f}" height="{size * 1.2:.2f}" rx=".5" fill="{colour}" stroke="#fff" stroke-width=".2"/>'
                                + text(p.x, p.y + size * .36, label, size, "#fff", "middle", 700, False))
        print("numbers:", sorted({" ".join(n) for n, _ in set_}), "missing:", sorted({" ".join(n) for n in groups} - {" ".join(n) for n, _ in set_}))

    # Heights on the contour lines
    placed = []
    for level, g in sorted(numbers, key=lambda v: -v[1].length):
        for f in np.arange(5, g.length - 5, 6):
            p, q, m = g.interpolate(f - 1.4), g.interpolate(f + 1.4), g.interpolate(f)
            b = m.buffer(1.7)
            if any(math.dist(o, (m.x, m.y)) < 22 for o in placed) or p.distance(q) < 2.5 or not labels.frame.contains(b) \
                    or any(t.intersects(b) for t, weight in labels.taken if weight > .5):
                continue
            placed.append((m.x, m.y))
            turn = (math.degrees(math.atan2(q.y - p.y, q.x - p.x)) + 90) % 180 - 90
            icons.append(text(m.x, m.y + .55, str(level), 1.6, "#94652f", "middle", extra=f'transform="rotate({turn:.0f} {m.x:.2f} {m.y:.2f})"'))
            break

    svg += ['<g id="icons">', *icons, "</g>", '<g id="names">', *over, "</g></g>", f'<path d="{path(MAP)}" fill="none" stroke="#777" stroke-width=".3"/>']
    trips, problems = region(data, osm, small)
    svg += legend(panel, rows, data, k) + trips + table(data, walks)
    svg.append(text(8, sheet.PAGE_H - 9.5, "Karte und Linien: © OpenStreetMap contributors (ODbL), www.openstreetmap.org/copyright · Höhen: TINITALY 1.1, Tarquini u. a., INGV (CC BY 4.0), "
                    "doi.org/10.13127/tinitaly/1.1", 1.95, "#444", halo=False))
    svg.append(text(8, sheet.PAGE_H - 6.7, data["dates"] + " · maps.mittenin.at", 1.95, "#444", halo=False) + "</svg>")
    out = ROOT / "output/firenze-0-a4.svg"
    out.write_text("\n".join(svg), encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size / 1e6:.1f} MB; names that touch something: {labels.problems + problems or 'none'}")


def legend_rows(data):
    def line(x, y, colour, wide, casing=None):
        return (f'<path d="M{x} {y}h9" stroke="{casing}" stroke-width="{wide + .3}"/>' if casing else "") + f'<path d="M{x} {y}h9" stroke="{colour}" stroke-width="{wide}"/>'

    def dot(x, y, r, colour, wide):
        return f'<circle cx="{x + 4.5}" cy="{y}" r="{r}" fill="#fff" stroke="{colour}" stroke-width="{wide}"/>'
    c = [w["colour"] for w in data["walks"]]
    return [
        (lambda x, y: "".join(f'<path d="M{x + i * 3} {y}h3" stroke="{c[i]}" stroke-width="{WIDE}"/>' for i in range(3)), "Wege von Blatt 1, 2 und 3"),
        (lambda x, y: start(x + 2.3, y, "#555") + finish(x + 6.7, y, "#555"), "Start und Ziel"),
        (lambda x, y: f'<path d="M{x} {y}h9" stroke="#555" stroke-width=".35" stroke-dasharray="1.6 1"/>', "Rand eines Blattes"),
        (lambda x, y: line(x, y, TRAM, .95, "#5e0404") + dot(x, y, .7, "#000", .3), "Straßenbahn T1, T2"),
        (lambda x, y: line(x, y, RAIL, .45) + f'<rect x="{x + 3.7}" y="{y - .8}" width="1.6" height="1.6" fill="#fff" stroke="#000" stroke-width=".35"/>', "Bahn"),
        (lambda x, y: line(x, y, BUS, .45) + dot(x, y, .32, BUS, .18), "Bus " + ", ".join(data["buses"])),
        (lambda x, y: f'<path d="M{x} {y - .7}h9" stroke="{CONTOUR_50}" stroke-width=".25"/><path d="M{x} {y + .7}h9" stroke="{CONTOUR}" stroke-width=".14"/>',
         "Höhenlinien, alle 100 und 50 m")]


def legend(panel, rows, data, k):
    x0, y0, x1, y1 = panel.bounds
    out = [f'<g id="legend"><rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="2.5" fill="#fff" fill-opacity=".95" stroke="#aaa" stroke-width=".2"/>',
           text(x0 + 4, y0 + 8, "Florenz zu Fuß", 5, weight=700, halo=False), text(x0 + 4, y0 + 12.5, "Blatt 0, Übersicht", 3, "#555", halo=False)]
    for i, (sample, words) in enumerate(rows):
        y = y0 + 4.7 + 4.3 * i
        out += [sample(x0 + 49, y), text(x0 + 61, y + .9, words, 2.5, halo=False)]
    y = y1 - 8
    for i in range(4):
        out.append(f'<rect x="{x0 + 4 + i * 500 * k:.2f}" y="{y:.2f}" width="{500 * k:.2f}" height="1" fill="{"#fff" if i % 2 else "#000"}" stroke="#000" stroke-width=".15"/>')
    for m, s, a in ((0, "0", "start"), (1000, "1 km", "middle"), (2000, "2 km", "middle")):
        out.append(text(x0 + 4 + m * k, y - .7, s, 2.1, anchor=a, halo=False))
    out.append(text(x0 + 4, y + 3.8, f"Maßstab 1:{data['scale']:,}".replace(",", ".") + ", Norden ist oben", 2.1, "#555", halo=False))
    return out + ["</g>"]


if __name__ == "__main__":
    draw()
