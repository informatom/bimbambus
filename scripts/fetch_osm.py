#!/usr/bin/env python3
"""Download the OSM layers for the map from Overpass, once per date.

Usage: python3 -I scripts/fetch_osm.py assets/osm/<YYYY-MM-DD> [layer ...]

Each layer becomes <dir>/<layer>.json. Layers already on disk are skipped, so
reruns use the same data. Each download stops at MAX_MB.
"""
import json
import sys
import time
from pathlib import Path

import requests

URL = "https://overpass-api.de/api/interpreter"
HEADERS = {"User-Agent": "transit-map-prototype/0.1"}
MAX_MB = 25
# 109166 is the OSM relation for the city of Vienna.
AREA = "area(3600109166)->.a;"

LAYERS = {
    "boundary": "rel(109166);out geom;",
    "districts": AREA + 'rel(area.a)[boundary=administrative][admin_level=9];out geom;',
    "subway": AREA + 'way(area.a)[railway=subway][!service];out geom;',
    # All tram and Badner Bahn tracks, including the turning loops.
    "tram_tracks": AREA + 'way(area.a)[railway~"^(tram|light_rail)$"];out geom;',
    # S-Bahn route relations (S, S1 ... S80), with their ways (geometry and
    # tunnel/bridge tags) and member nodes (stops and platforms, with names).
    "sbahn": AREA + 'rel(area.a)[route=train][network=VOR][ref~"^S"]->.r;.r out body;'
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
}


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


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    failed = []
    for name in sys.argv[2:] or LAYERS:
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
            failed.append(name)
        time.sleep(3)
    if failed:
        sys.exit("Missing layers: " + ", ".join(failed))


if __name__ == "__main__":
    main()
