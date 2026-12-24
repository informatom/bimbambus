# Innsbruck: transit maps in the style of the Stuttgart map

This folder is **Innsbruck's own copy** of the code, data and maps: started on 2026-12-24 (user) as a copy of `../linz` at commit `9f4a151`: all lines from OSM, and the newest tools (curl downloads, neighbouring towns, a second tram-like kind of line). Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items for Innsbruck are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels, line numbers, loops, page and legend are drawn is described in [../wien/CLAUDE.md](../wien/CLAUDE.md), and what later copies changed in [../graz/CLAUDE.md](../graz/CLAUDE.md), [../salzburg/CLAUDE.md](../salzburg/CLAUDE.md) and [../linz/CLAUDE.md](../linz/CLAUDE.md), each as of its copy. What's written here wins for this folder. Taken out at the start: Linz's map types, page sizes, lines, colours, stop-name fixes, Leonding and Traun, and the O-Bus layers. Still here but unused: the code for the U-Bahn, the Badner Bahn, trolleybuses and own tracks, `extract_line.py` (GTFS) and some tools.

**Status (2026-12-24):** **the S-Bahn map `s-innsbruck-a4` (A4 landscape) is done** (user: "now it's well balanced"); all eleven OSM layers are there, from 2026-12-24. Next: the trams.

## Decisions (user, 2026-12-24)

- **The map is Innsbruck and Rum; Völs, Aldrans and Lans are background only** (woods, water, roads; not in the title). First Innsbruck alone, then measured: in Rum run tram 5 and buses 2A, A, F and T (up to 750 m from the border), in Völs only T, in Aldrans and Lans M, 6 and J.
- **All lines are drawn to their ends** (M all the way to Aldrans), except the Stubaitalbahn, see below.
- **The lines**, from OSM's list (`work/overview.json`, 2026-12-24): S-Bahn S3 ("nach Brenner"), S4, S6 ("nach Garmisch"); trams 1, 2, 3, 5, 6, STB; IVB buses A, C, D, F, J, K, M, R, T, W and 2A (user: it runs at least five days a week, not seven; OSM has only the direction Neu-Rum - Exlgasse). Left out: 501-504 (to Hall and Eichat), other regional buses, night buses, the Sightseer, coaches, and regional and long-distance trains.
- **D is a circle line** with 12 stops (user); OSM has it as two halves, Mühlenweg - Schönblickweg and back another way.
- **The Hungerburgbahn** is on the maps (layer `funicular`); how it's drawn is open.
- **The Stubaitalbahn is cut at the city limits** (`TRAM_EXIT`). If there's space left in the end, a Stubaital cut-out could go somewhere.

## The S-Bahn map (`s-innsbruck-a4`, approved by the user on 2026-12-24)

- **Cropped to the lines** (user: "cut to just leave the lines in"): the city reaches far up the mountains, where nothing runs.
- **The legend at the bottom left**, at 65 % (user: smaller, "so that the map can grow"), and as low as the credits allow (`Spec.legend_drop`; user: "to cut less of the map"). It still covers Völs's southern edge.
- **Colours: OSM's own**, pale as they are (user: "the colors work").
- **Three lines on one track** (S3, S4 and S6, the last 650 m to Hauptbahnhof): all colours take turns (`shared_by_more()` in `steps/rapid.py`). Before, S4's and S6's own stripes left almost nothing of S3. The legend's stripes show the pair that shares the most track (S4 and S6).
- **Stations:** Messe is on S4 (user; OSM's relation leaves it out: `EXTRA_STOPS` in `extract_sbahn.py`), Unterberg-Stefansbrücke isn't on S3 (user). OSM's "Westbf" is written Westbahnhof.

```sh
python3 -I scripts/extract_sbahn.py assets/osm/innsbruck-2026-12-24 work/lines
python3 -I scripts/build_map.py s-innsbruck-a4 assets/osm/innsbruck-2026-12-24   # output/s-innsbruck-a4.svg, 4 s
inkscape output/s-innsbruck-a4.svg --export-type=pdf --export-text-to-path --export-filename=output/s-innsbruck-a4.pdf
```

## What's different here

- **Projection:** EPSG:31254 (Austria west) instead of the other cities' 31256, which would tilt the map by 3.6° (now 0.8°).
- **Line names without a number** (STB, buses named by a letter) sort after the numbers.
- **First guesses by Claude, to check:** trams in red, the tram names in the legend's samples (`page.py`).
- **The box `NEAR`** in `extract_sbahn.py` ends at 47.355° north: further on, the S6 to Garmisch came back into it near Scharnitz, which looked like a gap.

## Data

All from OSM. **The user downloads with curl.** `python3 -I scripts/fetch_osm.py --overview` prints the command for the list of lines (tags only, to `work/overview.json`). `fetch_osm.py DIR --sh [layer ...]` writes `work/fetch.sh`, which the user runs: up to five rounds over two servers, keeping only usable files.

**To fix before the bus map:** `stop_nodes()` in `extract_osm_routes.py` takes a direction's stop positions or its platforms, whichever names more. D's outward half has both kinds mixed (and platforms drawn as ways), so it would lose Mühlenweg and Mühlau.

## Tests

`python3 -I -m unittest discover -s tests -t .`: the helpers on made-up inputs. No quick maps and no fingerprints yet (`QUICK` in `tests/steps.py`). Not run yet for Innsbruck.
