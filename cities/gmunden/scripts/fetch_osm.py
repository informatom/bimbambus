#!/usr/bin/env python3
"""Download the OSM layers for the map from Overpass, once per date.

    python3 -I scripts/fetch_osm.py $PWD/assets/osm/innsbruck-<YYYY-MM-DD> --curl [layer ...]   # the way to start
    python3 -I scripts/fetch_osm.py assets/osm/innsbruck-<YYYY-MM-DD> [layer ...]
    python3 -I scripts/fetch_osm.py assets/osm/innsbruck-<YYYY-MM-DD> --sh [layer ...]   # writes work/fetch.sh, which retries in rounds
    python3 -I scripts/fetch_osm.py --overview   # first: the curl command for the list of lines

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
import shlex
import sys
import time
from pathlib import Path

import requests

URL = "https://overpass-api.de/api/interpreter"
# overpass.private.coffee was taken out by the user (2026-12-24); maps.vk.com once sent data from July (Linz),
# so the script checks each file's date.
HOSTS = (URL, "https://maps.vk.com/osm/tools/overpass/api/interpreter")
MAX_DAYS = 2  # older data isn't kept
HEADERS = {"User-Agent": "transit-map-prototype/0.1"}
MAX_MB = 25
PAUSE = 5  # s between two requests (user, 2026-12-21; 60 didn't prevent the 502s)
# The map is Innsbruck and Rum; Völs, Aldrans, Lans, Sistrans, Natters and Mutters are background only (user, 2026-12-24/25). Every line drawn runs
# in Innsbruck, so the lines are looked for there (AREA), the background in all eight (BG_AREA). The lines confirmed by the user
# from OSM's list (--overview): S3, S4, S6; trams 1, 2, 3, 5, 6 and STB; the IVB buses named by a letter, and 2A.
RELATION, NETWORK = 4835169, "Verkehrsverbund Tirol"
AREA = f"area({3600000000 + RELATION})->.a;"
TOWNS = 'rel[boundary=administrative][admin_level=8][name~"^(Rum|Völs|Aldrans|Lans|Sistrans|Natters|Mutters)$"](47.15,11.2,47.35,11.6)'
BG_AREA = f"(rel({RELATION});{TOWNS};);map_to_area->.a;"
# Tags only: Innsbruck's boundary and every line that runs in the city, for the user to choose from.
OVERVIEW = ('rel[boundary=administrative][name="Innsbruck"](47.2,11.3,47.35,11.5)->.c;.c out tags;.c map_to_area->.a;'
            'rel(area.a)[type=route][route~"^(train|light_rail|tram|trolleybus|bus)$"];out tags;')
WITH_WAYS = "->.r;.r out body;way(r.r);out geom;node(r.r);out;"  # relations, their ways, their stops and platforms
LAYERS = {
    "sbahn": AREA + f'rel(area.a)[route=train][network="{NETWORK}"][ref~"^S[0-9]"]' + WITH_WAYS,  # also outside the city
    "boundary": f"(rel({RELATION});{TOWNS};);out geom;",
    "districts": AREA + 'rel(area.a)[boundary=administrative][admin_level~"^(9|10)$"];out geom;',
    # Every tram track, the Stubaitalbahn's too, including the turning loops
    "tram_tracks": BG_AREA + 'way(area.a)[railway~"^(tram|light_rail|narrow_gauge)$"];out geom;',
    "tram_routes": AREA + 'rel(area.a)[route=tram][ref]' + WITH_WAYS,
    # Main-line tracks (no sidings) and stations
    "rail": BG_AREA + '(way(area.a)[railway=rail][!service];way(area.a)[railway=construction][construction=rail][!service];'
                   'node(area.a)[railway~"^(station|halt)$"];);out geom;',
    "water": BG_AREA + '(way(area.a)[natural=water];rel(area.a)[natural=water];);out geom;',
    "green": BG_AREA + '(way(area.a)[landuse=forest];rel(area.a)[landuse=forest];'
                    'way(area.a)[natural=wood];rel(area.a)[natural=wood];'
                    'way(area.a)[leisure=park];rel(area.a)[leisure=park];);out geom;',
    "roads": BG_AREA + 'way(area.a)[highway~"^(motorway|trunk|primary|secondary)$"];out geom;',
    "bus_routes": AREA + f'rel(area.a)[route=bus][network="{NETWORK}"][ref~"^(2A|[ACDFJKMRTW])$"]' + WITH_WAYS,
    # The Hungerburgbahn (user, 2026-12-24): its track and the stations beside it
    "funicular": AREA + 'way(area.a)[railway=funicular]->.w;(.w;node(around.w:60)[name][railway];'
                        'node(around.w:60)[name][public_transport];rel(area.a)[route=funicular];);out geom;',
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


def print_overview():
    """The curl command for the list of lines: tags only, small."""
    path = Path(__file__).resolve().parent.parent / "work" / "overview.json"
    print(f"curl -f --max-time 180 --create-dirs -A '{HEADERS['User-Agent']}' -o {path} \\\n"
          f"  -w 'overview: HTTP %{{http_code}}, %{{size_download}} bytes\\n' \\\n"
          f"  --data-urlencode 'data={ask(OVERVIEW)}' \\\n  {URL}")


def write_script(out, names):
    """work/fetch.sh for the user to run: up to five rounds over the HOSTS, for each layer that isn't there
    yet. A file is kept only if it's at most MAX_DAYS old, has elements and no remark (Overpass reports timeouts there, with HTTP 200)."""
    path = Path(__file__).resolve().parent.parent / "work" / "fetch.sh"
    path.parent.mkdir(exist_ok=True)
    lines = ["#!/usr/bin/env bash", "# Made by scripts/fetch_osm.py --sh. Run it again for what's missing.",
             f"out={shlex.quote(str(out))}", 'mkdir -p "$out"', "", "get() {  # server, layer, query",
             '  local part="$out/$2.part" base', '  rm -f "$part"', '  echo "$2 from $1 ..."',
             f"  curl -sS --max-time 180 -A '{HEADERS['User-Agent']}' -o \"$part\" -w '  HTTP %{{http_code}}, %{{size_download}} bytes\\n' \\",
             '    --data-urlencode "data=$3" "$1"',
             """  base=$(grep -m1 -oE '"timestamp_osm_base": *"[0-9-]{10}' "$part" 2>/dev/null | grep -oE '[0-9-]{10}$')""",
             f"""  if [ -n "$base" ] && [[ "$base" < "$(date -u -d '{MAX_DAYS} days ago' +%F)" ]]; then""",
             '    rm -f "$part"; echo "  $2: data from $base, too old"',
             """  elif [ -n "$base" ] && grep -q '"type"' "$part" && ! grep -q '"remark"' "$part"; then""",
             '    mv "$part" "$out/$2.json"; echo "  $2: fine, data from $base"', "  else",
             '    rm -f "$part"; echo "  $2: not usable, next round"', "  fi", f"  sleep {PAUSE}", "}", "",
             "for round in 1 2 3 4 5; do", "  missing=0", f"  for host in {' '.join(HOSTS)}; do"]
    for name in names:
        lines.append(f'    [ -s "$out/{name}.json" ] || get "$host" {name} {shlex.quote(ask(LAYERS[name]))}')
    lines += ["  done", f"  for layer in {' '.join(names)}; do", '    [ -s "$out/$layer.json" ] || missing=$((missing + 1))', "  done",
              '  if [ "$missing" = 0 ]; then echo "All layers are there."; exit 0; fi',
              '  echo "Round $round: $missing missing"', "done", 'echo "Run it again for the rest."; exit 1', ""]
    path.write_text("\n".join(lines))
    print(f"bash {path}")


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
    if "--overview" in args:
        return print_overview()
    if "--sh" in args:
        args.remove("--sh")
        return write_script(Path(args[0]).resolve(), args[1:] or LAYERS)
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
                    raw, n = fetch_boundary(RELATION)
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
