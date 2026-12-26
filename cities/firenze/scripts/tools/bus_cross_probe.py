"""Where bus lines cross the S-Bahn (real routes), with what OSM says about the railway
and the road there. Run from the project folder: python3 -I scripts/tools/bus_cross_probe.py (about 10 s)"""
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

sys.path.insert(0, "scripts")
from pyproj import Transformer  # noqa: E402
from transit.osm import all_buses, area, bus_order, cut_at_city, load, load_sbahn, load_tram, track_level, way  # noqa: E402
from transit.settings import BUS_EXIT, S_LINES  # noqa: E402  (Vienna's: both are city settings)
from transit.trams import tram_route  # noqa: E402
osm = Path("assets/osm/2026-12-01")
city = area(load(osm, "boundary")[0])


def ways(name):
    out = [(LineString(way(e)), e["tags"]) for e in load(osm, name) if len(way(e)) >= 2]
    return out, STRtree([g for g, _ in out])


rails, rail_tree = ways("rail")
roads, road_tree = ways("roads")


def near(tree, items, q, d):
    return [items[i] for i in tree.query(q.buffer(d))]


def describe(tags):
    keys = [k for k in ("bridge", "tunnel", "cutting", "embankment", "layer") if k in tags]
    return ",".join(f"{k}={tags[k]}" for k in keys) or "-"


s_lines = {n: load_sbahn(n, city) for n in S_LINES}
found = {}
for n in all_buses():
    data = load_tram(n)
    if n in BUS_EXIT:
        cut_at_city(data, city)
    line, branches, _ = tram_route(data, None, n)
    for g in [line, *branches]:
        for m in S_LINES:
            v = s_lines[m]
            x = g.intersection(v["line"])
            for q in [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]:
                key = (round(q.x / 30), round(q.y / 30))
                if key not in found:
                    xy = np.array(v["line"].coords)
                    level = v["flags"][int(np.argmin(np.hypot(*(xy - [q.x, q.y]).T)))][1]
                    stop = min(v["stops"], key=lambda s: abs(s[0] - v["line"].project(q)), default=(0, "?"))[1]
                    found[key] = {"q": q, "buses": set(), "s": m, "level": level, "stop": stop, "lines": []}
                found[key]["buses"].add(n)
                found[key]["lines"].append(g)

def level(tags):
    return track_level(tags)


def decide(c):
    """Which is on top, and why."""
    q, s_line, bus_lines = c["q"], s_lines[c["s"]]["line"], c["lines"]
    around = q.buffer(30)
    for g, t in near(rail_tree, rails, q, 30):
        if level(t) > 0 and any(g.intersection(around).intersects(b) for b in bus_lines):
            return "S", "railway bridge over the bus route"
    for g, t in near(road_tree, roads, q, 15):
        if g.intersection(around).intersects(s_line.buffer(15)):
            if level(t) > 0:
                return "bus", f"{t.get('highway')} bridge over the railway"
            if level(t) < 0:
                return "S", f"{t.get('highway')} tunnel under the railway"
    if c["level"] < 0:
        return "bus", "S-Bahn in a tunnel"
    if any(t.get("cutting") not in (None, "no") for _, t in near(rail_tree, rails, q, 20)):
        return "bus", "railway in a cutting"
    if c["level"] > 0:
        return "S", "S-Bahn track higher (nearest point)"
    return None, "unclear"


for k, c in sorted(found.items(), key=lambda kv: (kv[1]["stop"], kv[0])):
    c["top"], c["why"] = decide(c)
    q = c["q"]
    rail = sorted({describe(t) for _, t in near(rail_tree, rails, q, 20)})
    road = sorted({f"{t.get('highway')}:{describe(t)}" for g, t in near(road_tree, roads, q, 15)})
    lon, lat = Transformer.from_crs("+proj=tmerc +lat_0=0 +lon_0=11.25 +k=1 +ellps=WGS84 +units=m", 4326, always_xy=True).transform(q.x, q.y)
    print(f"{c['top'] or '??':<4}{c['why']:<38}{c['stop'][5:] if c['stop'].startswith('Wien ') else c['stop']:<22} {c['s']:<4} level {c['level']:>2}  "
          f"buses {','.join(sorted(c['buses'], key=bus_order)):<16} rail {rail}  road {road}  "
          f"({lat:.5f},{lon:.5f})")
print(len(found), "crossings")
