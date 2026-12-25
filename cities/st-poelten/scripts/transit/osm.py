"""Loading the data: OSM layers, the lines from extract_line.py and extract_sbahn.py."""
import json
import re
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, substring, unary_union

from transit import settings as S
from transit.geometry import smooth
from transit.settings import *  # noqa: F403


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


def track_level(tags):
    """Which level an OSM track is on: its layer, or 1 on a bridge and -1 in a tunnel."""
    try:
        return int(tags["layer"])
    except (KeyError, ValueError):
        return 1 if tags.get("bridge") not in (None, "no") else -1 if tags.get("tunnel") not in (None, "no") else 0


class Ways:
    """OSM ways of a layer with their tags, and a tree to find those near a point."""
    def __init__(self, osm, name):
        self.items = [(LineString(way(e)), e["tags"]) for e in load(osm, name) if len(way(e)) >= 2]
        self.tree = shapely.STRtree([g for g, _ in self.items])

    def near(self, q, d):
        return [self.items[i] for i in self.tree.query(q.buffer(d))]


def drawn_rails(osm, tunnel=False):
    """The railway tracks in the background (none without RAIL_BACKGROUND): those in tunnels or the others."""
    return [LineString(way(e)) for e in load(osm, "rail") if e["tags"].get("railway") in ("rail", "narrow_gauge")
            and len(way(e)) >= 2 and (e["tags"].get("tunnel") == "yes") == tunnel] if S.RAIL_BACKGROUND else []


def load_tram(n, folder=None):
    """A tram line with its directions as lines in metres, cut off and renamed as set above.
    folder: where the line is, if not in LINES_DIR (buses: BUS_DIR)."""
    data = json.loads(Path(folder or S.LINES_DIR, f"{n}.json").read_text())
    for d, v in data["directions"].items():
        v["line"] = LineString(metres(v["shape"]))
        names = [s["name"] for s in v["stops"]]
        if n in CUT:
            i = names.index(CUT[n])
            at = v["line"].project(Point(metres([(v["stops"][i]["lon"], v["stops"][i]["lat"])])[0]))
            if names[0] == "Oper":
                v["line"], v["stops"] = substring(v["line"], 0, at), v["stops"][:i + 1]
            else:
                v["line"], v["stops"] = substring(v["line"], at, v["line"].length), v["stops"][i:]
        for s in v["stops"]:
            s["name"] = STOP_ALIAS.get((n, s["name"]), s["name"])
    return data


def out_to(line, a, b, points):
    """The stretch a to b of the line, longer if needed to reach each of these points."""
    at = [line.project(p) for p in points]
    return min([a, *at]), max([b, *at])


def load_sbahn(n, city):
    """An S-Bahn line in the city: both directions averaged where they're close,
    smoothed and cut off at the city limits. Returns its line, the track's
    (tunnel, level, closed) at each vertex, its stops as (position, name, distance
    from the line), and where it leaves the city ([at start, at end], with the
    destination there or None)."""
    data = json.loads(Path(S.LINES_DIR, f"{n}.json").read_text())
    near = city.buffer(500)
    dirs, segs, attrs = [], [], []

    def span(g, zone):
        """From where g first enters the zone to where it last leaves it (a line can
        leave the city for a while, as S1 between Leopoldau and Süßenbrunn)."""
        inside = g.intersection(zone)
        parts = [p for p in getattr(inside, "geoms", [inside]) if p.length > S_OUTSIDE_MIN]
        at = [g.project(Point(p.coords[k])) for p in parts for k in (0, -1)]
        return min(at), max(at), len(parts)

    for d in data["directions"].values():
        g = LineString(d["coords"])
        a, b, _ = span(g, near)
        dirs.append((d, substring(g, a, b)))
        c = d["coords"]
        for i in range(len(c) - 1):
            seg = LineString([c[i], c[i + 1]])
            if seg.intersects(near):
                segs.append(seg)
                attrs.append((d["tunnel"][i], d["level"][i], d["closed"][i]))
    (d0, g0), (_, g1) = dirs
    # Averaged where they're close. Where they're further apart, the shorter of the
    # two: at a flyover, one direction loops under the other line (S2 and S7 at Süßenbrunn).
    count = max(round(g0.length / STEP), 1)
    samples = [g0.interpolate(i / count, normalized=True) for i in range(count + 1)]
    near1 = [g1.interpolate(g1.project(p)) for p in samples]
    apart = [p.distance(q) > S_APART for p, q in zip(samples, near1)]
    pts, i = [], 0
    while i <= count:
        if not apart[i]:
            p, q = samples[i], near1[i]
            pts.append(((p.x + q.x) / 2, (p.y + q.y) / 2))
            i += 1
            continue
        j = i
        while j <= count and apart[j]:
            j += 1
        s, e = max(i - 1, 0), min(j, count)
        ts, te = g1.project(samples[s]), g1.project(samples[e])
        if 0 < abs(te - ts) < (e - s) * g0.length / count - STEP:
            k = max(round(abs(te - ts) / STEP), 1)
            pts += [(q.x, q.y) for q in (g1.interpolate(x) for x in np.linspace(ts, te, k + 1)[1:-1])]
        else:
            pts += [(p.x, p.y) for p in samples[i:j]]
        i = j
    full = smooth(pts)
    a, b, pieces = span(full, city)
    kept = [Point(s["x"], s["y"]) for d, _ in dirs for s in d["stops"] if s["name"] in S.S_OUTSIDE]
    a, b = out_to(full, a, b, kept)  # stations outside the limits that are drawn anyway
    line = substring(full, a, b)
    nearest = shapely.STRtree(segs).nearest([Point(c) for c in line.coords])
    flags = [attrs[k] for k in nearest]
    by_name, zone = {}, city.buffer(50)
    for d, _ in dirs:
        for s in d["stops"]:
            p = Point(s["x"], s["y"])
            if zone.contains(p) or s["name"] in S.S_OUTSIDE:
                by_name.setdefault(s["name"], []).append(p)
    stops = []
    for name, ps in by_name.items():
        p = Point(sum(q.x for q in ps) / len(ps), sum(q.y for q in ps) / len(ps))
        stops.append((line.project(p), name, p.distance(line)))
    exits = [d0["from"] if a > 1 else None, d0["to"] if b < full.length - 1 else None]
    return {"line": line, "flags": flags, "stops": sorted(stops), "exits": exits, "pieces": pieces}


def runs_inside(line, city):
    """Where the line runs inside the city, as (start, end) along it. Segment by segment, as
    shapely's intersection splits a line where it comes back on itself (O-Bus 5 turns into
    Birkensiedlung and out again on the same road, 2026-12-21)."""
    runs, at, xy = [], 0.0, list(line.coords)
    for p, q in zip(xy, xy[1:]):
        seg = LineString([p, q])
        inside = seg.intersection(city)
        for g in getattr(inside, "geoms", [inside]):
            if g.geom_type != "LineString" or not g.length:
                continue
            a, b = sorted(at + seg.project(Point(g.coords[k])) for k in (0, -1))
            if runs and a - runs[-1][1] < 0.1:
                runs[-1][1] = b
            else:
                runs.append([a, b])
        at += seg.length
    return [tuple(r) for r in runs]


def cut_at_city(data, city):
    """Cut each direction of a line where it leaves the city, keeping its longest piece
    inside and the stops there. Returns, per direction, whether its start and end were cut."""
    cut = {}
    for d, v in data["directions"].items():
        a, b = max(runs_inside(v["line"], city), key=lambda r: r[1] - r[0])
        cut[d] = (a > 1, b < v["line"].length - 1)
        v["line"] = substring(v["line"], a, b)
        v["stops"] = [s for s in v["stops"] if city.contains(Point(metres([(s["lon"], s["lat"])])[0]))]
    return cut


def all_buses():
    """All bus lines in the city's bus folder (BUS_DIR) whose name looks like a bus line (BUS_NAME):
    in Vienna what extract_line.py buses wrote, a number and a letter."""
    return sorted((f.stem for f in Path(S.BUS_DIR).glob("*.json") if re.fullmatch(S.BUS_NAME, f.stem)),
                  key=bus_order)


def bus_order(name):
    """By number, then letter: 13A before 13B before 14A; in Graz 31 before 31E."""
    m = re.fullmatch(r"(\d+)(.*)", name)
    if not m:  # a letter (Innsbruck's buses): after the numbers
        return 10 ** 6, name
    return int(m[1]), m[2]


def line_order(name):
    return (0, int(name), "") if name.isdigit() else (1, 0, name)
