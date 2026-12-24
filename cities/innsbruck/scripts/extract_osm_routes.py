#!/usr/bin/env python3
"""Extract Linz's tram, O-Bus or bus lines from OSM's route relations.

Usage (from the city folder):
  python3 -I scripts/extract_osm_routes.py assets/osm/linz-<YYYY-MM-DD> work/lines tram 1 2 3 4 50
  python3 -I scripts/extract_osm_routes.py assets/osm/linz-<YYYY-MM-DD> work/lines obus [line ...]
  python3 -I scripts/extract_osm_routes.py assets/osm/salzburg-<YYYY-MM-DD> work/lines/bus bus [line ...]

Needs the layer obus_routes or bus_routes (fetch_osm.py). Writes OUT/<line>.json: for each
direction, the route as lon/lat points from the first to the last stop, and the stops in order.

Lines with more than two relations have short runs and variants besides the main route: the two
directions are the pair of opposite relations (A => B and B => A) that are plain ("A => B", without
"(via ...)"), then without gaps, then longest, unless MAIN names a pair; a line without such a pair
is drawn one way, along its best relation. Each choice is listed. Routes are found stop to stop
along the relation's ways (bus_route()), as their order in OSM can't be relied on. The O-Bus runs on
roads too, so its routes are found the same way (in Graz, trams were chained along their tracks)."""
import heapq
import json
import math
import re
import sys
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import LineString, Point

TO_M = Transformer.from_crs(4326, 31256, always_xy=True)
TO_LL = Transformer.from_crs(31256, 4326, always_xy=True)
# Lines with more than two relations where the rule above picks the wrong two: (direction 0, direction 1).
MAIN = {}


def clean(name):
    """Stop names as on the map (Linz, 2026-12-22): without what OSM adds in brackets ("Trauner Kreuzung
    (P+R)", "Neue Heimat (Hauptfahrbahn)"), and without the name of a town outside in front ("Traun
    Stadtfriedhof Linz", as on Linz AG's map). "Hauptplatz Traun" keeps it: Linz has a Hauptplatz too."""
    name = re.sub(r"\s*\([^)]*\)$", "", name)
    for town in ("Linz ", "Traun ", "Pasching "):  # "Linz Fernheizkraftwerk", as the S-Bahn's "Linz Oed"
        name = name.removeprefix(town)
    return name.replace("Sankt ", "St. ")


def ends(rel):
    """Where the relation starts and ends: its from and to tags, else its name ("Bus 30: A => B")."""
    t = rel["tags"]
    if t.get("from") and t.get("to"):
        return t["from"].strip(), t["to"].strip()
    parts = [v.strip() for v in t.get("name", "").split(":", 1)[-1].split("=>")]
    return parts[0], re.sub(r"\s*\(.*\)$", "", parts[-1])


def stop_nodes(rel, nodes):
    """The relation's stops in order: its stop positions or its platforms, whichever names more stops
    (stop positions if as many). Linz's 108 has only its first stop position named, its platforms all."""
    found = [[nodes[m["ref"]] for m in rel["members"] if m["type"] == "node" and m["role"].startswith(role)
              and m["ref"] in nodes and "name" in nodes[m["ref"]].get("tags", {})] for role in ("stop", "platform")]
    return max(found, key=len)


def in_order(stops, last):
    """The stops with those listed after the line's last one put where they make the smallest detour:
    OSM has 11 to Salzburgarena with Karl-Höller-Straße at the very end, so its route went on from the
    terminus, 5 km back (user, 2026-12-21). stops: (name, (x, y)) and anything after that; last: the
    terminus's name. Returns (stops, names of the moved ones)."""
    ends_ = [i for i, s in enumerate(stops) if i and s[0] == last]
    if not ends_:
        return stops, []
    out, late = list(stops[:ends_[-1] + 1]), stops[ends_[-1] + 1:]
    for s in late:
        def detour(i):
            return math.dist(out[i - 1][1], s[1]) + math.dist(s[1], out[i][1]) - math.dist(out[i - 1][1], out[i][1])
        out.insert(min(range(1, len(out)), key=detour), s)
    return out, [s[0] for s in late]


def on_route(tags):
    """A road (O-Bus, bus) or a track (trams, Linz 2026-12-22), not a platform."""
    return tags.get("highway", "platform") != "platform" or tags.get("railway") in ("tram", "light_rail", "narrow_gauge", "rail")


def bus_route(rel, ways, stops, spare=(), borrowed=None):
    """The route from stop to stop, each time the shortest way along the relation's own
    ways, so that their order doesn't matter (some relations list them out of order, enter
    roundabouts halfway or join ways in their middle). One-way streets and roundabouts are driven
    their way unless buses may go both ways (oneway:bus or oneway:psv = no); if that finds nothing,
    either way. A stop beside the road (a platform) counts at the nearest point of the ways. Where
    the ways don't connect, the ways of spare (the members of the line's other relations) are tried,
    either way, and only there (Linz's express buses: one direction's relation doesn't connect on the
    motorway, the other's carriageway is a few metres beside it; their length goes into borrowed);
    else the gap is bridged straight and listed. Returns (points (lon, lat), gaps in m)."""
    def route_ways(ms):
        return [ways[m["ref"]] for m in ms if m["type"] == "way" and m["ref"] in ways
                and m["role"] in ("", "forward", "backward") and on_route(ways[m["ref"]].get("tags", {}))]
    members = route_ways(rel["members"])
    at, xy, edges, both, wider = {}, {}, {}, {}, {}
    for w in members + [None] + route_ways(spare):
        if w is None:  # the rest are spare: only in wider, and stops don't snap to them
            own = set(xy)
            continue
        t = w["tags"]
        one = t.get("oneway") in ("yes", "1", "-1") or t.get("junction") in ("roundabout", "circular")
        if t.get("oneway:bus") == "no" or t.get("oneway:psv") == "no":
            one = False
        ids, geom = w["nodes"], [(p["lon"], p["lat"]) for p in w["geometry"]]
        if t.get("oneway") == "-1":
            ids, geom = ids[::-1], geom[::-1]
        for n, g in zip(ids, geom):
            at[n], xy[n] = g, TO_M.transform(*g)
        for a, b in zip(ids, ids[1:]):
            d = math.dist(xy[a], xy[b])
            for graph, directed in ((edges, one), (both, False), (wider, False)) if w in members else ((wider, False),):
                graph.setdefault(a, {})[b] = d
                if not directed:
                    graph.setdefault(b, {})[a] = d

    def nearest(stop):
        if stop["id"] in own:
            return stop["id"]
        p = TO_M.transform(stop["lon"], stop["lat"])
        return min(own, key=lambda n: math.dist(xy[n], p))

    def shortest(graph, a, b):
        dist, prev, todo = {a: 0}, {}, [(0, a)]
        while todo:
            d, n = heapq.heappop(todo)
            if n == b:
                path = [b]
                while path[-1] != a:
                    path.append(prev[path[-1]])
                return path[::-1]
            if d > dist[n]:
                continue
            for m, e in graph.get(n, {}).items():
                if d + e < dist.get(m, math.inf):
                    dist[m], prev[m] = d + e, n
                    heapq.heappush(todo, (d + e, m))
        return None

    if not own:
        raise ValueError(f"{rel['tags'].get('name')}: no roads")
    seq = [nearest(s) for s in stops]
    path, gaps = [seq[0]], []
    for a, b in zip(seq, seq[1:]):
        if a == b:
            continue
        step = shortest(edges, a, b) or shortest(both, a, b)
        if step is None and spare:
            step = shortest(wider, a, b)
            if step is not None and borrowed is not None:
                borrowed.append(round(sum(math.dist(xy[c], xy[e]) for c, e in zip(step, step[1:]))))
        if step is None:
            gaps.append(round(math.dist(xy[a], xy[b])))
            step = [a, b]
        path += step[1:]
    return [at[n] for n in path], gaps


def line_key(line):
    return int(re.search(r"\d+", line)[0]), line  # N82: the night tram


def bus_pair(line, ids, rels, ways, nodes):
    """The two directions of a bus line with more than two relations (see the top of this file)."""
    # Plain relations first ("A => B", not "(via ...)", "(nicht via ...)" or "A => B => C"), then
    # those without gaps, then the longest: the longest alone would pick detours.
    score = {}
    for i in ids:
        pts, gaps = bus_route(rels[i], ways, stop_nodes(rels[i], nodes))
        plain = "(" not in rels[i]["tags"].get("name", "") and rels[i]["tags"].get("name", "").count("=>") == 1
        score[i] = (plain, -len(gaps), LineString([TO_M.transform(*p) for p in pts]).length)
    pairs = [(tuple(x + y for x, y in zip(score[a], score[b])), a, b) for a in score for b in score
             if a < b and ends(rels[a]) == ends(rels[b])[::-1]]
    chosen = max(pairs)[1:] if pairs else (max(score, key=score.get),)
    print(f"  {line}: {len(ids)} relations, drawn {' and '.join(rels[i]['tags']['name'] for i in chosen)}"
          f"{'' if pairs else ' (one way only)'}")
    return chosen


def main():
    args = sys.argv[1:]
    osm, out, kind = Path(args[0]), Path(args[1]), args[2]
    if kind not in ("tram", "obus", "bus"):
        sys.exit("The third argument is tram, obus or bus")
    wanted = set(args[3:])
    el = json.loads((osm / f"{kind}_routes.json").read_text())["elements"]
    ways = {e["id"]: e for e in el if e["type"] == "way"}
    nodes = {e["id"]: e for e in el if e["type"] == "node"}
    rels = {e["id"]: e for e in el if e["type"] == "relation"}
    by_line = {}
    for r in rels.values():
        by_line.setdefault(r["tags"]["ref"], []).append(r["id"])
    out.mkdir(parents=True, exist_ok=True)
    for line in sorted(by_line, key=line_key):
        if wanted and line not in wanted:
            continue
        ids = MAIN.get(line) or tuple(sorted(by_line[line]))
        if len(ids) != 2:
            ids = bus_pair(line, ids, rels, ways, nodes)
        result = {"line": line, "color": rels[ids[0]]["tags"].get("colour", "").lower(), "directions": {}}
        for d, rid in enumerate(ids):
            rel = rels[rid]
            found, late = in_order([(clean(n["tags"]["name"]), TO_M.transform(n["lon"], n["lat"]), n)
                                    for n in stop_nodes(rel, nodes)], clean(ends(rel)[1]))
            found = [v[2] for v in found]
            if late:
                print(f"  {line} {d}: listed after the last stop, put back in their place: {late}")
            stops = [{"name": clean(n["tags"]["name"]), "lon": n["lon"], "lat": n["lat"]} for n in found]
            borrowed = []
            pts, gaps = bus_route(rel, ways, found, [m for i in by_line[line] if i != rid for m in rels[i]["members"]], borrowed)
            if borrowed:
                print(f"  {line} {d}: not connected, routed along the other relations' ways: {borrowed} m")
            if gaps:
                print(f"  {line} {d}: gaps bridged straight: {gaps} m")
            g = LineString([TO_M.transform(*p) for p in pts])
            far = max(g.distance(Point(TO_M.transform(s["lon"], s["lat"]))) for s in stops)
            result["directions"][str(d)] = {"relation": rid, "name": rel["tags"]["name"],
                                            "shape": [list(TO_LL.transform(x, y)) for x, y in g.coords],
                                            "stops": stops}
            print(f"{line} {d}: {g.length:.0f} m, {len(stops)} stops, up to {far:.1f} m from the route; "
                  f"{stops[0]['name']} – {stops[-1]['name']}")
        (out / f"{line}.json").write_text(json.dumps(result, ensure_ascii=False))
    print("lines:", " ".join(sorted(by_line, key=line_key)))


if __name__ == "__main__":
    main()
