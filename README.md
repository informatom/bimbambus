# Vienna transit maps, drawn by script

Geographic maps of Vienna's public transport (U-Bahn, S-Bahn, trams, buses and the Badner Bahn), and since December 2026 of Graz (S-Bahn, trams and buses), generated entirely from open data. No line, label or loop is placed by hand.

The style follows the [map of the Stuttgart Stadtbahn](https://commons.wikimedia.org/wiki/File:Karte_der_Stadtbahn_Stuttgart_und_des_O-Bus_Esslingen.png) by Maximilian Dörrbecker: lines follow their real routes on a quiet map background, rather than the straight lines of a schematic diagram. The question behind the project was whether a map like that, which was drawn by hand, can be made by a program and still look good.

## The maps

All maps are in [`output/`](output/), as SVG and as print-ready PDF (exact paper size, text converted to shapes).

| File | Paper | What's on it |
|---|---|---|
| `u-s-wien-a3.svg` / `.pdf` | A3 | U-Bahn, S-Bahn and Badner Bahn |
| `u-s-tram-wien-a1.svg` / `.pdf` | A1 | U-Bahn, S-Bahn, all 29 tram lines (red) and the Badner Bahn, with every stop named |
| `u-s-tram-wien-a1-farben.svg` / `.pdf` | A1 | the same, with each tram line in its own colour on its own track |
| `u-s-tram-bus-wien-a0.svg` / `.pdf` | A0 | the A1 map plus all 118 day bus lines (blue) |
| `…-schwedenplatz-a4.pdf` | A4 | excerpts of the two posters at their print scale, for test prints |
| `s-graz-a4.svg` / `.pdf` | A4 | **Graz:** the S-Bahn, each line in its own colour |
| `s-tram-graz-a2.svg` / `.pdf` | A2 (portrait) | **Graz:** the S-Bahn and all trams in green, with line numbers along the lines |
| `s-tram-bus-graz-a1.svg` / `.pdf` | A1 (portrait) | **Graz:** S-Bahn, trams and the 39 city bus lines in blue |

The names say what's on each map, then the city and the paper size. The Badner Bahn is on all of Vienna's. The SVGs use the font [Ubuntu Sans](https://design.ubuntu.com/font) by name, so install it to view them as intended; the PDFs don't need it.

## What the scripts do

- **Routes:** each line is the average of its two directions from the timetable data (GTFS), smoothed. Where the directions use different streets, both are drawn.
- **Lines that run together:** U-Bahn lines that run side by side are drawn side by side. Trams and buses on the same street share one path; on the colour poster, each tram line gets its own track beside the others, and lines only swap sides where they have to.
- **Turning loops:** every tram end is a closed loop, found by following OSM's tram tracks in the direction of travel.
- **Levels:** tunnels are lighter; where lines cross, bridges and tunnels from OSM decide which is drawn on top.
- **Names:** station and stop names are placed by a search that avoids lines, other names and the wrong stop. Line numbers are written along the lines next to junctions, where someone could take a wrong turn, with a triangle for lines that run one way only.
- **Page:** each map is cropped to its lines and stops, with a legend made of small pieces of the map itself, a scale bar and district numbers.

## Another city: Graz

The same code draws Graz. What makes a city different is in one place, `CITIES` in `scripts/transit/settings.py`: its lines and their colours, the folder of its extracted lines, district numbers where OSM has none, and the rules for single places (in Vienna, for example, which line is on top at a crossing). The Graz maps use only OSM data: Graz has no GTFS feed in this repository. Its trams and buses come from OSM's route relations (`scripts/extract_osm_routes.py`).

```sh
python3 -I scripts/fetch_osm.py assets/osm/graz-<YYYY-MM-DD> --city graz
python3 -I scripts/extract_sbahn.py assets/osm/graz-<YYYY-MM-DD> work/lines-graz
python3 -I scripts/build_map.py s-graz-a4 assets/osm/graz-<YYYY-MM-DD>
python3 -I scripts/tools/fit_pdf.py output/s-graz-a4.svg A4 output/s-graz-a4.pdf
python3 -I scripts/extract_osm_routes.py assets/osm/graz-<YYYY-MM-DD> work/lines-graz
python3 -I scripts/build_map.py s-tram-graz-a2 assets/osm/graz-<YYYY-MM-DD>
inkscape output/s-tram-graz-a2.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-graz-a2.pdf
python3 -I scripts/extract_osm_routes.py assets/osm/graz-<YYYY-MM-DD> work/lines-graz/bus bus
python3 -I scripts/build_map.py s-tram-bus-graz-a1 assets/osm/graz-<YYYY-MM-DD>
inkscape output/s-tram-bus-graz-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-bus-graz-a1.pdf
```

## Building the maps

Python 3.12 with shapely 2, pyproj, numpy, scipy, Pillow and requests. Inkscape is only needed for the PDFs. Run everything from the project folder.

1. **Timetable data** (not in this repository, about 36 MB to download): get the GTFS feed of Wiener Linien and Wiener Lokalbahnen from the [dataset page](https://www.data.gv.at/datasets/ab4a73b6-1c2d-42e1-b4d9-049e04889cf0) (`https://www.wienerlinien.at/ogd_realtime/doku/ogd/gtfs/gtfs.zip`) and unpack it into `assets/gtfs/`. The scripts use the trips of one reference day, `REF_DATE` in `scripts/extract_line.py`; with a feed for another timetable year, set it to a normal weekday in that feed.
2. **OSM data:** the extracts used for the maps are in `assets/osm/2026-12-01/`. To get newer ones, `python3 -I scripts/fetch_osm.py assets/osm/<YYYY-MM-DD>` downloads them from the public Overpass API.
3. **Extract the lines** into `work/lines/`:
   ```sh
   python3 -I scripts/extract_line.py U1 U2 U3 U4 U6
   python3 -I scripts/extract_line.py trams BB
   python3 -I scripts/extract_line.py buses
   python3 -I scripts/extract_sbahn.py assets/osm/2026-12-01
   ```
4. **Build a map**, by its name (writes it to `output/`; between 40 seconds for A3 and 3.5 minutes for A0):
   ```sh
   python3 -I scripts/build_map.py u-s-tram-wien-a1 assets/osm/2026-12-01
   ```
   Each build prints a report: lines, crossings, names that are tight, line numbers that found no room.
5. **PDF** of a poster: `inkscape output/u-s-tram-wien-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/u-s-tram-wien-a1.pdf`. The A3 map's page is cropped to its lines, so `python3 -I scripts/tools/fit_pdf.py output/u-s-wien-a3.svg A3 output/u-s-wien-a3.pdf` puts it on an A3 sheet first (the same for Graz on A4).

**Tests:** `python3 -I -m unittest discover -s tests -t .` (about 40 seconds). They check the helpers on small made-up networks and compare every build step of four quick maps (two of Vienna, two of Graz) with saved fingerprints; `python3 -I tests/steps.py check MAP` does the same for any map.

The design decisions, with the reasons behind them, are in [`CLAUDE.md`](CLAUDE.md) (the project was developed with Claude Code), and open items in [`backlog.md`](backlog.md).

## Licences

- **Code** (`scripts/`, `tests/`): MIT, see [`LICENSE`](LICENSE).
- **Maps** (`output/`): [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Each map carries the credits for its data; keep them when you use a map.
- **OpenStreetMap data:** the map background, tunnels, bridges, turning loops and the S-Bahn come from OpenStreetMap, © OpenStreetMap contributors, available under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/) ([copyright](https://www.openstreetmap.org/copyright)). The extracts in `assets/osm/` are OSM data and are under the ODbL too.
- **Timetable data:** lines and stops: Datenquelle: Stadt Wien – https://data.wien.gv.at (Wiener Linien – Fahrplandaten GTFS Wien), changed for these maps, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The feed itself isn't in this repository.
- **Font:** Ubuntu Sans, © Canonical Ltd, under the Ubuntu Font Licence 1.0; the font file and its licence are in `assets/fonts/` (`UbuntuSans-copyright.txt`).
- **Style reference:** the Stuttgart map by Maximilian Dörrbecker (CC BY-SA 2.0) was used only as a model for the style. Nothing was traced or copied from it, and it isn't part of this repository.
