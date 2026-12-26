#!/usr/bin/env python3
"""The walk of a sheet: routed on OSM's public streets and paths, with heights, and its GPX file.

    python3 -I scripts/route_walk.py 2        # output/firenze-2.gpx, and the list of places with km and heights

assets/walks/<sheet>.json has the walk's points in order. build_sheet.py draws the same walk."""
import heapq
import json
import math
import sys
from html import escape
from pathlib import Path

import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy.ndimage import gaussian_filter, map_coordinates

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transit.osm import load, way  # noqa: E402
from transit.settings import TO_M  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# How much longer than it is a street may seem: quiet ones are preferred. Others aren't walked on.
COST = {"footway": 1, "path": 1, "pedestrian": 1, "track": 1, "living_street": 1, "bridleway": 1, "steps": 1.05, "residential": 1.1,
        "cycleway": 1.1, "unclassified": 1.15, "service": 1.25, "tertiary": 1.3, "secondary": 1.5, "primary": 1.7}
CLOSED = {"no", "private", "customers", "permit", "military"}
FOOT = {"yes", "designated", "permissive", "official"}
STEP = 10        # m between samples of the profile
CLIMB = 3        # m, smaller ups and downs don't count as climbing


def public(tags):
    """Whether everyone may walk there."""
    if tags["highway"] not in COST or tags.get("foot") in CLOSED | {"use_sidepath"}:
        return False
    return tags.get("access") not in CLOSED or tags.get("foot") in FOOT


class Heights:
    """TINITALY's heights (INGV, CC BY 4.0), a 10 m grid in EPSG:32632."""
    def __init__(self, path):
        im = Image.open(path)
        t = im.tag_v2[34264]
        self.z, self.cell, self.e0, self.n0 = np.array(im).astype(float), t[0], t[3], t[7]
        self.z[self.z < -100] = 0  # the sea has no heights
        self.to_utm = Transformer.from_crs(TO_M.target_crs, 32632, always_xy=True)

    def at(self, x, y, z=None):
        e, n = self.to_utm.transform(np.atleast_1d(x), np.atleast_1d(y))
        return map_coordinates(self.z if z is None else z, [(self.n0 - n) / self.cell - .5, (e - self.e0) / self.cell - .5],
                               order=1, mode="nearest")


def ride(osm, a, b):
    """The funicular's line between the places nearest to a and b, without them."""
    graph, at = {}, {}
    for w in load(osm, "funicular"):
        for n, p in zip(w["nodes"], way(w)):
            at[n] = p
        for m, n in zip(w["nodes"], w["nodes"][1:]):
            d = math.dist(at[m], at[n])
            graph.setdefault(m, []).append((n, d, w["id"], d))
            graph.setdefault(n, []).append((m, d, w["id"], d))
    a, b = (min(graph, key=lambda n: math.dist(at[n], p)) for p in (a, b))
    return [at[a]] + [at[n] for n, _ in shortest(graph, a, b)]


def network(paths):
    """The public ways as a graph, without parts that don't connect: node -> [(node, m, way id, cost)]; and the nodes' places."""
    graph, at = {}, {}
    for w in paths:
        if not public(w["tags"]):
            continue
        for n, p in zip(w["nodes"], way(w)):
            at[n] = p
        for a, b in zip(w["nodes"], w["nodes"][1:]):
            d = math.dist(at[a], at[b])
            graph.setdefault(a, []).append((b, d, w["id"], d * COST[w["tags"]["highway"]]))
            graph.setdefault(b, []).append((a, d, w["id"], d * COST[w["tags"]["highway"]]))
    seen, best = set(), []
    for s in graph:
        if s not in seen:
            part = [s]
            seen.add(s)
            for n in part:
                for m, *_ in graph[n]:
                    if m not in seen:
                        seen.add(m)
                        part.append(m)
            best = max(best, part, key=len)
    return {n: graph[n] for n in best}, at


def shortest(graph, a, b):
    """The cheapest way: [(node, way id that leads there)], without the start."""
    dist, prev, todo = {a: 0}, {}, [(0, a)]
    while todo:
        d, n = heapq.heappop(todo)
        if n == b:
            break
        if d > dist[n]:
            continue
        for m, _, w, c in graph[n]:
            if d + c < dist.get(m, math.inf):
                dist[m], prev[m] = d + c, (n, w)
                heapq.heappush(todo, (d + c, m))
    out = []
    while b != a:
        n, w = prev[b]
        out.append((b, w))
        b = n
    return out[::-1]


def climbing(h):
    """Metres uphill, without ups and downs smaller than CLIMB."""
    up, low, high = 0, h[0], h[0]
    for v in h:
        if v > high:
            high = v
        elif high - v > CLIMB:  # it goes down again: count the climb that ended here
            up += high - low if high - low > CLIMB else 0
            low = high = v
        if v < low:
            low = high = v
    return up + (high - low if high - low > CLIMB else 0)


def walk(sheet):
    """The walk: xy (points in m), at (m along it, per point), street (the way that leads to each point), marks (its
    points from the JSON with their place, m and height), and the profile s, h. rides: where it goes by funicular (from m, to m),
    to a point with "ride" in the JSON; foot and climb leave that out. "follow" in the JSON names a marked trail to prefer."""
    data = json.loads((ROOT / f"assets/walks/{sheet}.json").read_text())
    osm = ROOT / data["osm"]
    paths = load(osm, "paths")
    graph, at = network(paths)
    ids = {w["id"]: w["tags"] for w in paths}
    if data.get("follow"):
        trail = {m["ref"] for e in load(osm, "trails") if e["tags"].get("name") == data["follow"] for m in e["members"]}
        graph = {n: [(m, d, w, c * (.5 if w in trail else 1)) for m, d, w, c in v] for n, v in graph.items()}
    stops = [min(graph, key=lambda n: math.dist(at[n], TO_M.transform(p["lon"], p["lat"]))) for p in data["points"]]
    xy, street, marks, rides = [at[stops[0]]], [{}], [0], []
    for a, b, p in zip(stops, stops[1:], data["points"][1:]):
        if p.get("ride"):
            line = ride(osm, at[a], at[b]) + [at[b]]
            rides.append((len(xy) - 1, len(xy) - 1 + len(line)))
            xy += line
            street += [{}] * len(line)
        else:
            for n, w in shortest(graph, a, b):
                xy.append(at[n])
                street.append(ids[w])
        marks.append(len(xy) - 1)
    xy = np.array(xy)
    m = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    heights = Heights(ROOT / data["dem"])
    s = np.arange(0, m[-1] + STEP, STEP).clip(max=m[-1])
    h = gaussian_filter(heights.at(np.interp(s, m, xy[:, 0]), np.interp(s, m, xy[:, 1])), 40 / STEP)
    points = [dict(p, xy=xy[k], at=m[k], height=float(np.interp(m[k], s, h)),
                   off=math.dist(xy[k], TO_M.transform(p["lon"], p["lat"]))) for p, k in zip(data["points"], marks)]
    rides_m = [(m[a], m[b]) for a, b in rides]
    ends = [0, *(v for r in rides_m for v in r), m[-1]]
    on_foot = [h[(s >= a) & (s <= b)] for a, b in zip(ends[::2], ends[1::2])]
    return dict(data=data, osm=osm, heights=heights, xy=xy, at=m, street=street, marks=points, s=s, h=h, rides=rides, rides_m=rides_m,
                foot=m[-1] - sum(b - a for a, b in rides_m), climb=sum(climbing(v) for v in on_foot if len(v)))


def gpx(w):
    """The walk as a track, with its named points as waypoints."""
    ele = np.interp(w["at"], w["s"], w["h"])
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<gpx version="1.1" creator="BimBamBus" xmlns="http://www.topografix.com/GPX/1/1">',
           f'<metadata><name>{escape(w["data"]["title"])}</name><desc>Wege: © OpenStreetMap contributors (ODbL). '
           'Höhen: TINITALY 1.1, INGV (CC BY 4.0).</desc></metadata>']
    for p in w["marks"]:
        if p.get("name"):
            lon, lat = TO_M.transform(*p["xy"], direction="INVERSE")
            out.append(f'<wpt lat="{lat:.6f}" lon="{lon:.6f}"><ele>{p["height"]:.0f}</ele><name>{escape(p["name"])}</name></wpt>')
    out.append(f'<trk><name>{escape(w["data"]["title"])}</name><trkseg>')
    for (x, y), z in zip(w["xy"], ele):
        lon, lat = TO_M.transform(x, y, direction="INVERSE")
        out.append(f'<trkpt lat="{lat:.6f}" lon="{lon:.6f}"><ele>{z:.1f}</ele></trkpt>')
    return "\n".join(out + ["</trkseg></trk></gpx>", ""])


def main():
    sheet = sys.argv[1]
    w = walk(sheet)
    out = ROOT / f"output/firenze-{sheet}.gpx"
    out.parent.mkdir(exist_ok=True)
    out.write_text(gpx(w), encoding="utf-8")
    for p in w["marks"]:
        print(f"{p['at'] / 1000:5.1f} km {p['height']:4.0f} m  {p.get('name', '-')}  ({p['off']:.0f} m from the given point)")
    print(f"{out.name}: {w['foot'] / 1000:.1f} km on foot, {w['climb']:.0f} m uphill, highest {w['h'].max():.0f} m, {len(w['xy'])} points")


if __name__ == "__main__":
    main()
