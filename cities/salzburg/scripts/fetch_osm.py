#!/usr/bin/env python3
"""Download the OSM layers for the map from Overpass, once per date.

Usage: python3 -I scripts/fetch_osm.py assets/osm/<YYYY-MM-DD> [--city graz] [layer ...]

Each layer becomes <dir>/<layer>.json. Layers already on disk are skipped, so
reruns use the same data. Each download stops at MAX_MB. The city is Vienna
unless --city says otherwise (CITIES).

If Overpass fails for the boundary, it comes from the OSM API (relation/<id>/full)
and is saved in Overpass's "out geom" form. On 2026-12-05, overpass-api.de answered
every query for Graz's relation with error 502 (from ../osm-graz).
"""
import json
import sys
import time
from pathlib import Path

import requests

URL = "https://overpass-api.de/api/interpreter"
HEADERS = {"User-Agent": "transit-map-prototype/0.1"}
MAX_MB = 25
# Each city's OSM relation, the network tag of its S-Bahn relations and, where buses come from OSM,
# which bus relations are the city's lines (network, and a pattern for ref).
CITIES = {
    "wien": {"relation": 109166, "sbahn": "VOR"},
    # Graz is a statutory city: the city and the district are one area (admin_level 6).
    # Its city buses have two-digit numbers, with variants such as 31E or 48S (user, 2026-12-20:
    # all of them); regional buses have three digits or X, night buses N.
    "graz": {"relation": 34719, "sbahn": "S-Bahn Steiermark",
             "buses": ("Verkehrsverbund Steiermark", "^[0-9]{2}[A-Z]?$")},
}


def layers(city):
    rel, network = CITIES[city]["relation"], CITIES[city]["sbahn"]
    AREA = f"area({3600000000 + rel})->.a;"
    return {
    "boundary": f"rel({rel});out geom;",
    "districts": AREA + 'rel(area.a)[boundary=administrative][admin_level=9];out geom;',
    "subway": AREA + 'way(area.a)[railway=subway][!service];out geom;',
    # All tram and Badner Bahn tracks, including the turning loops.
    "tram_tracks": AREA + 'way(area.a)[railway~"^(tram|light_rail)$"];out geom;',
    # Tram route relations with a member in the city, with all their ways and member nodes
    # (stops and platforms, with names): Graz's trams, from OSM (extract_osm_routes.py).
    "tram_routes": AREA + 'rel(area.a)[route=tram]->.r;.r out body;way(r.r);out geom;node(r.r);out;',
    # S-Bahn route relations (S, S1 ... S80), with their ways (geometry and
    # tunnel/bridge tags) and member nodes (stops and platforms, with names).
    "sbahn": AREA + f'rel(area.a)[route=train][network="{network}"][ref~"^S"]->.r;.r out body;'
                    'way(r.r);out geom;node(r.r);out;',
    # Main-line tracks (no sidings) and stations, to fill in the closed Stammstrecke.
    # While it's being repaired, its tracks are tagged railway=construction.
    "rail": AREA + '(way(area.a)[railway=rail][!service];way(area.a)[railway=construction][construction=rail][!service];'
                   'node(area.a)[railway~"^(station|halt)$"];);out geom;',
    "water": AREA + '(way(area.a)[natural=water];rel(area.a)[natural=water];);out geom;',
    "green": AREA + '(way(area.a)[landuse=forest];rel(area.a)[landuse=forest];'
                    'way(area.a)[natural=wood];rel(area.a)[natural=wood];'
                    'way(area.a)[leisure=park];rel(area.a)[leisure=park];);out geom;',
    "roads": AREA + 'way(area.a)[highway~"^(motorway|trunk|primary|secondary)$"];out geom;',
    } | ({  # the city's bus route relations, as tram_routes (extract_osm_routes.py ... bus)
    "bus_routes": AREA + f'rel(area.a)[route=bus][network="{buses[0]}"][ref~"{buses[1]}"]->.r;.r out body;'
                         'way(r.r);out geom;node(r.r);out;',
    } if (buses := CITIES[city].get("buses")) else {})


def fetch(query):
    with requests.post(URL, data={"data": "[out:json][timeout:120];" + query},
                       headers=HEADERS, stream=True, timeout=150) as r:
        r.raise_for_status()
        buf = bytearray()
        for chunk in r.iter_content(1 << 16):
            buf += chunk
            if len(buf) > MAX_MB * 1_000_000:
                raise RuntimeError(f"larger than {MAX_MB} MB, stopped")
    data = json.loads(buf)
    # Overpass reports timeouts in "remark" with HTTP 200 and partial data.
    if "remark" in data:
        raise RuntimeError(data["remark"])
    if not data["elements"]:
        raise RuntimeError("no elements returned")
    return bytes(buf), len(data["elements"])


def fetch_boundary(rel):
    """The city relation from the OSM API, with each way's geometry, like Overpass's out geom."""
    r = requests.get(f"https://api.openstreetmap.org/api/0.6/relation/{rel}/full.json", headers=HEADERS, timeout=120)
    r.raise_for_status()
    elements = r.json()["elements"]
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    ways = {e["id"]: e for e in elements if e["type"] == "way"}
    city = next(e for e in elements if e["type"] == "relation" and e["id"] == rel)
    members = []
    for m in city["members"]:
        if m["type"] == "way":
            m = dict(m, geometry=[{"lat": nodes[n]["lat"], "lon": nodes[n]["lon"]} for n in ways[m["ref"]]["nodes"]])
        members.append(m)
    data = {"generator": f"api.openstreetmap.org relation/{rel}/full, as Overpass out geom",
            "elements": [{"type": "relation", "id": rel, "members": members, "tags": city["tags"]}]}
    return json.dumps(data).encode(), len(members)


def main():
    args = sys.argv[1:]
    city = "wien"
    if "--city" in args:
        i = args.index("--city")
        city = args[i + 1]
        del args[i:i + 2]
    LAYERS = layers(city)
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    failed = []
    for name in args[1:] or LAYERS:
        query = LAYERS[name]
        path = out / f"{name}.json"
        if path.exists():
            print(f"{name}: already there")
            continue
        for attempt in range(2):
            try:
                raw, n = fetch(query)
                path.write_bytes(raw)
                print(f"{name}: {n} elements, {len(raw) / 1e6:.1f} MB", flush=True)
                break
            except (requests.RequestException, RuntimeError, ValueError) as e:
                print(f"{name}: attempt {attempt + 1} failed: {e}", flush=True)
                time.sleep(15)
        else:
            if name != "boundary":
                failed.append(name)
            else:
                try:
                    raw, n = fetch_boundary(CITIES[city]["relation"])
                    path.write_bytes(raw)
                    print(f"{name}: {n} members from the OSM API, {len(raw) / 1e6:.1f} MB", flush=True)
                except (requests.RequestException, StopIteration, KeyError) as e:
                    print(f"{name}: OSM API failed too: {e}", flush=True)
                    failed.append(name)
        time.sleep(3)
    if failed:
        sys.exit("Missing layers: " + ", ".join(failed))


if __name__ == "__main__":
    main()
