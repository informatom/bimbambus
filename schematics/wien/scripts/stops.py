#!/usr/bin/env python3
"""Make assets/lines/ from the OSM extract of Vienna's geographic maps: each line's stops, in order.

Usage (from schematics/wien): python3 -I scripts/stops.py ../../cities/wien/assets/osm/2026-12-01

U-Bahn: the extract has no routes, only tracks and stations, so a line's stops are the stations along
its tracks between its two ends. S-Bahn: the stops of OSM's route relations, but only those inside the
city, and in two parts where the Stammstrecke is closed (between CLOSED's stops)."""
import heapq
import json
import math
import sys
from pathlib import Path

from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parent.parent
TO_M = Transformer.from_crs(4326, 31256, always_xy=True)
ENDS = {"U1": ("Leopoldau", "Oberlaa"), "U2": ("Karlsplatz", "Seestadt"), "U3": ("Ottakring", "Simmering"),
        "U4": ("Hütteldorf", "Heiligenstadt"), "U6": ("Siebenhirten", "Floridsdorf")}
CLOSED = [{"Praterstern", "Hauptbahnhof"}, {"Praterstern", "St. Marx"}]  # neighbours in OSM's routes, no trains between them
ACROSS = 40  # m, a line's two tracks aren't always joined in OSM: steps this long lead from one to the other
NEAR = 45  # m from a line's route to its stations; other tracks don't count, as OSM has those of the U2's extension too


def clean(name):
    return name.replace("\u202f", " ").removeprefix("Wien ")


def along_tracks(line, ways, stations):
    """The stations along the line's tracks, from its first end to its last."""
    graph, at = {}, {}
    for w in ways:
        if w["tags"].get("ref") != line:
            continue
        for n, p in zip(w["nodes"], w["geometry"]):
            at[n] = TO_M.transform(p["lon"], p["lat"])
        for a, b in zip(w["nodes"], w["nodes"][1:]):
            d = math.dist(at[a], at[b])
            graph.setdefault(a, []).append((b, d))
            graph.setdefault(b, []).append((a, d))
    ids = list(at)
    tree = STRtree([Point(at[n]) for n in ids])
    for i, j in tree.query(tree.geometries, predicate="dwithin", distance=ACROSS).T:  # to the other track
        if i != j:
            graph[ids[i]].append((ids[j], 3 * math.dist(at[ids[i]], at[ids[j]])))
    where = dict(stations)
    start, end = (min(at, key=lambda n: math.dist(at[n], where[v])) for v in ENDS[line])
    best, before, queue = {start: 0}, {}, [(0, start)]
    while queue:
        d, n = heapq.heappop(queue)
        if n == end:
            break
        for m, step in graph[n]:
            if d + step < best.get(m, math.inf):
                best[m], before[m] = d + step, n
                heapq.heappush(queue, (d + step, m))
    way = [end]
    while way[-1] != start:
        way.append(before[way[-1]])
    route = LineString([at[n] for n in way[::-1]])
    near = {name: route.project(Point(p)) for name, p in stations if route.distance(Point(p)) < NEAR}
    return sorted(near, key=near.get)


def parts(names):
    """A list of stops, cut where the line is closed."""
    out = [[names[0]]]
    for a, b in zip(names, names[1:]):
        if {a, b} in CLOSED:
            out.append([])
        out[-1].append(b)
    return out


def main():
    osm = Path(sys.argv[1])

    def layer(name):
        return json.loads((osm / f"{name}.json").read_text())["elements"]
    lines = {}
    ways = layer("subway")
    stations = [(clean(e["tags"]["name"]), TO_M.transform(e["lon"], e["lat"]))
                for e in layer("rail") if e.get("tags", {}).get("station") == "subway"]
    for line in ENDS:
        names = along_tracks(line, ways, stations)
        lines[line] = [names, names[::-1]]
    rings = []
    for e in layer("boundary"):
        for g in [e.get("geometry")] + [m.get("geometry") for m in e.get("members", [])]:
            if g and isinstance(g, list) and len(g) > 1:
                rings.append(LineString([TO_M.transform(p["lon"], p["lat"]) for p in g]))
    city = unary_union(list(polygonize(unary_union(rings))))
    sbahn = layer("sbahn")
    nodes = {e["id"]: e for e in sbahn if e["type"] == "node"}
    for r in sbahn:
        if r["type"] != "relation" or r["tags"]["ref"] == "S":  # "S" is the Stammstrecke as a whole, not a line
            continue
        stops = [nodes[m["ref"]] for m in r["members"] if m["type"] == "node" and m["role"].startswith("stop")]
        names = [clean(e["tags"]["name"]) for e in stops if city.contains(Point(TO_M.transform(e["lon"], e["lat"])))]
        lines.setdefault(r["tags"]["ref"], []).extend(parts(names))
    for line, ways_ in sorted(lines.items()):
        data = {"line": line, "source": f"OpenStreetMap, {osm.name}", "directions":
                {str(i): {"stops": [{"name": n} for n in w]} for i, w in enumerate(ways_)}}
        (ROOT / f"assets/lines/{line}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
        print(line, *(f"{len(w)}: {' · '.join(w)}" for w in ways_), sep="\n   ")


if __name__ == "__main__":
    main()
