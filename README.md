# BimBamBus: transit maps of Vienna, Graz, Salzburg, Linz, Innsbruck, Gmunden and St. Pölten, drawn by script

<img src="docs/media/mascot2.png" alt="Bimbam, the project's mascot: a cheerful orange tram with a conductor's cap, waving and holding a map" width="200" align="right">

Geographic maps of public transport in Vienna (U-Bahn, S-Bahn, trams, buses and the Badner Bahn), Graz (S-Bahn, trams and buses), Salzburg (S-Bahn, buses and the O-Bus, its trolley buses), Linz (S-Bahn, trams, O-Bus and buses), Innsbruck (S-Bahn, trams, buses and the Hungerburgbahn, a funicular), Gmunden (its tram line, the buses and the ships) and St. Pölten (S-Bahn, the regional trains to the south and the LUP city buses), generated entirely from open data. No line, label or loop is placed by hand.

**See the maps on [maps.mittenin.at](https://maps.mittenin.at/)**: to look at and to download as PDF, with how they were made (in German and English).

The style follows a hand-drawn map of the Stuttgart Stadtbahn by Maximilian Dörrbecker: lines follow their real routes on a quiet map background, rather than the straight lines of a schematic diagram. The question behind the project was whether a map like that can be made by a program and still look good.

## How this repository is organised

```
cities/wien/       Vienna: code, data, maps, tests
cities/graz/       Graz: the same, its own copy
cities/salzburg/   Salzburg: the same, its own copy
cities/linz/       Linz: the same, its own copy
cities/innsbruck/  Innsbruck: the same, its own copy
cities/gmunden/    Gmunden: the same, its own copy
cities/st-poelten/ St. Pölten: the same, its own copy
handover/          notes for starting the next city
docs/              pictures for the website
```

**Each city has its own complete copy of the code.** Graz started from Vienna's code, and for a while both cities shared one code base, with what makes a city different kept in one settings table. It didn't work: rules that made the Graz maps better made almost every Vienna map worse, because a city with a few big hubs needs different rules from a meshed one. So each city now has its own folder, and a change moves from one city to another only after someone has checked it there. All copies stay in one repository and one history, so it's easy to see how they differ.

Run every command below from inside a city's folder.

## The maps

Each city's maps are in its `output/` folder, as SVG and as print-ready PDF (exact paper size, text converted to shapes).

| File | Paper | What's on it |
|---|---|---|
| `cities/wien/output/u-s-wien-a3` | A3 | U-Bahn, S-Bahn and Badner Bahn |
| `cities/wien/output/u-s-tram-wien-a1` | A1 | U-Bahn, S-Bahn, all 29 tram lines (red) and the Badner Bahn, with every stop named |
| `cities/wien/output/u-s-tram-wien-a1-farben` | A1 | the same, with each tram line in its own colour on its own track |
| `cities/wien/output/u-s-tram-bus-wien-a0` | A0 | the A1 map plus all 118 day bus lines (blue) |
| `cities/wien/output/…-schwedenplatz-a4.pdf` | A4 | excerpts of two posters at their print scale, for test prints |
| `cities/graz/output/s-graz-a4` | A4 | the S-Bahn, each line in its own colour |
| `cities/graz/output/s-tram-graz-a2` | A2 (portrait) | the S-Bahn and all trams in green, with line numbers along the lines |
| `cities/graz/output/s-tram-bus-graz-a1` | A1 (portrait) | S-Bahn, trams and the 39 city bus lines in blue |
| `cities/salzburg/output/s-salzburg-a4` | A4 (portrait) | the S-Bahn, with the Lokalbahn (S1) |
| `cities/salzburg/output/s-obus-salzburg-a2` | A2 (portrait) | the same with the O-Bus, and two enlarged cut-outs |
| `cities/salzburg/output/s-obus-bus-salzburg-a1` | A1 (portrait) | S-Bahn, O-Bus and 12 city bus lines in blue, with an enlarged cut-out of the centre |
| `cities/linz/output/s-linz-a4` | A4 (portrait) | the S-Bahn, with the Lokalbahn (S5) |
| `cities/linz/output/s-tram-obus-linz-a1` | A1 (portrait) | the S-Bahn, the trams in red, with the Pöstlingbergbahn (50), and the O-Bus in amber |
| `cities/linz/output/s-tram-obus-bus-linz-a0` | A0 (portrait) | the same with 28 city bus lines in blue |
| `cities/innsbruck/output/s-innsbruck-a4` | A4 (landscape) | the S-Bahn, each line in its own colour |
| `cities/innsbruck/output/s-tram-innsbruck-a2` | A2 (landscape) | the S-Bahn, all trams in red, with the Stubaitalbahn as far as the sheet reaches, and the Hungerburgbahn |
| `cities/innsbruck/output/s-tram-bus-innsbruck-a1` | A1 (landscape) | the same with 11 city bus lines in blue |
| `cities/gmunden/output/tram-bus-gmunden-a3` | A3 (landscape) | tram 161 in red, as far towards Vorchdorf as the sheet reaches, the three Citybus lines in blue, and the ships on the Traunsee, dashed |
| `cities/st-poelten/output/s-bus-st-poelten-a1` | A1 (portrait) | the S-Bahn, the regional trains to the south with the Mariazellerbahn, and the 13 LUP city bus lines, each in its own colour |

The names say what's on each map, then the city and the paper size. Each map's legend gives the date of its data. The SVGs use the font [Ubuntu Sans](https://design.ubuntu.com/font) by name, so install it to view them as intended; the PDFs don't need it.

## What the scripts do

- **Routes:** each line is the average of its two directions, smoothed: from the timetable data (GTFS) in Vienna, from OpenStreetMap's route relations in the other cities. Where the directions use different streets, both are drawn.
- **Lines that run together:** U-Bahn lines that run side by side are drawn side by side. Trams and buses on the same street share one path, in St. Pölten with stripes in the colours of all its bus lines; on Vienna's colour poster, each tram line gets its own track beside the others, and lines only swap sides where they have to.
- **Turning loops:** every tram end is a closed loop, found by following OSM's tram tracks in the direction of travel, except on lines that just reverse at their ends (Gmunden's tram, the Hungerburgbahn).
- **Levels:** tunnels are lighter; where lines cross, bridges and tunnels from OSM decide which is drawn on top.
- **Names:** station and stop names are placed by a search that avoids lines, other names and the wrong stop. Line numbers are written along the lines next to junctions, where someone could take a wrong turn, with a triangle for lines that run one way only.
- **Page:** each map is cropped to its lines and stops, with a legend made of small pieces of the map itself, a scale bar and district numbers.

## Building the maps

Python 3.12 with shapely 2, pyproj, numpy, scipy, Pillow and requests. Inkscape is only needed for the PDFs.

### Setting up a computer

All commands from the repository's folder. The Python packages go into `.venv/`, which isn't in git: it only works on the computer it was made on, so make it again on each one.

**NixOS, or Linux with Nix:** [`shell.nix`](shell.nix) brings Python 3.12, Inkscape and the font Ubuntu Sans.

```sh
nix-shell
python3 -m venv .venv                                     # only the first time
source .venv/bin/activate
pip install --only-binary :all: -r requirements.txt       # only the first time, and when requirements.txt changes
```

With [direnv](https://direnv.net), run `direnv allow` once instead of the first three commands ([`.envrc`](.envrc)), then the `pip install`. After that, the environment is there whenever you enter the folder.

**Other Linux, such as Linux Mint:** install Python 3.12 (with its `venv` module), and for the PDFs Inkscape and the font (it's in each city's `assets/fonts/`). Then run the same commands without `nix-shell`.

**Then make the line files** in each city's `work/`, which isn't in git either: the `extract_…` commands below. Vienna's need the timetable data; to get the same maps as before, copy `cities/wien/assets/gtfs/` or `cities/wien/work/lines/` from a computer that has them, as a new download has newer data.

**Data that isn't in this repository** can be downloaded again; a new download makes maps of a new date. The OSM extracts the maps were made from are in each city's `assets/osm/`; `scripts/fetch_osm.py` downloads newer ones from the public Overpass API.

### Vienna (`cd cities/wien`)

1. **Timetable data** (about 36 MB to download): get the GTFS feed of Wiener Linien and Wiener Lokalbahnen from the [dataset page](https://www.data.gv.at/datasets/ab4a73b6-1c2d-42e1-b4d9-049e04889cf0) (`https://www.wienerlinien.at/ogd_realtime/doku/ogd/gtfs/gtfs.zip`) and unpack it into `assets/gtfs/`. The scripts use the trips of one reference day, `REF_DATE` in `scripts/extract_line.py`; with a feed for another timetable year, set it to a normal weekday in that feed.
2. **Extract the lines** into `work/lines/`:
   ```sh
   python3 -I scripts/extract_line.py U1 U2 U3 U4 U6
   python3 -I scripts/extract_line.py trams BB
   python3 -I scripts/extract_line.py buses
   python3 -I scripts/extract_sbahn.py assets/osm/2026-12-01
   ```
3. **Build a map**, by its name (writes it to `output/`; between under a minute for A3 and several minutes for A0):
   ```sh
   python3 -I scripts/build_map.py u-s-tram-wien-a1 assets/osm/2026-12-01
   ```
   Each build prints a report: lines, crossings, names that are tight, line numbers that found no room.
4. **PDF** of a poster: `inkscape output/u-s-tram-wien-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/u-s-tram-wien-a1.pdf`. The A3 map's page is cropped to its lines, so `python3 -I scripts/tools/fit_pdf.py output/u-s-wien-a3.svg A3 output/u-s-wien-a3.pdf` puts it on an A3 sheet first.

### Graz (`cd cities/graz`)

All from OSM:

```sh
python3 -I scripts/fetch_osm.py assets/osm/graz-<YYYY-MM-DD> --city graz          # only for newer data
python3 -I scripts/extract_sbahn.py assets/osm/graz-2026-12-19 work/lines-graz
python3 -I scripts/extract_osm_routes.py assets/osm/graz-2026-12-19 work/lines-graz
python3 -I scripts/extract_osm_routes.py assets/osm/graz-2026-12-19 work/lines-graz/bus bus
python3 -I scripts/build_map.py s-tram-bus-graz-a1 assets/osm/graz-2026-12-19   # or s-graz-a4, s-tram-graz-a2
inkscape output/s-tram-bus-graz-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-bus-graz-a1.pdf
```

The S-Bahn map's page is cropped to its lines: `python3 -I scripts/tools/fit_pdf.py output/s-graz-a4.svg A4 output/s-graz-a4.pdf`.

### Salzburg (`cd cities/salzburg`)

All from OSM:

```sh
python3 -I scripts/fetch_osm.py assets/osm/salzburg-<YYYY-MM-DD> --curl            # only for newer data: prints curl commands
python3 -I scripts/extract_sbahn.py assets/osm/salzburg-2026-12-21 work/lines
python3 -I scripts/extract_osm_routes.py assets/osm/salzburg-2026-12-21 work/lines obus
python3 -I scripts/extract_osm_routes.py assets/osm/salzburg-2026-12-21 work/lines/bus bus
python3 -I scripts/build_map.py s-obus-bus-salzburg-a1 assets/osm/salzburg-2026-12-21   # or s-salzburg-a4, s-obus-salzburg-a2
inkscape output/s-obus-bus-salzburg-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/s-obus-bus-salzburg-a1.pdf
```

### Linz (`cd cities/linz`)

All from OSM:

```sh
python3 -I scripts/fetch_osm.py $PWD/assets/osm/linz-<YYYY-MM-DD> --curl           # only for newer data: prints curl commands
python3 -I scripts/extract_sbahn.py assets/osm/linz-2026-12-22 work/lines
python3 -I scripts/extract_osm_routes.py assets/osm/linz-2026-12-22 work/lines tram 1 2 3 4 50
python3 -I scripts/extract_osm_routes.py assets/osm/linz-2026-12-22 work/lines obus
python3 -I scripts/extract_osm_routes.py assets/osm/linz-2026-12-22 work/lines/bus bus
python3 -I scripts/build_map.py s-tram-obus-bus-linz-a0 assets/osm/linz-2026-12-22   # or s-linz-a4, s-tram-obus-linz-a1
inkscape output/s-tram-obus-bus-linz-a0.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-obus-bus-linz-a0.pdf
```

### Innsbruck (`cd cities/innsbruck`)

All from OSM:

```sh
python3 -I scripts/fetch_osm.py $PWD/assets/osm/innsbruck-<YYYY-MM-DD> --sh        # only for newer data: writes work/fetch.sh, to run with bash
python3 -I scripts/extract_sbahn.py assets/osm/innsbruck-2026-12-24 work/lines
python3 -I scripts/extract_osm_routes.py assets/osm/innsbruck-2026-12-24 work/lines tram
python3 -I scripts/extract_osm_routes.py assets/osm/innsbruck-2026-12-24 work/lines funicular
python3 -I scripts/extract_osm_routes.py assets/osm/innsbruck-2026-12-24 work/lines/bus bus
python3 -I scripts/build_map.py s-tram-bus-innsbruck-a1 assets/osm/innsbruck-2026-12-24   # or s-innsbruck-a4, s-tram-innsbruck-a2
inkscape output/s-tram-bus-innsbruck-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-bus-innsbruck-a1.pdf
```

### Gmunden (`cd cities/gmunden`)

All from OSM:

```sh
python3 -I scripts/fetch_osm.py $PWD/assets/osm/gmunden-<YYYY-MM-DD> --sh          # only for newer data: writes work/fetch.sh, to run with bash
python3 -I scripts/extract_osm_routes.py assets/osm/gmunden-2026-12-25 work/lines tram
python3 -I scripts/extract_osm_routes.py assets/osm/gmunden-2026-12-25 work/lines/bus bus
python3 -I scripts/build_map.py tram-bus-gmunden-a3 assets/osm/gmunden-2026-12-25
inkscape output/tram-bus-gmunden-a3.svg --export-type=pdf --export-text-to-path --export-filename=output/tram-bus-gmunden-a3.pdf
```

### St. Pölten (`cd cities/st-poelten`)

All from OSM:

```sh
python3 -I scripts/fetch_osm.py $PWD/assets/osm/st-poelten-<YYYY-MM-DD> --sh       # only for newer data: writes work/fetch.sh, to run with bash
python3 -I scripts/extract_sbahn.py assets/osm/st-poelten-2026-12-25 work/lines
python3 -I scripts/extract_osm_routes.py assets/osm/st-poelten-2026-12-25 work/lines/bus bus
python3 -I scripts/build_map.py s-bus-st-poelten-a1 assets/osm/st-poelten-2026-12-25
inkscape output/s-bus-st-poelten-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/s-bus-st-poelten-a1.pdf
```

### Tests

In each city's folder: `python3 -I -m unittest discover -s tests -t .` (under a minute). They check the helpers on small made-up networks and compare every build step of the city's quick maps with saved fingerprints (Innsbruck, Gmunden and St. Pölten have none yet); `python3 -I tests/steps.py check MAP` does the same for any map, also the slow ones.

## Notes

The project was developed with Claude Code. The design decisions, with the reasons behind them, are in the `CLAUDE.md` files (one for every city in this folder, one in each city's folder), open items in the `backlog.md` files, and what the next city needs in [`handover/`](handover/).

## Licences

- **Code** (`cities/*/scripts/`, `cities/*/tests/`): MIT, see [`LICENSE`](LICENSE).
- **Maps** (`cities/*/output/`): [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Each map carries the credits for its data; keep them when you use a map.
- **OpenStreetMap data:** the map background, tunnels, bridges, turning loops, the S-Bahn and all lines outside Vienna come from OpenStreetMap, © OpenStreetMap contributors, available under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/) ([copyright](https://www.openstreetmap.org/copyright)). The extracts in `cities/*/assets/osm/` are OSM data and are under the ODbL too.
- **Timetable data (Vienna):** lines and stops: Datenquelle: Stadt Wien – https://data.wien.gv.at (Wiener Linien – Fahrplandaten GTFS Wien), changed for these maps, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The feed itself isn't in this repository.
- **Font:** Ubuntu Sans, © Canonical Ltd, under the Ubuntu Font Licence 1.0; the font file and its licence are in each city's `assets/fonts/` (`UbuntuSans-copyright.txt`).
- **Mascots** (`docs/media/mascot*`, `surri*`, `tutti*`, `wuschl*`, `juchu*`, `hui*`, `lupo*`, `gisela*`, `dindon*`, `group*`): Bimbam, Surri, Tutti, Wuschl, Juchu, Hui, Lupo, Gisela and Dindon, made with Google Gemini (Nano Banana).
- **Songs** (`docs/media/Bim-Bam Goes the Tram.mp3`, `docs/media/Slow and Strong.mp3`): lyrics by Claude, music and singing made with Suno.
- **Style reference:** the [Stuttgart map](https://commons.wikimedia.org/wiki/File:Karte_der_Stadtbahn_Stuttgart_und_des_O-Bus_Esslingen.png) by Maximilian Dörrbecker (CC BY-SA 2.0) was used only as a model for the style. Nothing was traced or copied from it, and it isn't part of this repository.
