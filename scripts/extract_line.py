#!/usr/bin/env python3
"""Extract one U-Bahn line from GTFS into work/lines/<line>.json.

Usage (from the project folder): python3 -I scripts/extract_line.py U4

For each direction it keeps the shape used by most trips in the whole feed,
and the stops of one trip on that shape. Good enough for U4, which has a single
shape per direction on 2026-11-10; lines with branches need a closer look.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

GTFS = Path("assets/gtfs")


def rows(name):
    with open(GTFS / name, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def main():
    line = sys.argv[1]
    routes = {r["route_id"]: r for r in rows("routes.txt")
              if r["route_type"] == "1" and r["route_short_name"] == line}
    if not routes:
        sys.exit(f"No U-Bahn line {line}")
    count, example = Counter(), {}
    for t in rows("trips.txt"):
        if t["route_id"] in routes:
            key = (t["direction_id"], t["shape_id"])
            count[key] += 1
            example.setdefault(key, t["trip_id"])
    best = {}
    for (direction, shape), _ in count.most_common():
        best.setdefault(direction, shape)
    trip_dir = {example[d, s]: d for d, s in best.items()}
    shape_dir = {s: d for d, s in best.items()}

    points = {d: [] for d in best}
    for s in rows("shapes.txt"):
        if s["shape_id"] in shape_dir:
            points[shape_dir[s["shape_id"]]].append(
                (int(s["shape_pt_sequence"]), float(s["shape_pt_lon"]), float(s["shape_pt_lat"])))
    seq = {d: [] for d in best}
    for r in rows("stop_times.txt"):
        if r["trip_id"] in trip_dir:
            seq[trip_dir[r["trip_id"]]].append((int(r["stop_sequence"]), r["stop_id"]))
    stops = {s["stop_id"]: s for s in rows("stops.txt")}

    result = {"line": line, "color": "#" + next(iter(routes.values()))["route_color"], "directions": {}}
    for d in sorted(best):
        result["directions"][d] = {
            "shape_id": best[d],
            "shape": [p[1:] for p in sorted(points[d])],
            "stops": [{"name": stops[i]["stop_name"], "lon": float(stops[i]["stop_lon"]),
                       "lat": float(stops[i]["stop_lat"])} for _, i in sorted(seq[d])],
        }
        print(d, best[d], len(points[d]), "points,", len(seq[d]), "stops")
    out = Path("work/lines") / f"{line}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
