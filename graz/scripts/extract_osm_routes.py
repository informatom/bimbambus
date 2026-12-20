#!/usr/bin/env python3
"""Extract tram or bus lines from OSM's route relations, for a city without a GTFS feed here (Graz).

Usage (from the project folder):
  python3 -I scripts/extract_osm_routes.py assets/osm/graz-<YYYY-MM-DD> work/lines-graz [line ...]
  python3 -I scripts/extract_osm_routes.py assets/osm/graz-<YYYY-MM-DD> work/lines-graz/bus bus [line ...]

Needs the layer tram_routes or bus_routes (fetch_osm.py ... --city graz tram_routes bus_routes).
Writes OUT/<line>.json
in the form extract_line.py writes from GTFS: for each direction, the route as lon/lat points from
the first to the last stop, and the stops in order. So a GTFS extract can replace it later without
changing anything else. Adapted from ../osm-graz/scripts/extract_osm.py (2026-12-05), where these
rules were decided; nothing is read from there.

Each relation's ways are chained by their ends, starting at the first stop (some relations list
ways out of order). A tram line has two directions: its two relations, or the two in MAIN.
Bus lines often have more (school trips, "via" variants: Graz 81 has 23), so a bus line's two
directions are the pair of opposite relations (A => B and B => A) that are plain ("A => B", without
"(via ...)"), then without gaps, then longest; a line without such a pair is drawn one way, along its
best relation (Graz 48S). Each choice is listed. Bus routes are found stop to stop along the
relation's ways (bus_route()), as their order in OSM can't be relied on."""
import heapq
import json
import math
import re
import sys
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import substring

TO_M = Transformer.from_crs(4326, 31256, always_xy=True)
TO_LL = Transformer.from_crs(31256, 4326, always_xy=True)
# Lines with more than two relations: the two to use (direction 0, direction 1).
# Graz 6: since 2026-11-28 it ends at Schulzentrum St. Peter; it runs on to Sankt Peter only in
# the morning (relations 27223 and 962028, "Morgenverstärker"), which isn't drawn.
# Graz bus 48: OSM has no plain pair; the weekday route (user, 2026-12-20): to Thal via Winkelstraße,
# back via Thaler See ("Werktag").
MAIN = {"6": (22234297, 22234298), "48": (975869, 1753717)}
# Lines that run on a shorter route than in OSM: (last stop now, the end left out).
# Graz 1: ends at Hilmteich/Botanischer Garten while its line to Mariatrost is rebuilt; bus E1
# runs on to Mariatrost and isn't drawn (user, from Graz Linien's website, 2026-12-05).
# There, the loop rejoins the line south of the stop on the track from Mariatrost, so trams
# leaving don't pass that stop: the leaving direction is drawn from its next stop on, and its
# first stop is put at the arriving direction's last stop (one dot); turning_loop() builds the
# way round from there.
SHORTENED = {"1": ("Hilmteich/Botanischer Garten", "Mariatrost")}
# Parts of stop names left out: "/tim" (also " / tim") is a mobility point at the stop (Graz).
NAME_DROP = re.compile(r"\s*/\s*tim\b")


def clean(name):
    return NAME_DROP.sub("", name)


def ends(rel):
    """Where the relation starts and ends: its from and to tags, else its name ("Bus 30: A => B")."""
    t = rel["tags"]
    if t.get("from") and t.get("to"):
        return t["from"].strip(), t["to"].strip()
    parts = [v.strip() for v in t.get("name", "").split(":", 1)[-1].split("=>")]
    return parts[0], re.sub(r"\s*\(.*\)$", "", parts[-1])


def stop_nodes(rel, nodes):
    """The relation's stops in order: its stop positions, or its platforms if it has none."""
    for role in ("stop", "platform"):
        found = [nodes[m["ref"]] for m in rel["members"] if m["type"] == "node" and m["role"].startswith(role)
                 and m["ref"] in nodes and "name" in nodes[m["ref"]].get("tags", {})]
        if found:
            return found
    return []


def chain(rel, ways, first_stop):
    """The relation's ways joined end to end, as a list of points (lon, lat): the way through
    the first stop, then each time an unused way that starts or ends where the chain ends."""
    members = [m["ref"] for m in rel["members"] if m["type"] == "way" and m["role"] in ("", "forward", "backward")
               and m["ref"] in ways]
    start = next((k for k, ref in enumerate(members) if first_stop in ways[ref]["nodes"]), 0)
    if first_stop not in ways[members[start]]["nodes"]:  # a platform beside the road: start at the first way
        first_stop = None
    used = {start}
    ids = ways[members[start]]["nodes"]
    # The first way runs towards the rest of the route: away from the first stop if that's at
    # one of its ends, else towards the next way in the relation.
    rest = [ways[members[k]]["nodes"] for k in range(len(members)) if k != start]
    joined_at_end = any(ids[-1] in (r[0], r[-1]) for r in rest)
    nodes = list(ids if joined_at_end else ids[::-1])
    pts = [(p["lon"], p["lat"]) for p in ways[members[start]]["geometry"]]
    pts = pts if joined_at_end else pts[::-1]
    if first_stop is not None and ids.index(first_stop) not in (0, len(ids) - 1):  # inside the first way: start there
        i = nodes.index(first_stop)
        nodes, pts = nodes[i:], pts[i:]
    moved = 0
    while len(used) < len(members):
        k = next((k for k in range(len(members)) if k not in used
                  and nodes[-1] in (ways[members[k]]["nodes"][0], ways[members[k]]["nodes"][-1])), None)
        if k is None:
            raise ValueError(f"{rel['tags'].get('name')}: gap after {len(used)} of {len(members)} ways")
        moved += k != len(used)
        used.add(k)
        ids = ways[members[k]]["nodes"]
        geom = [(p["lon"], p["lat"]) for p in ways[members[k]]["geometry"]]
        if ids[-1] == nodes[-1]:
            ids, geom = ids[::-1], geom[::-1]
        nodes += ids[1:]
        pts += geom[1:]
    if moved:
        print(f"  {rel['tags'].get('name')}: ways not in the relation's order, joined by their ends")
    return pts


def bus_route(rel, ways, stops):
    """For buses: the route from stop to stop, each time the shortest way along the relation's own
    ways, so that their order doesn't matter (some relations list them out of order, enter
    roundabouts halfway or join ways in their middle). One-way streets and roundabouts are driven
    their way unless buses may go both ways (oneway:bus or oneway:psv = no); if that finds nothing,
    either way. A stop beside the road (a platform) counts at the nearest point of the ways. Where
    the ways don't connect, the gap is bridged straight and listed. Returns (points (lon, lat), gaps in m)."""
    members = [ways[m["ref"]] for m in rel["members"] if m["type"] == "way" and m["ref"] in ways
               and m["role"] in ("", "forward", "backward") and "highway" in ways[m["ref"]].get("tags", {})
               and ways[m["ref"]]["tags"]["highway"] != "platform"]
    at, xy, edges, both = {}, {}, {}, {}
    for w in members:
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
            for graph, directed in ((edges, one), (both, False)):
                graph.setdefault(a, {})[b] = d
                if not directed:
                    graph.setdefault(b, {})[a] = d

    def nearest(stop):
        if stop["id"] in xy:
            return stop["id"]
        p = TO_M.transform(stop["lon"], stop["lat"])
        return min(xy, key=lambda n: math.dist(xy[n], p))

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

    if not xy:
        raise ValueError(f"{rel['tags'].get('name')}: no roads")
    seq = [nearest(s) for s in stops]
    path, gaps = [seq[0]], []
    for a, b in zip(seq, seq[1:]):
        if a == b:
            continue
        step = shortest(edges, a, b) or shortest(both, a, b)
        if step is None:
            gaps.append(round(math.dist(xy[a], xy[b])))
            step = [a, b]
        path += step[1:]
    return [at[n] for n in path], gaps


def line_key(line):
    return int(re.match(r"\d+", line)[0]), line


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
    osm, out = Path(args[0]), Path(args[1])
    bus = len(args) > 2 and args[2] == "bus"
    wanted = set(args[3 if bus else 2:])
    el = json.loads((osm / ("bus_routes.json" if bus else "tram_routes.json")).read_text())["elements"]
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
        if bus and len(ids) != 2:
            ids = bus_pair(line, ids, rels, ways, nodes)
        elif len(ids) != 2:
            sys.exit(f"Line {line} has {len(ids)} relations {sorted(by_line[line])}: choose two in MAIN")
        colours = {rels[i]["tags"].get("colour", "").lower() for i in ids}
        if len(colours) > 1 and not bus:  # buses are drawn in one colour anyway
            sys.exit(f"Line {line}: its relations have different colours")
        result = {"line": line, "color": sorted(colours)[0], "directions": {}}
        for d, rid in enumerate(ids):
            rel = rels[rid]
            found = stop_nodes(rel, nodes)
            first = found[0]["id"] if found else None
            stops = [{"name": clean(n["tags"]["name"]), "lon": n["lon"], "lat": n["lat"]} for n in found]
            if bus:
                pts, gaps = bus_route(rel, ways, found)
                if gaps:
                    print(f"  {line} {d}: gaps bridged straight: {gaps} m")
            else:
                pts = chain(rel, ways, first)
            g = LineString([TO_M.transform(*p) for p in pts])
            first_drawn = 0  # the stop where the drawn route starts
            if line in SHORTENED:
                last, gone = SHORTENED[line]
                names = [s["name"] for s in stops]
                i = names.index(last)
                if names[-1] == gone:
                    stops = stops[:i + 1]
                elif names[0] == gone:
                    stops, first_drawn = stops[i:], 1
                else:
                    sys.exit(f"Line {line} doesn't end at {gone}")
                print(f"  {line} {d}: shortened to {last}, without {gone}")
            far = max(g.distance(Point(TO_M.transform(s["lon"], s["lat"]))) for s in stops)
            if bus:  # already from the first stop to the last, and it may pass a place twice
                part = g
            else:
                at = [g.project(Point(TO_M.transform(s["lon"], s["lat"]))) for s in stops]
                if any(b < a for a, b in zip(at, at[1:])):
                    print(f"  {line} {d}: stops not in order along the route")
                part = substring(g, at[first_drawn], at[-1])
            result["directions"][str(d)] = {"relation": rid, "name": rel["tags"]["name"],
                                            "shape": [list(TO_LL.transform(x, y)) for x, y in part.coords],
                                            "stops": stops}
            print(f"{line} {d}: {part.length:.0f} m, {len(stops)} stops, up to {far:.1f} m from the route; "
                  f"{stops[0]['name']} – {stops[-1]['name']}")
        if line in SHORTENED:  # the leaving direction's first stop is where the arriving one stops
            last = SHORTENED[line][0]
            dirs = result["directions"].values()
            arriving = next(v for v in dirs if v["stops"][-1]["name"] == last)
            leaving = next(v for v in dirs if v["stops"][0]["name"] == last)
            leaving["stops"][0] = dict(arriving["stops"][-1])
        (out / f"{line}.json").write_text(json.dumps(result, ensure_ascii=False))
    print("lines:", " ".join(sorted(by_line, key=line_key)))


if __name__ == "__main__":
    main()
