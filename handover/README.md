# Handover: starting a new city

For the next city after Vienna and Graz, and for anyone (Claude included) who starts one. Read this before writing any code. The rules for every city are in [../CLAUDE.md](../CLAUDE.md); what went wrong so far, and what was learnt, is in [lessons.md](lessons.md). The **rule register**, [rules.md](rules.md), says which rule holds for every map, for one city, for one place, and where it is in the code.

## Which city to copy

A new city starts as a copy of the closest city's folder (`cities/wien/` or `cities/graz/`), in one commit that names its source (city and commit). Closest by (user, 2026-12-20):
- **The shape of the network.** Large cities are meshed: lines cross everywhere, and Vienna's rules put line numbers at every junction where someone could take a wrong turn. Smaller cities have few hubs where many lines bundle (Graz: Jakominiplatz, Hauptbahnhof): there, badges stay in one row, bus ends join the tram hub's label, and lines up to 2.5 px apart count as one.
- **The number of modes.** More modes (U-Bahn, S-Bahn, tram, bus) make it easier: each is a sparser, nearly independent net, and names and lines of one mode rarely compete with another's.
- **The data source.** Vienna draws U-Bahn, trams and buses from GTFS (`extract_line.py`), the S-Bahn from OSM. Graz draws everything from OSM (`extract_sbahn.py`, `extract_osm_routes.py`, buses routed along their relations' ways). A city without a usable GTFS feed is closer to Graz.

As a first guess: most mid-sized Austrian cities are like Graz on all three; a large city with a metro and GTFS (Munich, Prague) is like Vienna.

## Checklist

1. **Copy** the chosen folder to `cities/<name>/`; delete its `output/`, its fingerprints (`tests/data/`), its `work/` and its OSM folders. Commit, naming the source.
2. **Its own `CLAUDE.md` and `backlog.md`**: what this city is, what it was copied from, how to run it.
3. **Data**: fetch OSM (`fetch_osm.py` has a `CITIES` filter per city: area, S-Bahn network, route patterns); a GTFS feed if there is one (out of git, with its link and how to unpack it; check its licence and credit text). Ask before large downloads. **Let the user download from Overpass with curl** (user, 2026-12-21): Overpass refused several of Claude's requests for Salzburg (error 502, retried after 12 s; the user's feeling: too fast), and the user's first curl went through. But the next one, for another layer, got a 502 at once too: that's Overpass being overloaded, not only the pace. So: run the same command again for what's missing; a loop of up to five rounds got all layers within minutes. Overpass has no registration (checked 2026-12-21). The mirror overpass.private.coffee was probably the one that sent an error page with HTTP 200, so the check of each file matters. `cities/salzburg/scripts/fetch_osm.py DIR --curl` prints one command per missing layer, 5 s apart (user), and checks the files that are there; earlier copies don't have `--curl`. A small query for the route relations' tags only (`out tags`) shows first which lines there are, for the user to confirm. **Linz (2026-12-22):** give the curl commands full paths (the first, run from the repo's root, saved nothing); overpass-api.de kept answering 504 and 502, so `cities/linz/work/fetch-linz.sh` (not in git; made from `fetch_osm.py --curl`) works in rounds over overpass.private.coffee and maps.vk.com (user took overpass-api.de out), one try per missing layer per round, and keeps a file only if it has elements, no error remark and data at most two days old: private.coffee sent an error page with HTTP 200, maps.vk.com once railways from July. Ask early which neighbouring towns the network serves (Leonding was added after the first map, so ten layers were downloaded twice); the operator's own network map (Linz AG's PDF) settles which lines belong.
4. **Clear out the source city's rules** (rules.md lists them all):
   - **Place rules**: everything that names a place or a line (`BESIDE`, `ON_TOP`, `LABEL_LEFT`, `POSTER_*`, `LOOP_TUNNEL`, `NUMBERS_LEFT`, `TRAM_CROSSING`, `BUS_CROSSING`, `CUT`, `STOP_ALIAS`, `S_FOLLOW`, `S_EASE`, `RAPID_SAME`, `RAPID_LABEL_AT`, `BUS_EXIT`, `MAIN`, `SHORTENED`, ...): remove all, collect the new city's own as the user decides them.
   - **City values** (`CITIES` and `CITY_SETTINGS`): replace.
   - **Things written into the code**: in Vienna's code, the Badner Bahn (`"BB"`, about 40 places), legend texts with Vienna's names, the U-Bahn order in `Spec`, the projection `EPSG:31256` (Austria east: fine for Graz, less accurate further west, wrong outside Austria), German abbreviations ("g.", "str.").
   - **Thresholds** (about 80, all tuned on Vienna; some changed for Graz): leave them, and check by eye on the first maps.
5. **The first map**: the fastest mode alone (Graz started with the S-Bahn on A4). Look at it with the user, then add one mode at a time.
6. **Tests**: fingerprints of the quick maps once the user approves them; the slow maps as a gate before code commits (see ../backlog.md, Tests).
7. **Paper**: choose by the city's shape and the text size (Graz is taller than wide: portrait; names about 5–6 pt on paper).
8. **The site**: a page for the city on maps.mittenin.at, its PDFs as downloads (see ../CLAUDE.md, Sites).

## How Vienna and Graz differ (2026-12-20)

| | Vienna (`cities/wien/`) | Graz (`cities/graz/`) |
|---|---|---|
| Network | meshed, U-Bahn + S-Bahn + 29 trams + 118 buses + Badner Bahn | few big hubs, S-Bahn + 9 trams + 39 buses |
| Data | GTFS (Wiener Linien) + OSM (S-Bahn, background, levels) | OSM only |
| Colours | U-Bahn's own, trams red (or Tableau 10), buses blue | S-Bahn Steiermark's own, trams green, buses blue |
| Paper | A3, A1, A0, landscape | A4 landscape, A2 and A1 portrait |
| Rules only here | Badner Bahn stripes, Schottentor's levels, own tracks (colour poster) | badge rows never split, names split after "/", exits by kind, numbers only touch names, buses over tram tunnels, level crossings with S-Bahn on top, tram ends as hubs, `HINT_TOGETHER` 2.5 |
