# Gmunden: a transit map in the style of the Stuttgart map

This folder is **Gmunden's own copy** of the code, data and map: started on 2026-12-25 (user: "the last tram city of austria missing before") as a copy of `../innsbruck` at commit `134e11d`: all lines from OSM, the newest tools, and a tram that runs on past the city limits. Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items for Gmunden are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels, line numbers, loops, page and legend are drawn is described in [../wien/CLAUDE.md](../wien/CLAUDE.md), and what later copies changed in [../graz/CLAUDE.md](../graz/CLAUDE.md), [../salzburg/CLAUDE.md](../salzburg/CLAUDE.md), [../linz/CLAUDE.md](../linz/CLAUDE.md) and [../innsbruck/CLAUDE.md](../innsbruck/CLAUDE.md), each as of its copy. What's written here wins for this folder. Taken out at the start: Innsbruck's map types, page sizes, lines, colours, second routes, stop names, background towns, the S-Bahn's extraction and the Hungerburgbahn. Still here but unused: the code for the U-Bahn, the S-Bahn, the Badner Bahn, trolleybuses and own tracks, `extract_line.py` (GTFS) and some tools.

**Status (2026-12-25):** **the map is done and approved by the user**: `tram-bus-gmunden-a3` (A3 landscape). All nine OSM layers are from 2026-12-25. The ships came later that day.

## Decisions (user, 2026-12-25)

- **One map: the tram and the buses.** There's no S-Bahn, and Gmunden is a lot smaller than the other cities. It's on **A3 landscape**, the tram in red, the buses in blue.
- **The lines**, from OSM's list (`work/overview.json`): tram 161 (Stern & Hafferl) and Citybus 511, 512 and 513. Left out: 516 (school days only), the Salzkammergut-Shuttles (10, 20, 21, 90, 95), the regional buses (505, 507, 517, 520, 521, 522, 524, 531, 533, 535) and the railway R170 (only its track is drawn).
- **The tram runs on past the town limits** as far as the sheet has room, and ends in "nach Vorchdorf", like Innsbruck's Stubaitalbahn (`TRAM_EXIT`, `Spec.beyond`). OSM has it twice: as a tram to Engelhof and as a Lokalbahn to Vorchdorf; the Lokalbahn's relations are used (`MAIN` in `extract_osm_routes.py`).
- **Gmunden alone, no neighbouring towns** in the background. Only the 513 leaves the town, for 280 m in Altmünster (Pensionatstraße, Sportzentrum); it's just drawn there. The 513's summer variant (Toscanapark Strandbad) is left out.
- **The ships on the Traunsee** (user, 2026-12-25; in summer only): two landing stages, Rathausplatz and Grünbergseilbahn, and lines that run off the sheet to Altmünster and Hoisn. Seeschloss Orth and Toscana aren't served any more (user); OSM still has Orth's stage. Hoisn is in the town too, but 3 km south of the sheet. Left out: the water taxi 30 from Traunkirchen.
- **The 511's long way back** is right, and its end stop is Sonnenpark.
- **Stops with several names in OSM** (`STOP_ALIAS`): Keramik (also Gmundner Keramik, Keramik/Kraftwerkgasse) and Salzkammergut Einkaufspark (also Kleinreith Gewerbepark).

## The map (`tram-bus-gmunden-a3`, approved by the user on 2026-12-25)

- **Cropped to the lines**, the sheet's spare width on the right (`Spec.page_right`), as far as the town's western end stays on it, so that the tram has room: it runs to just inside the right edge, past Baumgarten-Waldbach. `Spec.beyond` gives the side and the place where it's cut; another page or crop needs its own place.
- **The legend at the top right** (user; `Spec.legend_right`), at 65 %, where it covers none of the town. It's the first without an S-Bahn (`local_only` in `page.py`): trams and buses, the names (`LEGEND_NAMES`) and the line numbers.
- **No turning loops** (user: the 161 doesn't have one; `NO_LOOPS`), so the credits don't name them.
- **Line numbers where lines share an end stop but leave it different ways** (user: at Cumberlandpark and Krankenhaus it was unclear which line goes where; `HINT_SAME_END`).
- **The railway as a black line** (user; `RAIL_COLOR`), only as far as the town's data goes. Names keep clear of it. The legend doesn't explain it.
- **The ships** (`draw_ships()` in `steps/ships.py`, `SHIP_*` in `settings.py`, `Spec.ships`: the latitude where they end): OSM's routes, smoothed, dashed in dark blue below all other lines; one label below the ends of the ways to each destination (`SHIP_EXIT`), as one shared label didn't say which line goes where. The two piers are drawn: Grünbergseilbahn's is 90 m long, and without it the stop seemed to float (user). A row in the legend, "nur im Sommer".
- **The scale bar is 1 km long** (`SCALE_KM`); 5 km, as on the other maps, would be wider than the sheet.

```sh
python3 -I scripts/extract_osm_routes.py assets/osm/gmunden-2026-12-25 work/lines tram
python3 -I scripts/extract_osm_routes.py assets/osm/gmunden-2026-12-25 work/lines/bus bus
python3 -I scripts/build_map.py tram-bus-gmunden-a3 assets/osm/gmunden-2026-12-25   # output/tram-bus-gmunden-a3.svg, 7 s
inkscape output/tram-bus-gmunden-a3.svg --export-type=pdf --export-text-to-path --export-filename=output/tram-bus-gmunden-a3.pdf
```

## What's different here

- **Projection:** EPSG:31255 (Austria central); Innsbruck has 31254, the others 31256.

## Data

All from OSM. **The user downloads.** `python3 -I scripts/fetch_osm.py $PWD/assets/osm/gmunden-2026-12-25 --sh [layer ...]` writes `work/fetch.sh`, which the user runs: up to five rounds over two servers, keeping only usable files.

## Tests

`python3 -I -m unittest discover -s tests -t .`: the helpers on made-up inputs. All 79 pass (2026-12-25). No quick maps and no fingerprints yet (`QUICK` in `tests/steps.py`).
