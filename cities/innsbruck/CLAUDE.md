# Innsbruck: transit maps in the style of the Stuttgart map

This folder is **Innsbruck's own copy** of the code, data and maps: started on 2026-12-24 (user) as a copy of `../linz` at commit `9f4a151`: all lines from OSM, and the newest tools (curl downloads, neighbouring towns, a second tram-like kind of line). Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items for Innsbruck are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels, line numbers, loops, page and legend are drawn is described in [../wien/CLAUDE.md](../wien/CLAUDE.md), and what later copies changed in [../graz/CLAUDE.md](../graz/CLAUDE.md), [../salzburg/CLAUDE.md](../salzburg/CLAUDE.md) and [../linz/CLAUDE.md](../linz/CLAUDE.md), each as of its copy. What's written here wins for this folder. Taken out at the start: Linz's map types, page sizes, lines, colours, stop-name fixes, Leonding and Traun, and the O-Bus layers. Still here but unused: the code for the U-Bahn, the Badner Bahn, trolleybuses and own tracks, `extract_line.py` (GTFS) and some tools.

**Status (2026-12-25):** **all three maps are done and approved by the user**: the S-Bahn map `s-innsbruck-a4` (A4 landscape), the tram map `s-tram-innsbruck-a2` (A2 landscape) and the bus map `s-tram-bus-innsbruck-a1` (A1 landscape). All eleven OSM layers are from 2026-12-24.

## Decisions (user, 2026-12-24)

- **The map is Innsbruck and Rum; Völs, Aldrans, Lans, Sistrans, Natters and Mutters are background only** (woods, water, roads; not in the title). First Innsbruck alone, then measured: in Rum run tram 5 and buses 2A, A, F and T (up to 750 m from the border), in Völs only T, in Aldrans and Lans M, 6 and J.
- **All lines are drawn to their ends** (M all the way to Aldrans), except the Stubaitalbahn, see the tram map.
- **The lines**, from OSM's list (`work/overview.json`, 2026-12-24): S-Bahn S3 ("nach Brenner"), S4, S6 ("nach Garmisch"); trams 1, 2, 3, 5, 6, STB; IVB buses A, C, D, F, J, K, M, R, T, W and 2A (user: it runs at least five days a week, not seven; it really runs one way only, Neu-Rum - Exlgasse, as in OSM). Left out: 501-504 (to Hall and Eichat), other regional buses, night buses, the Sightseer, coaches, and regional and long-distance trains.
- **D is a circle line** with 12 stops (user); OSM has it as two halves, Mühlenweg - Schönblickweg and back another way.
- **The Hungerburgbahn** is on the maps (layer `funicular`), in its own colour.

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

## The tram map (`s-tram-innsbruck-a2`, user, 2026-12-24/25)

- **S-Bahn, trams 1, 2, 3, 5, 6 and STB in red, the Hungerburgbahn in amber, on A2 landscape** (`A2-quer` in `POSTERS`), cropped to the lines. Stop names 6.7 pt (Linz's tram map: 6.0 pt).
- **The Hungerburgbahn (HBB)** uses the code for Linz's trolleybuses, the second kind of tram-like line (`OBUS_*` in `settings.py`): amber `#e8a317` (user: "the amber works"; OSM's own pink is close to the S6's), routed on the layer `funicular`, without turning loops (`NO_LOOPS`).
- **The Stubaitalbahn runs on past the city limits** as far as the sheet has room (user, instead of a cut-out): `Spec.beyond` gives the latitude where it's cut, just after Mutters Feldeler, with "nach Fulpmes". Its part outside the city doesn't count for the crop, so the sheet and the scale stay the same. Another page or crop needs its own latitude.
- **Background for Natters and Mutters** (user: "add some background as well?"), and later Sistrans, for bus M: six layers downloaded again with these towns. The S-Bahn map was built before that; built again, it would show them too.
- **The legend at 65 %**, at the bottom left, like the S-Bahn map (user: "too big again"; at 65 % "now it's fine"). Its main text is 5.6 pt, its smallest sample names 4.3 pt. The names' texts start right of the longest sample (`x_names` in `page.py`), as HAUPTBAHNHOF ran into its text.
- **Names:** tram 5's end "Rum Bahnhof" shares the S-Bahn's name Rum (`STOP_ALIAS`); Bergisel's name is further down, clear of the 6 (`names_below`).

```sh
python3 -I scripts/extract_osm_routes.py assets/osm/innsbruck-2026-12-24 work/lines tram
python3 -I scripts/extract_osm_routes.py assets/osm/innsbruck-2026-12-24 work/lines funicular
python3 -I scripts/build_map.py s-tram-innsbruck-a2 assets/osm/innsbruck-2026-12-24   # output/s-tram-innsbruck-a2.svg, 15 s
inkscape output/s-tram-innsbruck-a2.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-innsbruck-a2.pdf
```

## The bus map (`s-tram-bus-innsbruck-a1`, approved by the user on 2026-12-25)

- **Everything on the tram map and the 11 IVB buses, on A1 landscape** (`A1-quer`, A2 × √2; user). Stop names 6.5 pt.
- **T and R are drawn with both of their routes** (user): their trips take turns, each route every 30 minutes in OSM. T ends at Mühlauer Brücke or Rum Bahnhof, R runs via Baggersee or Lönsstraße. `SECOND` in `extract_osm_routes.py` names the second pair of relations, which becomes directions 2 and 3; `second_route()` in `trams.py` finds the stretches that aren't drawn yet.
- **Stops** (`stop_nodes()`): a relation's stop positions and platforms are merged, platforms that are ways too. Without that, D lost most of its 12 stops, M Aldrans Felseneck, and C, F and R one each. K's Botanischer Garten is also Botanikerstraße in OSM; the first is used.
- **Background for M** (user): its stops Dorf, Perlachweg and Hackenhof are in Sistrans.
- **Names:** F and T share the name Rum with the S-Bahn and tram 5; Mühlauer Brücke may sit further from its stop (`names_far`).
- **The legend's sample for numbers beside a line** shows real lines (`LEGEND_BESIDE`; "1–4 6" named a tram 4, which doesn't exist). Corrected on the tram map too.

```sh
python3 -I scripts/extract_osm_routes.py assets/osm/innsbruck-2026-12-24 work/lines/bus bus
python3 -I scripts/build_map.py s-tram-bus-innsbruck-a1 assets/osm/innsbruck-2026-12-24   # output/s-tram-bus-innsbruck-a1.svg, 57 s
inkscape output/s-tram-bus-innsbruck-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-bus-innsbruck-a1.pdf
```

## What's different here

- **Projection:** EPSG:31254 (Austria west) instead of the other cities' 31256, which would tilt the map by 3.6° (now 0.8°).
- **Line names without a number** (STB, buses named by a letter) sort after the numbers.
- **The box `NEAR`** in `extract_sbahn.py` ends at 47.355° north: further on, the S6 to Garmisch came back into it near Scharnitz, which looked like a gap.

## Data

All from OSM. **The user downloads with curl.** `python3 -I scripts/fetch_osm.py --overview` prints the command for the list of lines (tags only, to `work/overview.json`). `fetch_osm.py DIR --sh [layer ...]` writes `work/fetch.sh`, which the user runs: up to five rounds over two servers, keeping only usable files.

## Tests

`python3 -I -m unittest discover -s tests -t .`: the helpers on made-up inputs. All 78 pass (2026-12-25). No quick maps and no fingerprints yet (`QUICK` in `tests/steps.py`).
