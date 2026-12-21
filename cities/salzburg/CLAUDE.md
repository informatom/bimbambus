# Graz: transit maps in the style of the Stuttgart map

This folder is **Graz's own copy** of the code, data and maps: since 2026-12-20, taken from commit `f1564e5`, the approved state of the three Graz maps. Nothing in it is shared with Vienna (`../wien`). The rules for every city, the working rules and the history of the split are in [../../CLAUDE.md](../../CLAUDE.md); open items for Graz are in [backlog.md](backlog.md). **Run everything from this folder.**

**Status (2026-12-20, approved by the user):** three maps in `output/`, each as SVG and print PDF:
- `s-graz-a4.svg` (2026-12-19): the S-Bahn alone, on A4 (the user is "happy with the look and feel").
- `s-tram-graz-a2.svg` (2026-12-19): S-Bahn and trams (green, with line numbers) on portrait A2.
- `s-tram-bus-graz-a1.svg` (2026-12-20): S-Bahn, trams and all 39 city bus lines (blue) on portrait A1.

**Inherited from Vienna:** the code started as a copy of Vienna's (one code base until 2026-12-20). How the parts both cities share were drawn (lines, stations, labels, names placed together, line numbers along the lines, turning loops, levels, page and legend) is described in [../wien/CLAUDE.md](../wien/CLAUDE.md) as of the split; where Graz differs, it's here. The copies may drift apart from now on: what's written here wins for this folder. The rule register in `../../handover/` says which rules hold where.

## Files

- `assets/osm/graz-2026-12-19/`: Graz's OSM layers (about 16 MB, in git; `bus_routes` was fetched on 2026-12-20 into this folder). `assets/fonts/`: Ubuntu Sans.
- `work/lines-graz/` (not in git): the extracted lines, the buses in `work/lines-graz/bus/`; made again with the commands below.
- `output/`: the three maps and their PDFs. The site maps.mittenin.at offers copies of the PDFs (see ../../CLAUDE.md).
- `scripts/`, `tests/`: as in Vienna's copy at the split (see ../wien/CLAUDE.md, Files). Vienna-only scripts and tools (`extract_line.py` for GTFS, `excerpt.py`, `tools/own/`, `legend_try.py`, `bus_cross_probe.py`, `sbahn_probe.py`) are still here; the rule register decides about them.

## Tests

`python3 -I -m unittest discover -s tests -t .` (Python's own `unittest`): the helpers on made-up inputs, and every step of the quick maps `s-graz-a4`, `s-tram-graz-a2` and `places-a1` against the fingerprints in `tests/data/` (`tests/steps.py`). The bus map `s-tram-bus-graz-a1` is checked on its own (`tests/steps.py check s-tram-bus-graz-a1`); its fingerprints were saved on 2026-12-20 from a build identical to `output/`.

**`places-a1`** (user, 2026-12-20; 19 s): the bus map's rules (A1 portrait, extra height below, line numbers, legend, cropped page; no districts) with all trams and 11 buses at the places of its rules (`PLACES_BUSES` in `tests/steps.py`): Jakominiplatz as a hub ("32 33" beside the tram badge "23"; 34 and 40 at their own dots), 52 and 52Z over the tram tunnel east of Hauptbahnhof, "32 nach Seiersberg" and "78 nach Gedersberg" apart from the S-Bahn's exit labels, the level crossing at Wetzelsdorf (S-Bahn on top; 31, 65, 74 brought in for the crossings), 62's tunnel at Schwarzer Weg. Before it, the quick maps had no buses, so the bus map's rules were only checked by its slow build. It isn't a real map: a change of its fingerprints only says to look at it (`work/test-places-a1.svg`).

`s-tram-bus-graz-a1` is slow, like Vienna's posters: `python3 -I tests/steps.py check s-tram-bus-graz-a1`. After a change you meant: look at the map, then `python3 -I tests/steps.py update [MAP ...]`.

## Graz (2026-12-19)

**What makes Graz different** is in `CITIES["graz"]` in `scripts/transit/settings.py`; `Spec.city` picks it, and `setup()` sets its values before anything reads them. They're in `PER_MAP` (`CITY_SETTINGS`), so read them as `S.NAME`: `CITY_NAME` (legend title, taken off station names), `LINES_DIR`, the S-Bahn's lines, colours and corridor rules, `RAPID_SAME`, `S_STRIPED`, `LEGEND_STAND`, `DISTRICT_NUMBERS`, and the settings below. The settings outside `CITIES` are still Vienna's values, from the time both cities shared one code base; the rule register in `../../handover/` says which of them Graz really uses.
- **The older copy `osm-graz`** (trams only, own tracks and stripes, from OSM, last worked on 2026-12-05) was deleted on 2026-12-20 (user); its history is in Claude's old session there, not in this repo. Two of its ideas were never taken over and are only recorded here: its `follow()` fix (each point on the nearest earlier line, not the last one within 25 m) and its tunnel rule (`layer` < 0 counts as a tunnel even without `tunnel=yes`).
- **The user's finding about Graz:** the bundle of up to seven tram lines between Hauptbahnhof and Jakominiplatz and the big crossing at Jakominiplatz were the hard part there; own tracks in colour work a lot worse than in Vienna. For the tram maps: one colour (green, Styria's) with line numbers along the lines, as on the red poster.
- **Planned maps** (user): S-Bahn on A4, S-Bahn + trams on A2 portrait (planned A3), S-Bahn + trams + buses on A1 portrait (planned A2): all three done (2026-12-20). Graz is smaller, so smaller paper.
- **City settings for trams:** `TRAM_COLOR`, `TRAM_CASING`, `TRAM_COLOR_WORD` (legend: "alle in Grün"), `LEGEND_TRAM_NUMBERS` (line numbers in the legend's samples) and `OSM_ONLY` (credits without GTFS). The title of a map without U-Bahn is made from what it shows ("S-Bahn und Straßenbahn").

**Badges of one station stay together** (user, 2026-12-19): they're placed as one row, which moves as a whole if a badge isn't free; a row of two or more is centred on the name (a single one starts at its middle). Found at Hauptbahnhof, where S7 had fallen back to a spot south-east of the station.

**S-Bahn (`s-graz-a4`):**
- **Data:** OSM only (`network=S-Bahn Steiermark`), five lines touch Graz: S1 (Spielfeld-Straß – Mürzzuschlag), S3 (Hauptbahnhof – Fehring), S6 (– Wies-Eibiswald, south via Puntigam like S1: right, user: "they meet later on"), S61 (– Deutschlandsberg) and S7 (– Köflach), both west via Köflacherbahnhof. Graz Stadion Liebenau (on S3's track) isn't in S3's relation and isn't drawn (user: probably no longer served). No tunnels in the city.
- **Colours: S-Bahn Steiermark's own** (user), from OSM: S1 `#00983a`, S3 `#e6007e`, S6 and S61 `#f39200`, S7 `#be1622`. A green S-Bahn next to green trams is fine (user: other line width, no parallels).
- **Stripes where lines share track** (user: "surprisingly nice"): S1 + S6, S61 + S7, S1 + S3 (+ S6) to Don Bosco. A line in `S_STRIPED` is striped wherever it's on the path of an earlier line in another colour (in Vienna: S45 on the blue lines).
- **Hauptbahnhof bold** (user), by a rule, not an exception: on a map without U-Bahn, stations where S-Bahn lines end are large, like U-Bahn ends.
- **Page:** A4 landscape (`fit_pdf.py ... A4`), at Vienna's A3 density (130 px per km); about 1.2x the size of Vienna's A3 map on paper. **Legend at 80 %** (`legend_scale`, user chose it over 100 and 65 % side by side): its text is then as large as the names. On A4 the page's height decides the scale, so a smaller legend doesn't make the map larger.
- **Legend without U-Bahn:** a separate branch in `full_legend()` (`s_rows`, `exit_`): heading "Linien", a sample in the colour of the line it names, every line with its ends, stripes, "Linie verlässt die Stadt", names (Don Bosco, **Hauptbahnhof**). Credits: OSM only. The footer's last line is the map's own date (`LEGEND_MADE`, "Karte vom 20. 12. 2026", typed by hand, beside Vienna's `LEGEND_STAND` in `settings.py`, for every map in this copy; change it when the maps change, user, 2026-12-20). On the A2 and A1 the taller legend grew the page by about 30 px at the top.

```sh
python3 -I scripts/fetch_osm.py assets/osm/graz-2026-12-19 --city graz   # 11 MB; Overpass refused about every other request on 2026-12-19, rerun for missing layers
python3 -I scripts/extract_sbahn.py assets/osm/graz-2026-12-19 work/lines-graz
python3 -I scripts/build_map.py s-graz-a4 assets/osm/graz-2026-12-19      # a few seconds
python3 -I scripts/tools/fit_pdf.py output/s-graz-a4.svg A4 output/s-graz-a4.pdf
```

**S-Bahn and trams (`s-tram-graz-a2`, 2026-12-19):**
- **Data:** OSM only, as Graz Linien's GTFS isn't used: the `tram_routes` layer (`route=tram` relations with their ways and stops, 1.0 MB, fetched 2026-12-19) and `scripts/extract_osm_routes.py`, adapted from osm-graz's `extract_osm.py`, which writes the same JSON as the GTFS extract (both directions with shape and stops). Nine lines: 1 3 4 5 6 7 16 17 23. Its Graz rules: 6 runs to Schulzentrum St. Peter (`MAIN`, the relation pair), 1 ends at Hilmteich/Botanischer Garten (`SHORTENED`; OSM still has it to Mariatrost; user: right; the bus E1 on to Mariatrost isn't drawn: OSM has no route for it, checked 2026-12-20, and what OSM lacks is left out, user), "/tim" is taken off stop names.
- **Green `#00843d`** with outline `#003a1b` (user: right), one colour for all lines, with line numbers along the lines as on Vienna's red poster (26 sets at 53 junctions).
- **Turning loops:** all 18 follow OSM's tracks; 23's loop at Jakominiplatz is fine (user). Crossings with the S-Bahn are all settled by OSM (trams below it).
- **Page: A2 portrait** (`POSTERS["A2"]`, zoom 2.65; user: "Definitely"). Tram names are 5.6 pt, as on Vienna's red A1 poster. First on A3 (zoom 1.6): the same text size, but about 20 % less room than Vienna's A1 poster, and names near Jakominiplatz were close to other stops. Then A2 landscape: fine, but Graz is taller than wide, so the left third was empty but for the legend (which isn't too large: on portrait it fills the strip above the city). On portrait the map is 1.26x larger on paper than on landscape A2.
- **Accepted as they are** (user): "Jakominiplatz" touches the end of "1 3 4 5 6 7" and line 7 (every position near it covers a line; it's "fine"), "KÖFLACHERBAHNHOF" crosses line 4, Puntigam a little.
- **Names are split after "/" first** (user, 2026-12-19, "Smart City/" over "Peter-Tunner-G."; before, at the hyphen nearest the middle), then at a hyphen, then at a space (`split_name()`, for end names and station names; the other tram names already tried "/"). Not in Vienna's copy.
- PDF like the Vienna posters (the page has the paper's shape): `inkscape ... --export-text-to-path`.

```sh
python3 -I scripts/fetch_osm.py assets/osm/graz-2026-12-19 --city graz tram_routes   # only this layer
python3 -I scripts/extract_osm_routes.py assets/osm/graz-2026-12-19 work/lines-graz
python3 -I scripts/build_map.py s-tram-graz-a2 assets/osm/graz-2026-12-19   # about 12 s
inkscape output/s-tram-graz-a2.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-graz-a2.pdf
```

**S-Bahn, trams and buses (`s-tram-bus-graz-a1`, 2026-12-20):**
- **Data (user): OSM's bus route relations, Graz Linien's day lines.** In OSM most have no `operator`, so they're found by number: city buses have two digits, with variants (31E, 34E, 41E, 48S, 52Z, 64E, 65A, 65E, 67E: **all of them**, user), regional buses three digits or X, night buses N. The layer `bus_routes` (`fetch_osm.py`, filter in its `CITIES`: network Verkehrsverbund Steiermark and that pattern; 126 relations, 4.3 MB) was **fetched on 2026-12-20**, into the folder of 2026-12-19. `extract_osm_routes.py ... bus` writes the 39 lines to `work/lines-graz/bus/` (city settings `BUS_DIR`, `BUS_NAME`: apart from the trams, as 30 or 41 would look like tram lines).
  - **Two directions per line:** the pair of opposite relations that are plain ("A => B", no "(via ...)"), then without gaps, then longest (the longest alone picked detours and school trips). Line 48 has no plain pair: **the weekday route** (user; `MAIN`: to Thal via Winkelstraße, back via Thaler See). 48S runs one way only and is drawn with one direction (`tram_route()` then uses it for both).
  - **Routes stop to stop** (`bus_route()`): the shortest way along the relation's own ways, one-way streets and roundabouts only their way unless `oneway:bus=no`. OSM's order of ways can't be relied on (line 65 jumped 2 km, roundabouts are entered halfway). No gaps are left.
- **Leaving the city** (`BUS_EXIT`, a city setting now): 32 Seiersberg, 48 and 48S Thal, 53 Stattegg, 58 Ragnitz, 78 Gedersberg, 80 Feldkirchen, from the relations' names. **72 isn't cut** (user: confirmed): both its ends are in Graz, it only passes through Raaba.
- **Crossings with the S-Bahn:** all 18 settled. Buses from OSM bring their own ways, so their bridges and tunnels count (62 under the railway at Schwarzer Weg), and a bus way that shares a point with the railway is a **level crossing: S-Bahn on top** (user; 8 places at Wetzelsdorf, Webling, Straßgang, Liebenau Murpark, Ostbahnhof). Vienna's GTFS buses have none of this, so nothing changes there.
- **Bus blue** as in Vienna (user: ok). **Paper: A1 portrait** (`POSTERS["A1-hoch"]`, zoom 3.75: A2 × √2); names 4.9 pt, as the buses reach further east and west than the trams. **The extra height goes below the city** (user: "push Graz upwards"; `Spec.paper_down`, `crop_page(down=True)`): the page grows up only as far as the legend needs.
- **Rules found on this map** (for Graz; with them, Vienna's maps got worse, so Vienna's copy doesn't have them):
  - On a map without U-Bahn, **tram ends with a name are hubs**: bus ends within `BUS_HUB` of one put their numbers in one label next to the tram badge (`add_numbers(beside=...)`; user: "perfect" at Jakominiplatz, before four badges round the dot).
  - **Badge rows never split**: if no position is free, the row goes where it covers least; left of a name it reads in line order.
  - **Line numbers along the lines may only touch names** (`HINT_ON_NUMBERS`, as for numbers): "1 6 16" went through HAUPTBAHNHOF.
  - **Lines less than 2.5 px apart count as one** for the line numbers (`HINT_TOGETHER`, Vienna: 1.5): a lone "1" for 28 px before Köflacher Gasse was "simply wrong" (user). On the A2 tram map this added "1 6 16" there and dropped a cramped "6" on 6's loop at Schulzentrum St. Peter (user: both fine).
  - **Buses cross tram tunnels on top** (user: 52, 52Z east of Hauptbahnhof): `draw_trams()` draws those pieces of bus line again between the tram tunnels and the surface tracks.
  - **Exits only share a label within one kind**: "32 nach Seiersberg" and "78 nach Gedersberg" had been put into the S-Bahn's labels nearby (user).
- "1 6 16" between Asperngasse and Köflacher Gasse has no room on this map (55 px against 46 free below the name, which lies across that line); left out, as "fit in what fits" says.

```sh
python3 -I scripts/fetch_osm.py assets/osm/graz-2026-12-19 --city graz bus_routes   # 4.3 MB
python3 -I scripts/extract_osm_routes.py assets/osm/graz-2026-12-19 work/lines-graz/bus bus
python3 -I scripts/build_map.py s-tram-bus-graz-a1 assets/osm/graz-2026-12-19   # about 45 s
inkscape output/s-tram-bus-graz-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-bus-graz-a1.pdf
```

## Open items

Open items for Graz are in [backlog.md](backlog.md), those for every city in [../../backlog.md](../../backlog.md). Add new ones there, and remove them when they're done.
