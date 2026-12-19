#!/usr/bin/env python3
"""Extract tram lines from OSM's route relations, for a city without a GTFS feed here (Graz).

Usage (from the project folder):
  python3 -I scripts/extract_tram_osm.py assets/osm/graz-<YYYY-MM-DD> work/lines-graz [line ...]

Needs the layer tram_routes (fetch_osm.py ... --city graz tram_routes). Writes OUT/<line>.json
in the form extract_line.py writes from GTFS: for each direction, the route as lon/lat points from
the first to the last stop, and the stops in order. So a GTFS extract can replace it later without
changing anything else. Adapted from ../osm-graz/scripts/extract_osm.py (2026-12-05), where these
rules were decided; nothing is read from there.

Each relation's ways are chained by their ends, starting at the first stop (some relations list
ways out of order). A line has two directions: its two relations, or the two in MAIN.
"""
import json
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
MAIN = {"6": (22234297, 22234298)}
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


def chain(rel, ways, first_stop):
    """The relation's ways joined end to end, as a list of points (lon, lat): the way through
    the first stop, then each time an unused way that starts or ends where the chain ends."""
    members = [m["ref"] for m in rel["members"] if m["type"] == "way" and m["role"] in ("", "forward", "backward")
               and m["ref"] in ways]
    start = next((k for k, ref in enumerate(members) if first_stop in ways[ref]["nodes"]), 0)
    used = {start}
    ids = ways[members[start]]["nodes"]
    # The first way runs towards the rest of the route: away from the first stop if that's at
    # one of its ends, else towards the next way in the relation.
    rest = [ways[members[k]]["nodes"] for k in range(len(members)) if k != start]
    joined_at_end = any(ids[-1] in (r[0], r[-1]) for r in rest)
    nodes = list(ids if joined_at_end else ids[::-1])
    pts = [(p["lon"], p["lat"]) for p in ways[members[start]]["geometry"]]
    pts = pts if joined_at_end else pts[::-1]
    if ids.index(first_stop) not in (0, len(ids) - 1):  # the stop is inside the first way: start there
        i = nodes.index(first_stop)
        nodes, pts = nodes[i:], pts[i:]
    moved = 0
    while len(used) < len(members):
        k = next((k for k in range(len(members)) if k not in used
                  and nodes[-1] in (ways[members[k]]["nodes"][0], ways[members[k]]["nodes"][-1])), None)
        if k is None:
            sys.exit(f"{rel['tags'].get('name')}: gap after {len(used)} of {len(members)} ways")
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


def main():
    osm, out = Path(sys.argv[1]), Path(sys.argv[2])
    wanted = set(sys.argv[3:])
    el = json.loads((osm / "tram_routes.json").read_text())["elements"]
    ways = {e["id"]: e for e in el if e["type"] == "way"}
    nodes = {e["id"]: e for e in el if e["type"] == "node"}
    rels = {e["id"]: e for e in el if e["type"] == "relation"}
    by_line = {}
    for r in rels.values():
        by_line.setdefault(r["tags"]["ref"], []).append(r["id"])
    out.mkdir(parents=True, exist_ok=True)
    for line in sorted(by_line, key=int):
        if wanted and line not in wanted:
            continue
        ids = MAIN.get(line) or tuple(sorted(by_line[line]))
        if len(ids) != 2:
            sys.exit(f"Line {line} has {len(ids)} relations {sorted(by_line[line])}: choose two in MAIN")
        colours = {rels[i]["tags"].get("colour", "").lower() for i in ids}
        if len(colours) > 1:
            sys.exit(f"Line {line}: its relations have different colours")
        result = {"line": line, "color": colours.pop(), "directions": {}}
        for d, rid in enumerate(ids):
            rel = rels[rid]
            stops, first = [], None
            for m in rel["members"]:
                if m["type"] == "node" and m["role"].startswith("stop") and m["ref"] in nodes:
                    n = nodes[m["ref"]]
                    first = first or n["id"]
                    stops.append({"name": clean(n["tags"]["name"]), "lon": n["lon"], "lat": n["lat"]})
            g = LineString([TO_M.transform(*p) for p in chain(rel, ways, first)])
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
            at = [g.project(Point(TO_M.transform(s["lon"], s["lat"]))) for s in stops]
            far = max(g.distance(Point(TO_M.transform(s["lon"], s["lat"]))) for s in stops)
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
    print("lines:", " ".join(sorted(by_line, key=int)))


if __name__ == "__main__":
    main()
