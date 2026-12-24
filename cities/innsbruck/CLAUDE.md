# Innsbruck: transit maps in the style of the Stuttgart map

This folder is **Innsbruck's own copy** of the code, data and maps: started on 2026-12-24 (user) as a copy of `../linz` at commit `9f4a151`: all lines from OSM, and the newest tools (curl downloads, neighbouring towns, a second tram-like kind of line). Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items for Innsbruck are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels, line numbers, loops, page and legend are drawn is described in [../wien/CLAUDE.md](../wien/CLAUDE.md), and what later copies changed in [../graz/CLAUDE.md](../graz/CLAUDE.md), [../salzburg/CLAUDE.md](../salzburg/CLAUDE.md) and [../linz/CLAUDE.md](../linz/CLAUDE.md), each as of its copy. What's written here wins for this folder. Taken out at the start: Linz's map types, page sizes, lines, colours, stop-name fixes, Leonding and Traun, and the O-Bus layers. Still here but unused: the code for the U-Bahn, the Badner Bahn, trolleybuses and own tracks, `extract_line.py` (GTFS) and some tools.

**Status (2026-12-24):** copied and cleared of Linz's rules; no data and no map yet. Next: OSM's list of lines, for the user to confirm.

## Decisions (user, 2026-12-24)

- **Innsbruck alone at first**, without Rum and Völs ("i don't have a feeling how much we need from them").
- **The Stubaitalbahn is cut at the city limits** (`TRAM_EXIT`). If there's space left in the end, a Stubaital cut-out could go somewhere.

## What's different here

- **Projection:** EPSG:31254 (Austria west) instead of the other cities' 31256, which would tilt the map by 3.6° (now 0.8°).
- **Line names without a number** (STB, buses named by a letter) sort after the numbers.
- **First guesses by Claude, to check:** A4 landscape, trams in red, the names in the legend's samples (`page.py`), the box `NEAR` in `extract_sbahn.py`.

## Data

All from OSM. **The user downloads with curl.** `python3 -I scripts/fetch_osm.py --overview` prints the command for the list of lines (tags only, to `work/overview.json`). From it come `RELATION`, `NETWORK` and `BUS_FILTER` in `fetch_osm.py`, and the lines in `settings.py`; until they're set, the script refuses to fetch layers.

## Tests

`python3 -I -m unittest discover -s tests -t .`: the helpers on made-up inputs. No quick maps yet (`QUICK` in `tests/steps.py`); fingerprints come once the user approves a map.
