#!/usr/bin/env python3
"""Extract U-Bahn, tram and bus lines and the Badner Bahn (BB) from GTFS into work/lines/<line>.json.

Usage (from the project folder):
  python3 -I scripts/extract_line.py U4        one or more lines, about 15 s in total
  python3 -I scripts/extract_line.py trams BB  every tram line that runs on REF_DATE, and the Badner Bahn
  python3 -I scripts/extract_line.py buses     every day bus line (not N...) that runs on REF_DATE

For each direction it keeps the shape used by most trips, and the stops of one
trip on that shape. U-Bahn lines use the whole feed. Trams use only the trips
on REF_DATE, because their stops change during the year: line 1 stopped at
Parlament in March and June 2026, but not from mid-September. Buses do the same.
Day bus lines are those called a number and a letter (13A); U2E and ZF aren't.
Replacement services ("Ersatzverkehr" in the long name, such as 26E) are left out.
Lines with branches need a closer look.
"""
import csv
import datetime
import json
import re
import sys
from collections import Counter
from pathlib import Path

GTFS = Path("assets/gtfs")
REF_DATE = "20270112"  # a normal Tuesday in the feed of 2026-12-14 (timetable 2026-12-13 to 2027-12-11)


def rows(name):
    with open(GTFS / name, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def active_services():
    weekday = datetime.datetime.strptime(REF_DATE, "%Y%m%d").strftime("%A").lower()
    active = {c["service_id"] for c in rows("calendar.txt")
              if c[weekday] == "1" and c["start_date"] <= REF_DATE <= c["end_date"]}
    for c in rows("calendar_dates.txt"):
        if c["date"] == REF_DATE:
            (active.add if c["exception_type"] == "1" else active.discard)(c["service_id"])
    return active


def main():
    wanted = sys.argv[1:]
    routes = {}
    for r in rows("routes.txt"):
        name, kind = r["route_short_name"], r["route_type"]
        if r["agency_id"] == "03":  # Wiener Lokalbahnen
            if name == "BB" and "BB" in wanted and kind == "0":
                routes[r["route_id"]] = r
            continue
        day_bus = (kind == "3" and re.fullmatch(r"\d+[A-Z]", name)
                   and "ersatzverkehr" not in r["route_long_name"].lower())
        listed = name in wanted or ("trams" in wanted and kind == "0") or ("buses" in wanted and day_bus)
        if r["agency_id"] == "04" and listed and kind == ("1" if name.startswith("U") else "3" if day_bus else "0"):
            routes[r["route_id"]] = r
    active = active_services()
    count, example = Counter(), {}
    for t in rows("trips.txt"):
        route = routes.get(t["route_id"])
        if route and (route["route_type"] == "1" or t["service_id"] in active):
            key = (route["route_short_name"], t["direction_id"], t["shape_id"])
            count[key] += 1
            example.setdefault(key, t["trip_id"])
    best = {}
    for (line, direction, shape), _ in count.most_common():
        best.setdefault((line, direction), shape)
    missing = set(wanted) - {"trams", "buses"} - {line for line, _ in best}
    if missing:
        sys.exit(f"No trips found for: {', '.join(sorted(missing))}")
    trip_key = {example[line, d, s]: (line, d) for (line, d), s in best.items()}
    shapes = set(best.values())

    points = {s: [] for s in shapes}
    for s in rows("shapes.txt"):
        if s["shape_id"] in shapes:
            points[s["shape_id"]].append(
                (int(s["shape_pt_sequence"]), float(s["shape_pt_lon"]), float(s["shape_pt_lat"])))
    seq = {k: [] for k in best}
    for r in rows("stop_times.txt"):
        if r["trip_id"] in trip_key:
            seq[trip_key[r["trip_id"]]].append((int(r["stop_sequence"]), r["stop_id"]))
    stops = {s["stop_id"]: s for s in rows("stops.txt")}

    color = {r["route_short_name"]: r["route_color"] for r in reversed(list(routes.values()))}
    out = Path("work/lines")
    out.mkdir(parents=True, exist_ok=True)
    for line in sorted({line for line, _ in best}):
        result = {"line": line, "color": "#" + color[line], "directions": {}}
        for d in sorted(d for l, d in best if l == line):
            shape = best[line, d]
            result["directions"][d] = {
                "shape_id": shape,
                "shape": [p[1:] for p in sorted(points[shape])],
                "stops": [{"name": stops[i]["stop_name"], "lon": float(stops[i]["stop_lon"]),
                           "lat": float(stops[i]["stop_lat"])} for _, i in sorted(seq[line, d])],
            }
            print(line, d, shape, len(points[shape]), "points,", len(seq[line, d]), "stops")
        (out / f"{line}.json").write_text(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
