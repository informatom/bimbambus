#!/usr/bin/env python3
"""Download the OSM layers for the map from Overpass, once per date.

    python3 -I scripts/fetch_osm.py $PWD/assets/osm/firenze-<SHEET>-<YYYY-MM-DD> --curl [layer ...]   # the way to start
    python3 -I scripts/fetch_osm.py assets/osm/firenze-<SHEET>-<YYYY-MM-DD> [layer ...]
    python3 -I scripts/fetch_osm.py assets/osm/firenze-<SHEET>-<YYYY-MM-DD> --sh [layer ...]   # writes work/fetch.sh, which retries in rounds

Give the folder as a full path with --curl, so that the commands work from any folder (Linz,
2026-12-22: run from the repo's root, curl saved nothing).

--curl downloads nothing: it checks the layers already there and prints one curl command for each
layer that's missing or broken, PAUSE apart, for the user to run (2026-12-21: Overpass refused
several of Claude's requests, 12 s apart; the user's first curl went through, the second got a 502
too, so rerun it for what's missing). Without --curl, the script
downloads them itself. Each layer becomes <dir>/<layer>.json; layers already there are skipped, so
reruns use the same data. Each download stops at MAX_MB.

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
MAX_MB = 40
PAUSE = 5  # s between two requests (user, 2026-12-21; 60 didn't prevent the 502s)
# One folder per sheet, cut by the sheet and not by the city limits. box: south, west, north, east, with 400 m or more around
# the paper; the lines that the user confirmed, or for a new sheet those to choose from.
SHEETS = {
    # The overview, about 1:60,000: all of T1 and T2, the buses at the ends of the walks, only the bigger streets; and for its
    # small map of the day trips (region) the main railway lines and the coast from Livorno to Florence.
    "0": dict(box=(43.725, 11.140, 43.832, 11.370), trams="1|2", buses="7|10|14|22", overview=True, region=(43.42, 10.15, 44.02, 11.45)),
    # Along the Arno, from the Ponte all'Indiano to Rovezzano. C1 to C4 are the small buses in the old town, to choose from.
    "1": dict(box=(43.748, 11.180, 43.802, 11.325), trams="1|2", buses="14|C1|C2|C3|C4"),
    # The southern hills, 1:15,000. Trams T1 and T2; the tram lines that aren't open yet are left out (T3.2.1: summer 2027).
    "2": dict(box=(43.738, 11.222, 43.788, 11.276), trams="1|2", buses="12|13|38"),
    # Fiesole, Monte Ceceri, Settignano and down to the Arno, up to 1:20,000. No trams there.
    "3": dict(box=(43.760, 11.274, 43.818, 11.340), trams=None, buses="7|10|14|22|47"),
    # Montecatini Terme with its funicular, Montecatini Alto, Monsummano Alto, Serravalle Pistoiese. All buses, to choose from.
    "4": dict(box=(43.862, 10.755, 43.920, 10.860), trams=None, buses=".*", funicular=True),
    # Livorno: the station, the canals, the seafront to Antignano, the funicular of Montenero. All buses, to choose from.
    "5": dict(box=(43.478, 10.270, 43.572, 10.375), trams=None, buses=".*", funicular=True, coast=True),
}
WITH_WAYS = "->.r;.r out body;way(r.r);out geom;node(r.r);out;"  # relations, their ways, their stops and platforms
AREAS = "forest|orchard|vineyard|meadow|grass|farmland|cemetery|residential|commercial|industrial|retail|railway"
MAY_BE_EMPTY = {"walls", "trails"}  # layers that a sheet may have nothing of


def layers(sheet):
    """The queries for a sheet: layer -> Overpass query."""
    d = SHEETS[sheet]
    BOX = "(%s,%s,%s,%s)" % d["box"]
    out = {
        "tram_routes": f'rel{BOX}[route=tram][ref~"^T({d["trams"]})$"]' + WITH_WAYS,
        "tram_tracks": f"way{BOX}[railway=tram];out geom;",
        "bus_routes": f'rel{BOX}[route=bus][ref~"^({d["buses"]})( [AB])?$"][operator~"Autolinee"]' + WITH_WAYS,
        "rail": f'(way{BOX}[railway=rail][!service];node{BOX}[railway~"^(station|halt)$"];);out geom;',
        "water": f'(way{BOX}[natural=water];rel{BOX}[natural=water];way{BOX}[waterway~"^(river|stream|canal)$"];);out geom;',
        # Every street, path and flight of steps: the walk is routed on them
        "paths": f'way{BOX}[highway][highway!~"^(construction|proposed|platform|elevator|motorway.*)$"];out geom;',
        "green": f'(way{BOX}[natural~"^(wood|scrub)$"];rel{BOX}[natural~"^(wood|scrub)$"];'
                 f'way{BOX}[leisure~"^(park|garden)$"];rel{BOX}[leisure~"^(park|garden)$"];);out geom;',
        "landuse": f'(way{BOX}[landuse~"^({AREAS})$"];rel{BOX}[landuse~"^({AREAS})$"];);out geom;',
        "walls": f'way{BOX}[barrier=city_wall];out geom;',
        # What a walker looks for: views, towers, gates, sights, drinking water, toilets; and the names of the quarters
        "places": f'(nwr{BOX}[tourism~"^(viewpoint|attraction|museum|artwork)$"][name];nwr{BOX}[tourism=viewpoint];'
                  f'nwr{BOX}[historic][name];nwr{BOX}[man_made=tower];nwr{BOX}[amenity=place_of_worship][name];'
                  f'nwr{BOX}[amenity~"^(drinking_water|toilets)$"];node{BOX}[natural=peak];node{BOX}[place];);out tags center;',
    }
    if not d["trams"]:
        del out["tram_routes"], out["tram_tracks"]
    if d.get("overview"):
        out["paths"] = f'way{BOX}[highway~"^(motorway|trunk|primary|secondary|tertiary|unclassified)$"];out geom;'
        out["places"] = f"node{BOX}[place~\"^(city|town|village|suburb)$\"];out;"
        del out["walls"]
        region = "(%s,%s,%s,%s)" % d["region"]
        out["region_rail"] = f"way{region}[railway=rail][usage=main][!service];out geom;"
        out["region_branch"] = f"way{region}[railway=rail][usage=branch][!service];out geom;"  # Prato - Pistoia - Montecatini is one
        out["region_coast"] = f"way{region}[natural=coastline];out geom;"
    if d.get("funicular"):
        out["funicular"] = f"way{BOX}[railway=funicular];out geom;"
        out["trails"] = f"rel{BOX}[route=hiking];out body;"  # which ways the marked trails run on
    if d.get("coast"):
        out["coast"] = f"way{BOX}[natural=coastline];out geom;"  # the sea isn't an area in OSM: it's on the right of this line
    return out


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


def write_script(out, queries):
    """work/fetch.sh for the user to run: up to five rounds over the HOSTS, for each layer that isn't there
    yet. A file is kept only if it's at most MAX_DAYS old, has elements and no remark (Overpass reports timeouts there, with HTTP 200)."""
    path = Path(__file__).resolve().parent.parent / "work" / "fetch.sh"
    path.parent.mkdir(exist_ok=True)
    lines = ["#!/usr/bin/env bash", "# Made by scripts/fetch_osm.py --sh. Run it again for what's missing.",
             f"out={shlex.quote(str(out))}", f"echo 'Sheet {out.name.split('-')[1]}, {len(queries)} layers, into {out.name}'", 'mkdir -p "$out"', "", "get() {  # server, layer, query",
             '  local part="$out/$2.part" base', '  rm -f "$part"', '  echo "$2 from $1 ..."',
             f"  curl -sS --max-time 180 -A '{HEADERS['User-Agent']}' -o \"$part\" -w '  HTTP %{{http_code}}, %{{size_download}} bytes\\n' \\",
             '    --data-urlencode "data=$3" "$1"',
             """  base=$(grep -m1 -oE '"timestamp_osm_base": *"[0-9-]{10}' "$part" 2>/dev/null | grep -oE '[0-9-]{10}$')""",
             f"""  if [ -n "$base" ] && [[ "$base" < "$(date -u -d '{MAX_DAYS} days ago' +%F)" ]]; then""",
             '    rm -f "$part"; echo "  $2: data from $base, too old"',
             f"""  elif [ -n "$base" ] && {{ grep -q '"type"' "$part" || [[ " {' '.join(sorted(MAY_BE_EMPTY))} " == *" $2 "* ]]; }} && ! grep -q '"remark"' "$part"; then""",
             '    mv "$part" "$out/$2.json"; echo "  $2: fine, data from $base"', "  else",
             '    rm -f "$part"; echo "  $2: not usable, next round"', "  fi", f"  sleep {PAUSE}", "}", "",
             "for round in 1 2 3 4 5; do", "  missing=0", f"  for host in {' '.join(HOSTS)}; do"]
    for name in queries:
        lines.append(f'    [ -s "$out/{name}.json" ] || get "$host" {name} {shlex.quote(ask(queries[name]))}')
    lines += ["  done", f"  for layer in {' '.join(queries)}; do", '    [ -s "$out/$layer.json" ] || missing=$((missing + 1))', "  done",
              '  if [ "$missing" = 0 ]; then echo "All layers are there."; exit 0; fi',
              '  echo "Round $round: $missing missing"', "done", 'echo "Run it again for the rest."; exit 1', ""]
    path.write_text("\n".join(lines))
    print(f"bash {path}")


def print_curl(out, queries):
    """A curl command for each layer that's missing or broken, with PAUSE between them."""
    todo = []
    for name in queries:
        path = out / f"{name}.json"
        wrong = problem(path) if path.exists() else "missing"
        print(f"# {name}: {wrong or f'fine, {path.stat().st_size / 1e6:.1f} MB'}")
        if wrong:
            todo.append(f"curl -f --max-time 180 --create-dirs -A '{HEADERS['User-Agent']}' -o {path} \\\n"
                        f"  -w '{name}: HTTP %{{http_code}}, %{{size_download}} bytes\\n' \\\n"
                        f"  --data-urlencode 'data={ask(queries[name])}' \\\n  {URL}")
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


def wanted(args):
    """The queries for the sheet in the folder's name (firenze-3-2026-12-26), all or only the layers named after it."""
    queries = layers(Path(args[0]).name.split("-")[1])
    return {name: queries[name] for name in args[1:] or queries}


def main():
    args = sys.argv[1:]
    if "--sh" in args:
        args.remove("--sh")
        return write_script(Path(args[0]).resolve(), wanted(args))
    curl = "--curl" in args
    args = [a for a in args if a != "--curl"]
    out, queries = Path(args[0]), wanted(args)
    if curl:
        return print_curl(out, queries)
    out.mkdir(parents=True, exist_ok=True)
    failed = []
    for name, query in queries.items():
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
        time.sleep(PAUSE)
    if failed:
        sys.exit("Missing layers: " + ", ".join(failed))


if __name__ == "__main__":
    main()
