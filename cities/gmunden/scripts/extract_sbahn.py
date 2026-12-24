#!/usr/bin/env python3
"""Extract the S-Bahn lines from OSM's route relations.

Usage (from the project folder): python3 -I scripts/extract_sbahn.py assets/osm/<YYYY-MM-DD> [OUT]

Needs the layers sbahn and rail (fetch_osm.py). Writes OUT/<ref>.json (OUT is work/lines,
or another folder) for every S-Bahn line, with both
directions.

Each direction's ways are chained in the order of the relation. Where the chain
has a gap (the closed central section of the Stammstrecke, which the relations
leave out while it's being repaired), it's filled with the shortest way along
OSM's main-line tracks and marked as closed. Stations on that piece are added as
stops. Every point of the route has the tags of its track: tunnel and level
(the layer tag, or 1 on a bridge and -1 in a tunnel).
"""
import heapq
import json
import math
import sys
from pathlib import Path

from pyproj import Transformer

TO_M = Transformer.from_crs(4326, 31254, always_xy=True)
STATION_NEAR = 60    # m, stations this close to a filled-in piece are its stops
MAX_FILL = 8000      # m, longer gaps are a mistake in the data, not a closure
MAX_BACK = 1000      # m, how far back along the route to look for a way on
MAX_TURN = 45        # degrees, sharper turns between two pieces of track aren't possible
# Only the part of each route in this box (south, west, north, east) counts: the city and about 5 km
# around it (Linz, 2026-12-22: a relation had its ways out of order 15 km outside, with gaps of up to 5 km); the map only shows the S-Bahn inside the city and says where it goes.
# North only to 47.355: beyond it, the S6 to Garmisch came back into the box near Scharnitz, which looked like a gap.
NEAR = (47.16, 11.23, 47.355, 11.54)


# Lines with more than two relations: the two to use (user, 2026-12-24: the farther, better-known ends).
MAIN = {"S3": (3654766, 3654767),  # Innsbruck - Brenner, not only to Steinach
        "S6": (4615671, 3655363)}  # Innsbruck - Garmisch, not only to Scharnitz


# Ends named as people know them, where OSM names another place (as the user decides).
END_NAMES = {"Brennero/Brenner": "Brenner"}  # user, 2026-12-24

# Stations where a line stops although its relation doesn't say so (user, 2026-12-24). Not Unterberg-Stefansbrücke (S3).
EXTRA_STOPS = {"S4": ("Innsbruck Messe",)}


def clean(name):
    """A stop called "... (S-Bahn)" in OSM is the station of that name: one station on the map (Salzburg's Lokalbahn)."""
    name = name.removesuffix(" (S-Bahn)")
    return name.removesuffix("bf") + "bahnhof" if name.endswith("Westbf") else name  # OSM's "Innsbruck Westbf"


def level(tags):
    if "layer" in tags:
        try:
            return int(tags["layer"])
        except ValueError:
            pass
    return 1 if tags.get("bridge") not in (None, "no") else -1 if tags.get("tunnel") not in (None, "no") else 0


def main():
    osm = Path(sys.argv[1])
    sb = json.loads((osm / "sbahn.json").read_text())["elements"]
    rail = json.loads((osm / "rail.json").read_text())["elements"]
    ways = {e["id"]: e for e in sb + rail if e["type"] == "way"}
    # Train stations only; U-Bahn stations are tagged the same way, with station=subway.
    stations = [e for e in rail if e["type"] == "node" and e.get("tags", {}).get("name")
                and e["tags"].get("station") not in ("subway", "light_rail")
                and not e["tags"]["name"].endswith(" CAT")]  # the airport train's own platform
    nodes = {e["id"]: e for e in sb if e["type"] == "node"}

    # Every node of every track, in metres, and the tracks as a network.
    xy, graph, tags_of = {}, {}, {}
    for w in ways.values():
        for nid, p in zip(w["nodes"], w["geometry"]):
            xy[nid] = TO_M.transform(p["lon"], p["lat"])
        for a, b in zip(w["nodes"], w["nodes"][1:]):
            d = math.dist(xy[a], xy[b])
            graph.setdefault(a, []).append((b, d))
            graph.setdefault(b, []).append((a, d))
            tags_of[(a, b)] = tags_of[(b, a)] = w.get("tags", {})

    def turn(a, b, c):
        h1 = math.atan2(xy[b][1] - xy[a][1], xy[b][0] - xy[a][0])
        h2 = math.atan2(xy[c][1] - xy[b][1], xy[c][0] - xy[b][0])
        return abs((h1 - h2 + math.pi) % (2 * math.pi) - math.pi)

    def shortest(a, came_from, goals):
        """Shortest way from node a to one of the goals ({node: node after it}), without
        sharp turns (a train can't turn back at a switch), also not at a or at the goal.
        came_from is the node before a. Returns (cost, nodes) or None."""
        queue, done = [(0, a, came_from, None)], {}
        while queue:
            cost, n, prev, state = heapq.heappop(queue)
            if (n, prev) in done:
                continue
            done[(n, prev)] = state
            if n in goals and prev is not None and turn(prev, n, goals[n]) < math.radians(MAX_TURN):
                path, key = [], (n, prev)
                while key is not None:
                    path.append(key[0])
                    key = done[key]
                return cost, path[::-1]
            if cost > MAX_FILL:
                return None
            for m, d in graph.get(n, ()):
                if m != prev and (prev is None or turn(prev, n, m) < math.radians(MAX_TURN)):
                    heapq.heappush(queue, (cost + d, m, n, (n, prev)))
        return None

    out = {}
    for r in (e for e in sb if e["type"] == "relation"):
        t = r["tags"]
        ref = t["ref"]
        if ref in MAIN and r["id"] not in MAIN[ref]:
            continue
        members = [ways[m["ref"]]["nodes"] for m in r["members"] if m["type"] == "way" and m["role"] == ""
                   and any(NEAR[0] <= g["lat"] <= NEAR[2] and NEAR[1] <= g["lon"] <= NEAR[3] for g in ways[m["ref"]]["geometry"])]
        # Orient each way so that it continues the one before, and join them into
        # pieces without gaps.
        pieces = []
        for i, ids in enumerate(members):
            if i == 0:
                nxt = members[1] if len(members) > 1 else ids
                ids = ids if ids[-1] in (nxt[0], nxt[-1]) else ids[::-1]
                pieces.append(list(ids))
                continue
            last = pieces[-1][-1]
            if ids[-1] == last:
                ids = ids[::-1]
            if ids[0] == last:
                pieces[-1] += ids[1:]
                continue
            # A gap: orient by the way after it, or by distance.
            nxt = members[i + 1] if i + 1 < len(members) else None
            if nxt is not None and ids[0] in (nxt[0], nxt[-1]):
                ids = ids[::-1]
            elif nxt is None and math.dist(xy[ids[-1]], xy[last]) < math.dist(xy[ids[0]], xy[last]):
                ids = ids[::-1]
            pieces.append(list(ids))
        # Fill each gap along the tracks. Where the route now ends, trains turn back
        # (such as on a siding at Praterstern), so the way on may start further back
        # and end further on: what's left out of the route is reported.
        pts, closed, filled = pieces[0], [False] * (len(pieces[0]) - 1), []
        for piece in pieces[1:]:
            ahead, goals = 0, {}
            for j in range(len(piece) - 1):
                goals[piece[j]] = piece[j + 1]
                ahead += math.dist(xy[piece[j]], xy[piece[j + 1]])
                if ahead > MAX_BACK:
                    break
            found, back, cut = None, 0, len(pts)
            while cut > 1 and back <= MAX_BACK:
                found = shortest(pts[cut - 1], pts[cut - 2], goals)
                if found:
                    break
                back += math.dist(xy[pts[cut - 1]], xy[pts[cut - 2]])
                cut -= 1
            if not found:
                sys.exit(f"{t['name']}: gap of {math.dist(xy[pts[-1]], xy[piece[0]]):.0f} m can't be filled")
            cost, path = found
            skip = piece.index(path[-1])
            if back or skip:
                on = sum(math.dist(xy[a], xy[b]) for a, b in zip(piece[:skip], piece[1:skip + 1]))
                print(f"  {t['name']}: left out {back:.0f} m before the gap and {on:.0f} m after it")
            filled.append((cost, path))
            pts, closed = pts[:cut], closed[:cut - 1]
            pts += path[1:]
            closed += [True] * (len(path) - 1)
            rest = piece[skip:]
            pts += rest[1:]
            closed += [False] * (len(rest) - 1)
        flags = [tags_of.get((a, b), {}) for a, b in zip(pts, pts[1:])]
        # flags[i] and closed[i] belong to the segment from point i to i + 1.
        coords = [xy[n] for n in pts]
        stops = []
        for m in r["members"]:
            if m["type"] == "node" and m["role"].startswith("stop") and m["ref"] in nodes:
                n = nodes[m["ref"]]
                if n.get("tags", {}).get("name"):
                    stops.append({"name": clean(n["tags"]["name"]), "x": xy.get(n["id"], TO_M.transform(n["lon"], n["lat"]))})
        names = {s["name"] for s in stops}
        added = []
        for _, path in filled:
            seg = [xy[n] for n in path]
            for st in stations:
                p = TO_M.transform(st["lon"], st["lat"])
                d = min(math.dist(p, q) for q in seg)
                if d <= STATION_NEAR and st["tags"]["name"] not in names:
                    names.add(st["tags"]["name"])
                    stops.append({"name": st["tags"]["name"], "x": p})
                    added.append(st["tags"]["name"])
        for st in stations:  # stops that OSM's relation leaves out
            if st["tags"]["name"] in EXTRA_STOPS.get(ref, ()) and clean(st["tags"]["name"]) not in {s["name"] for s in stops}:
                stops.append({"name": clean(st["tags"]["name"]), "x": TO_M.transform(st["lon"], st["lat"])})
                added.append(st["tags"]["name"])
        # Sort the stops along the route.
        def along(p):
            return min(range(len(coords)), key=lambda i: math.dist(p, coords[i]))
        stops.sort(key=lambda s: along(s["x"]))
        name = t.get("name", "")
        ends = [v.strip() for v in name.split(":", 1)[-1].replace("→", "=>").split("=>")]  # "A => B" or "A → B" (Innsbruck)
        direction = {
            "relation": r["id"], "name": name, "from": END_NAMES.get(ends[0], clean(ends[0])), "to": END_NAMES.get(ends[-1], clean(ends[-1])),
            "coords": [[round(a, 2), round(b, 2)] for a, b in coords],
            "tunnel": [f.get("tunnel") == "yes" for f in flags],  # not building_passage, as at Franz-Josefs-Bahnhof
            "level": [level(f) for f in flags],
            "closed": closed,
            "stops": [{"name": s["name"], "x": round(s["x"][0], 2), "y": round(s["x"][1], 2)} for s in stops],
        }
        line = out.setdefault(ref, {"line": ref, "color": t.get("colour"), "directions": {}})
        line["directions"][str(len(line["directions"]))] = direction
        print(f"{ref:4} {name[:50]:50} {len(coords):5} points, filled: "
              f"{[round(c) for c, _ in filled] or 'none'} m, stations added: {added or 'none'}")
    folder = Path(sys.argv[2] if len(sys.argv) > 2 else "work/lines")
    folder.mkdir(parents=True, exist_ok=True)
    for ref, line in out.items():
        if len(line["directions"]) != 2:
            sys.exit(f"{ref}: {len(line['directions'])} directions")
        (folder / f"{ref}.json").write_text(json.dumps(line, ensure_ascii=False))
    print("lines:", " ".join(sorted(out)))


if __name__ == "__main__":
    main()
