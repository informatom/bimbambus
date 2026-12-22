#!/usr/bin/env python3
"""Download the OSM layers for the map from Overpass, once per date.

    python3 -I scripts/fetch_osm.py $PWD/assets/osm/linz-<YYYY-MM-DD> --curl [layer ...]   # the way to start
    python3 -I scripts/fetch_osm.py assets/osm/linz-<YYYY-MM-DD> [layer ...]

Give the folder as a full path with --curl, so that the commands work from any folder (Linz,
2026-12-22: run from the repo's root, curl saved nothing).

--curl downloads nothing: it checks the layers already there and prints one curl command for each
layer that's missing or broken, PAUSE apart, for the user to run (2026-12-21: Overpass refused
several of Claude's requests, 12 s apart; the user's first curl went through, the second got a 502
too, so rerun it for what's missing). Without --curl, the script
downloads them itself. Each layer becomes <dir>/<layer>.json; layers already there are skipped, so
reruns use the same data. Each download stops at MAX_MB.

If Overpass fails for the boundary, the script takes it from the OSM API (relation/<id>/full) and
saves it in Overpass's "out geom" form (needed for Graz on 2026-12-05).
"""
import json
import sys
import time
from pathlib import Path

import requests

URL = "https://overpass-api.de/api/interpreter"
HEADERS = {"User-Agent": "transit-map-prototype/0.1"}
MAX_MB = 25
PAUSE = 5  # s between two requests (user, 2026-12-21; 60 didn't prevent the 502s)
# Linz (2026-12-22): the city (admin_level 6), and the network tag of its S-Bahn relations. Trams and
# trolleybuses are all Linz Linien's (network "OÖVV"); its buses have two network tags, so they're
# chosen by operator. Lines confirmed by the user, 2026-12-22, from OSM's list.
# The map is Linz and Leonding (user, 2026-12-22: "quite a bit of linz's public transport covers
# leonding"): Leonding is relation 86316 (admin_level 8).
RELATION, LEONDING, NETWORK = 86708, 86316, "Oberösterreichischer Verkehrsverbund"
BOX = "(48.19,14.17,48.40,14.43)"  # a little more than the city
AREA = f"(area({3600000000 + RELATION});area({3600000000 + LEONDING});)->.a;"
# The background reaches into Traun too (user, 2026-12-22), where trams 3 and 4 and O-Bus 43 end: found by its
# relation 86724 (admin_level 8). Only the background layers use it; the lines are chosen as before.
TRAUN = 86724
BG_AREA = f"(area({3600000000 + RELATION});area({3600000000 + LEONDING});area({3600000000 + TRAUN});)->.a;"
WITH_WAYS = "->.r;.r out body;way(r.r);out geom;node(r.r);out;"  # relations, their ways, their stops and platforms
LAYERS = {
    # S1 to S4 (ÖBB) and S5, the Lokalbahn (Stern & Hafferl), also outside the city
    "sbahn": AREA + f'rel(area.a)[route=train][network="{NETWORK}"][ref~"^S"]' + WITH_WAYS,
    "boundary": f"rel(id:{RELATION},{LEONDING},{TRAUN});out geom;",
    "districts": AREA + 'rel(area.a)[boundary=administrative][admin_level~"^(9|10)$"];out geom;',
    # Every tram track, the Pöstlingbergbahn's too, including the turning loops
    "tram_tracks": BG_AREA + 'way(area.a)[railway~"^(tram|light_rail)$"];out geom;',
    # Trams 1, 2, 3, 4 and 50 (the Pöstlingbergbahn); the night tram N82 is left out later
    "tram_routes": AREA + 'rel(area.a)[route=tram]' + WITH_WAYS,
    # Main-line and Lokalbahn tracks (no sidings) and stations
    "rail": BG_AREA + '(way(area.a)[railway=rail][!service];way(area.a)[railway=construction][construction=rail][!service];'
                   'node(area.a)[railway~"^(station|halt)$"];);out geom;',
    "water": BG_AREA + '(way(area.a)[natural=water];rel(area.a)[natural=water];);out geom;',
    "green": BG_AREA + '(way(area.a)[landuse=forest];rel(area.a)[landuse=forest];'
                    'way(area.a)[natural=wood];rel(area.a)[natural=wood];'
                    'way(area.a)[leisure=park];rel(area.a)[leisure=park];);out geom;',
    "roads": BG_AREA + 'way(area.a)[highway~"^(motorway|trunk|primary|secondary)$"];out geom;',
    # Trolleybuses 41, 43, 45, 46
    "obus_routes": AREA + 'rel(area.a)[route=trolleybus]' + WITH_WAYS,
    # Every road with trolley wires, also a little outside the city: the turning loops, which the routes lack
    "obus_wires": f"way[trolley_wire=yes][highway]{BOX};out geom;",
    # Linz Linien's buses as on its own map (user, 2026-12-22): two digits, 33a, and the district
    # lines ("Stadtteillinien") 101-108, 150, 191, 192, 194; the rail replacement buses (600, 603)
    # and the night bus N83 are left out.
    "bus_routes": AREA + 'rel(area.a)[route=bus][operator~"^Linz ?Linien"][ref~"^([0-9]{2}[a-z]?|1[0-9]{2})$"]' + WITH_WAYS,
}


def ask(query):
    return "[out:json][timeout:120];" + query


def problem(path):
    """What's wrong with a downloaded layer, or None. Overpass reports timeouts in "remark" with
    HTTP 200 and partial data."""
    try:
        data = json.loads(path.read_text())
    except ValueError:
        return "not JSON"
    return data.get("remark") or (None if data.get("elements") else "no elements")


def print_curl(out, names):
    """A curl command for each layer that's missing or broken, with PAUSE between them."""
    todo = []
    for name in names:
        path = out / f"{name}.json"
        wrong = problem(path) if path.exists() else "missing"
        print(f"# {name}: {wrong or f'fine, {path.stat().st_size / 1e6:.1f} MB'}")
        if wrong:
            todo.append(f"curl -f --max-time 180 --create-dirs -A '{HEADERS['User-Agent']}' -o {path} \\\n"
                        f"  -w '{name}: HTTP %{{http_code}}, %{{size_download}} bytes\\n' \\\n"
                        f"  --data-urlencode 'data={ask(LAYERS[name])}' \\\n  {URL}")
    print(f"\nsleep {PAUSE}\n".join(todo))


def fetch(query):
    with requests.post(URL, data={"data": ask(query)},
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
    curl = "--curl" in args
    args = [a for a in args if a != "--curl"]
    out = Path(args[0])
    if curl:
        return print_curl(out, args[1:] or LAYERS)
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
                    parts = [json.loads(fetch_boundary(rel)[0]) for rel in (RELATION, LEONDING, TRAUN)]
                    data = dict(parts[0], elements=[e for d in parts for e in d["elements"]])
                    raw, n = json.dumps(data).encode(), sum(len(e["members"]) for e in data["elements"])
                    path.write_bytes(raw)
                    print(f"{name}: {n} members from the OSM API, {len(raw) / 1e6:.1f} MB", flush=True)
                except (requests.RequestException, StopIteration, KeyError) as e:
                    print(f"{name}: OSM API failed too: {e}", flush=True)
                    failed.append(name)
        time.sleep(PAUSE)
    if failed:
        sys.exit("Missing layers: " + ", ".join(failed))


if __name__ == "__main__":
    main()
