# St. Pölten: a transit map in the style of the Stuttgart map

This folder is **St. Pölten's own copy** of the code, data and map: started on 2026-12-25 (user: "personal bias", they grew up there) as a copy of `../gmunden` at commit `ad06c68`, with `extract_sbahn.py` from `../innsbruck`: all lines from OSM, one map. Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items for St. Pölten are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels, line numbers, loops, page and legend are drawn is described in [../wien/CLAUDE.md](../wien/CLAUDE.md), and what later copies changed in [../graz/CLAUDE.md](../graz/CLAUDE.md), [../salzburg/CLAUDE.md](../salzburg/CLAUDE.md), [../linz/CLAUDE.md](../linz/CLAUDE.md), [../innsbruck/CLAUDE.md](../innsbruck/CLAUDE.md) and [../gmunden/CLAUDE.md](../gmunden/CLAUDE.md), each as of its copy. What's written here wins for this folder. Taken out at the start: Gmunden's map, page size, lines, colours and stop names, and Innsbruck's S-Bahn choices. Still here but unused: the code for the U-Bahn, trams, the Badner Bahn, trolleybuses and own tracks, `extract_line.py` (GTFS) and some tools.

**Status (2026-12-25):** **the map is done**: `s-bus-st-poelten-a1` (A1 portrait), SVG and PDF. All seven OSM layers are from 2026-12-25.

## Decisions (user, 2026-12-25)

- **One map: S-Bahn, regional trains to the south and the city buses (LUP).** The S-Bahn doesn't deserve a map of its own. **A1 portrait**, about 1:19,000.
- **The lines**, from OSM's list (`work/overview.json`): the only S-Bahn line, S40; to the south, the Traisental line (R54, R55) and the Mariazellerbahn (R56); LUP 1 to 13. Left out: the other trains (REX50, REX51, CJX5, R52, R44, long-distance), and the regional, night and long-distance buses.
- **The trains to the south are a third thinner than the S-Bahn** (`S_WIDTH`; first they were black and as thick, which was too heavy). **R56 is in the trams' red**, as the Mariazellerbahn is basically a low-floor light rail now; **R54 and R55 are dark green**, darker than LUP 7 and 11.
- **R56 and R54/R55 never share tracks** (user: R56 has a narrow gauge). They run side by side and change places in the Mariazellerbahn's tunnel, where R56 passes below: from Hauptbahnhof R56 is on the south side, after the tunnel on the west side (`S_BESIDE`).
- **No other railway tracks** (user: no Westbahn, no Güterzugumfahrung; `RAIL_BACKGROUND`). What was left then were second tracks beside the drawn lines and a siding. The data has a second Westbahn stop in the city, Pottenbrunn; the map only has LUP 7's stop Pottenbrunn Bahnhof there.
- **Every branch of a LUP line, not the short trips.** Measured: one route per direction covers everything, except for LUP 8, which has two (one via Landsbergerstraße; `SECOND`). LUP 10's relations are set by hand (`MAIN`), or Ochsenburg Fabrik would be missing.
- **The LUP lines in their own colours (OSM's), with stripes where they share a street** (`BUS_OWN_COLORS`): up to 11 lines, just south of Hauptbahnhof. Line numbers and end badges have the line's colour too; ranges such as 1–9 and the arrows in the bubbles are dark grey, as any blue would read as LUP 4 or 8.
- **Shorter stop names:** without "St. Pölten" in front and "bei St. Pölten"; St. Georgen am Steinfelde is St. Georgen for the buses.
- **The bus stops Hauptbahnhof Süd and Hauptbahnhof Kremser Landstraße have no names** (user: "Hauptbahnhof is enough"), only their dots (`NAMELESS_STOPS`). That leaves room for the line numbers.

## The map (`s-bus-st-poelten-a1`)

- **Hauptbahnhof:** its four badges are at a fixed place (`BADGES_AT`), clear of the green line and the LUP street. S40 ends at a platform further north, which bent the station's marker, so its last stretch is moved to R54's stop (`S_END_AT`).
- **Buses without trams:** the first such map with bus names and line numbers, so some steps that only ran with trams now also run with buses.
- **Without numbers:** five shared stretches have no room for them, two of them on the 1/5/7/8/12 street in the south.

```sh
python3 -I scripts/extract_sbahn.py assets/osm/st-poelten-2026-12-25 work/lines
python3 -I scripts/extract_osm_routes.py assets/osm/st-poelten-2026-12-25 work/lines/bus bus
python3 -I scripts/build_map.py s-bus-st-poelten-a1 assets/osm/st-poelten-2026-12-25   # output/s-bus-st-poelten-a1.svg, 1 min
inkscape output/s-bus-st-poelten-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/s-bus-st-poelten-a1.pdf
```

## What's different here

- **Projection:** EPSG:31256 (Austria east), like Vienna, Graz, Salzburg and Linz.

## Data

All from OSM. **The user downloads.** `python3 -I scripts/fetch_osm.py $PWD/assets/osm/st-poelten-2026-12-25 --sh [layer ...]` writes `work/fetch.sh`, which the user runs: up to five rounds over two servers, keeping only usable files. The layer `sbahn` has the regional trains too.

## Tests

`python3 -I -m unittest discover -s tests -t .`: the helpers on made-up inputs. All 79 pass (2026-12-25). No quick maps and no fingerprints yet (`QUICK` in `tests/steps.py`).
