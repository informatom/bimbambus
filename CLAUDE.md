# Vienna transit map in the style of the Stuttgart map

Goal: find out whether a map of Vienna's public transport like the [Wikipedia map of the Stuttgart Stadtbahn](https://commons.wikimedia.org/wiki/File:Karte_der_Stadtbahn_Stuttgart_und_des_O-Bus_Esslingen.png) can be generated **programmatically**. The Stuttgart map was probably drawn by hand on top of an OpenStreetMap (OSM) background.

This is a **geographic** map: lines follow their real routes on a real background. It isn't schematic. The schematic (octilinear) maps are in the separate project `../vienna`.

**Status (2026-12-16):** there are four finished maps in `output/`, and open items are in [backlog.md](backlog.md). Since 2026-12-15 all are built with the new GTFS feed (see Data sources) and have the legend with pieces of map (see Bus poster, Legend). Since 2026-12-16 their pages are cropped to the lines and stops (see Page), so everything prints about 1.2 times larger.
- `u-s-wien-a3.svg`: the A3 map with the U-Bahn, the S-Bahn and the Badner Bahn (see Schnellverbindungen). It replaced `ubahn-wien.svg`, phase 1 with the U-Bahn only, which the user had renamed and extended on 2026-12-02; that map is in commit `53de570`. Its lines were added one at a time (U4, U6, U3, U1, U2); the maps from each step are in the git history up to commit `2423877`.
- `u-s-tram-wien-a1.svg`: phase 2, an A1 poster with the U-Bahn, all 29 tram lines (red), the Badner Bahn and all stop names (see A1 poster). Since 2026-12-14 with tram line numbers along the lines, as on the bus poster. **The user calls this version final (2026-12-14).** The last A3 tram version, with lines 1, 2, 71 and D, is in commit `3c06f62`.
- `u-s-tram-wien-a1-farben.svg`: the same poster in colour (Tableau 10), with every tram line on its own track beside the others (see Colour experiment). The user called it "amazing". **Both A1 posters stay.**
- `u-s-tram-bus-wien-a0.svg`: an A0 poster, the red tram poster plus all 118 day bus lines in blue, with bus stop names, line numbers along the lines at junctions and a legend with pieces of map as samples (see Bus poster). Moved to `output/` at the user's request on 2026-12-13.
- **Names** (user, 2026-12-16): what's on the map, then `wien`, then the paper size, the same for the file and the map type in `MAPS` (`build_map.py u-s-tram-wien-a1 ...`). The Badner Bahn is on all of them, so it isn't in the names. Until 2026-12-16 they were `schnellverbindungen-wien`, `oeffis-wien`, `oeffis-wien-farben` and `oeffis-bus-wien` (map types `schnell`, `oeffis`, `oeffis-farben`, `bus`); older commits and notes use those. The test map options `schnell` and `bus` (after the lines) keep their names. The U-Bahn-only check map stays `ubahn` (`work/ubahn-wien.svg`). The step fingerprints don't include where a map is written, so a new name only renames `tests/data/steps-<map>.json`.

## Decisions (user, 2026-12-01)

- **Phase 1 was U-Bahn only.** The user first said trams would make the map too crowded, but later asked to try line 1 (see Trams). On 2026-12-02 they had the A3 map renamed to `schnellverbindungen-wien` (now `u-s-wien-a3`) and the S-Bahn and Badner Bahn added. **Keep it without trams** unless the user says otherwise. The decisions below about the U-Bahn still apply to it.
- **Area:** the city limits.
- **Colours:** only the Vienna U-Bahn colours for now. The GTFS `route_color` values used are U1 `#E3000F`, U2 `#A862A4`, U3 `#EF7C00`, U4 `#319F49`, U6 `#9D6830`.
- **Start with U4 only**, because it has the most complex shape. Measured on 2026-11-10's main routes, it's 1.7x as long as the straight line between its ends (U2: 1.6x) and has the most total turning. U4 alone doesn't test crossings, shared stations or parallel lines.
- **U-Bahn lines that run together are drawn in parallel, not striped.** They don't share tracks: at Längenfeldgasse, U4 and U6 run next to each other on separate tracks. The user decided this for the metro only, so ask again for types of transport that do share tracks, such as trams.
- **Which line is on top (from the user):** U6 is above U4. U3 is below U6 at Westbahnhof and below U4 at Landstraße. Later lines are drawn on top, so keep the order `U1,U3,U2,U4,U6`. That order is right at every crossing except Praterstern, which is in `ON_TOP`. The legend and file name list the lines in number order. U1 is below U3 (at Stephansplatz) and below U4 both times (at Karlsplatz and Schwedenplatz). **U2 needs a different order at different crossings:** it's above U1 and beside U4 at Karlsplatz, below U1 at Praterstern, above U3 at Volkstheater and below U4 at Schottenring.
- **No badge at Alaudagasse**, even though nearly half of U1's trains start or end there. It's drawn as a normal stop.
- **"Mitte-Landstr."** is fine as the label for the U3/U4 station.
- **The tunnels on all five lines are right**, according to the user. They confirmed U1's separately. For U2, they only answered "1" to the numbered question, then said the metros are fine. For the others: "100% accurate" when asked about U6, then "yes" when asked about U3 with a note that U4 was still unconfirmed. Don't remove or merge their tunnel sections, even the short ones.
- **Labels may cross lines if they're easy to read.** On the map with U1, "Kettenbrückengasse" and "Stephansplatz" cross U1, and "Schwedenplatz" touches it. Claude wanted to split the names over two lines and add more label positions, but the user said no: "Let it as it is." Don't change how labels are placed or split just because the script lists an overlap. A label that seems to belong to another station is still a mistake.
- **Two labels are always to the left of their station**, at the user's request: "Museumsquartier" and "Burggasse-Stadthalle", which makes room for it. They're in `LABEL_LEFT`. "Museumsquartier" isn't shortened to "MQ". It crosses U3, but is easy to read.
- **Commit directly to `main`** ("everything on main"), even if default instructions say to create a branch first. Still only commit when the user asks.
- **Pushing:** `origin` is the user's private Gitea. The user pushes there every now and then; Claude only pushes when asked.
- **Keep everything inside the project folder** (see Files). Don't put files in temp folders outside it, even if default instructions say to, and don't let scripts read from `../vienna` or system folders.

## Run

Run from the project folder. The scripts use the host's Python with packages that were already installed (shapely, pyproj, Pillow, requests).

```sh
python3 -I scripts/fetch_osm.py assets/osm/2026-12-01     # skips layers already there
python3 -I scripts/extract_line.py U4                     # about 15 s; writes work/lines/U4.json
python3 -I scripts/extract_line.py U6
python3 -I scripts/extract_line.py U3
python3 -I scripts/extract_line.py U1
python3 -I scripts/extract_line.py U2
python3 -I scripts/build_map.py U4 assets/osm/2026-12-01  # test map of one line; writes work/u4.svg
python3 -I scripts/build_map.py ubahn assets/osm/2026-12-01    # U-Bahn only, writes work/ubahn-wien.svg (to check, see below)
python3 -I scripts/extract_sbahn.py assets/osm/2026-12-01  # S-Bahn from OSM; writes work/lines/S*.json
python3 -I scripts/extract_line.py trams BB                # (only BB is needed here)
python3 -I scripts/build_map.py u-s-wien-a3 assets/osm/2026-12-01  # about 40 s; writes output/u-s-wien-a3.svg
```

**Map types** (since 2026-12-12): each finished map is an entry in `MAPS` in `build_map.py` (`ubahn`, `u-s-wien-a3`, `u-s-tram-wien-a1`, `u-s-tram-wien-a1-farben`, `u-s-tram-bus-wien-a0`), with its lines, types of transport, page (`POSTERS`) and output file. The first argument is its name. The old form (lines, OSM folder, `parallel`, trams or `schnell`, page such as `a1`, `farben`) still works, but only for test maps, which always go to `work/`. A new map is a new entry; settings that differ between maps go into `Spec`, not into argument positions.

**Tests** (since 2026-12-16; user: building whole maps to check every change is "development like in the 80ies"): `python3 -I -m unittest discover -s tests -t .` (about 20 s; Python's own `unittest`, nothing to install).
- `tests/test_helpers.py`: the helpers in `scripts/transit/` with small made-up inputs (0.1 s): geometry, colours, abbreviations and splitting names, Roman numerals, line order, OSM levels, `crop_page()`.
- `tests/test_lines.py`: the larger helpers on small made-up networks in metres or px (0.6 s): `shared_runs()`, `join_shared()` (parallel, stripes, `BESIDE`), `move_beside()`, `follow()`, `attach()`, `turning_loop()` and `split_point()` (tracks given as OSM ways, with a surface and a tunnel loop at one place, as at Schottentor), `own_tracks()` (two lines side by side, and swapping once), `place_label()` and `place_together()`. Each test was checked by breaking its helper on purpose; the one change not caught is the 10x weight of overlapping names in `place_together()`, as the spacing between names keeps them apart there too.
- `tests/test_steps.py`: every step of the quick maps (`ubahn`, `trams-a3`: the A3 tram test map) against saved fingerprints in `tests/data/steps-<map>.json` (`tests/steps.py`: after each step, a hash of each field of its result, of the context and of the SVG so far; `build()` in `build_map.py` calls a hook after each step). A failure names the first step and the fields that changed. The test maps go to `work/test-<map>.svg`, never to `output/`.
- After a change you meant: look at the map, then `python3 -I tests/steps.py update [MAP ...]`. `python3 -I tests/steps.py check MAP` checks one map, also the slow ones (`u-s-wien-a3` and the three posters; their fingerprints were saved on 2026-12-16 from builds identical to `output/`).

**Speed** (2026-12-16): profiled with `cProfile` (a small script that runs `build()` with a timer as its step hook). Nearly all the time was inside shapely, not in Python: the same question asked hundreds of thousands of times, one point or one box at a time, against a whole line or every name so far. Asked in one go with an index, it gives exactly the same numbers: `distances()` (point to geometry, via `segment_tree()`), `points_along()` (only where a tiny difference can't matter: `shared_runs()` recomputes points within 1e-6 m of its limit exactly) and `overlap_sum()` (only shapes whose box meets). Every map stayed byte-identical. Bus poster 8 min to 3.5, red poster 2.5 to 1.5, colour poster 3.5 to 1.5, A3 1 min to 40 s, tests 36 to 20 s. The user closed the item at that point (2026-12-16). If it's ever taken up again, profile first. What was left: on the bus poster most of the time is `tram_names`: `place_together()` (about 40 s, a quarter of it its own Python loop), each label try's overlap with the one huge shape of all routes, `follow()`'s `project()`, `draw_buses` (about 25 s). **Rust** (the user's idea; `cargo` is installed) only pays off for a loop that stays in Python, such as `place_together()`'s search; it would place names differently unless it takes numpy's random numbers from Python; call it through `ctypes` (no crates, no `pip`). Saving each step's result to skip unchanged steps would help little: name placement depends on almost everything before it, and some results hold functions that can't be pickled.

`scripts/check_subway_shapes.py` compares the lines' shapes and checks U4's stops.

**A4 excerpts at true size** (user, 2026-12-14): `scripts/excerpt.py` cuts an A4 page (landscape; `portrait` as a last argument) out of a finished poster, centred on a U-Bahn station, at the poster's print scale, and repeats its credit line at the bottom. The user approved both Schwedenplatz excerpts, which are in `output/` (since 2026-12-16; made again after the crop and printed by the user the same day):

```sh
python3 -I scripts/excerpt.py output/u-s-tram-wien-a1.svg Schwedenplatz output/u-s-tram-wien-a1-schwedenplatz-a4.pdf          # red A1 poster
python3 -I scripts/excerpt.py output/u-s-tram-bus-wien-a0.svg Schwedenplatz output/u-s-tram-bus-wien-a0-schwedenplatz-a4.pdf  # bus poster (A0)
```

## Files

- `assets/`: everything the scripts need, plus reference material
  - `gtfs/`: copy of the feed (267 MB, not in git)
  - `osm/<date>/`: OSM layers (about 18 MB)
  - `fonts/`: Ubuntu Sans, used to measure labels, and its package's copyright file. The SVG refers to the font by name, so it must be installed wherever the map is viewed.
  - `reference/`: Commons data about the Stuttgart map (not in git). The user had the image deleted; the link at the top of this file still leads to it.
- `scripts/`: all scripts
  - `build_map.py` (about 120 lines): the map types (`Spec`, `MAPS`), the arguments and `main()`, which runs the steps that build one map in drawing order (since 2026-12-16). The steps are in `transit/steps/`: `setup` and `finish` (`base.py`: page, background, districts; district numbers, legend, scale bar, credits, writing the file and the report), `draw_metro`, `station_places` and `metro_labels` (`metro.py`), `draw_rapid` (`rapid.py`, S-Bahn), `tram_routes` and `draw_trams` (`trams.py`), `draw_buses` (`buses.py`), `tram_names` (`names.py`: names and line numbers of trams and buses), `legend_rows` and `crop` (`page.py`). Each step takes the shared context `ctx` (`Context`: the map's settings and page, `px()`, `path()`, the SVG list `ctx.svg` and the report) and the results of the earlier steps it needs, and returns its own result (a `SimpleNamespace`). Steps unpack what they use at their top; a new value that a later step needs goes into the step's result. The helpers are in `transit/`: `settings.py` (all settings), `osm.py` (loading the data), `geometry.py`, `metro.py` (U-Bahn), `trams.py` (trams and buses), `own.py` (own tracks and colours of the colour poster), `colours.py`, `labels.py` and `page.py` (district numbers, crop, legend). **Settings that differ between maps** (`PER_MAP` in `settings.py`, such as `PX_PER_M` and the tram text sizes) are set by `main()` for each map and read as `S.NAME` (`from transit import settings as S`); `from transit.settings import *` leaves them out on purpose, so that no module keeps the default by mistake. `build_map.py` adds `scripts/` to the import path itself, because `python3 -I` leaves it out.
  - `tools/`: helpers for checking and trying things, not part of the build (since 2026-12-16): `crop.py` (previews), `sheet.py` (close-ups of every tram end), `legend_try.py`, `bus_cross_probe.py`, `sbahn_probe.py` and `own/` (own tracks, one place at a time). Each says at its top how to run it. One-off scripts (probes, patches, the four-colour search) were deleted on 2026-12-16 (user): their results are in this file, and each stage's maps are in git.
- `work/`: not in git. Kept: the extracted lines (`lines/`), the U-Bahn reference map (see All tram maps) and the own-track input (`own/`). Everything else there (test maps, previews, logs) is temporary: delete it when done. Old previews can be made again from the maps in git (`git show COMMIT:output/…` and `scripts/tools/crop.py`).
- `output/`: the finished maps (see Status) and **every valid artifact made from them** (user, 2026-12-16: "I see all valid - as in non broken artifacts as output"), such as the print PDFs. Earlier the same day the user had said "we only create .svg artifacts": the PNG of the A3 map (for fosstodon.org, which doesn't accept SVGs) and the idea of poster PNGs were dropped then. The script writes all test maps to `work/`; delete them and any preview PNGs when you're done.
  - **Print PDFs** of the three posters (`u-s-tram-wien-a1.pdf`, `u-s-tram-wien-a1-farben.pdf` on A1, `u-s-tram-bus-wien-a0.pdf` on A0; user, 2026-12-16): exactly their paper size, all text converted to shapes, so the print shop doesn't need Ubuntu Sans (a few seconds each): `inkscape output/u-s-tram-wien-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/u-s-tram-wien-a1.pdf`. The Schwedenplatz A4 excerpts are here too (see Run). **Make the PDFs again whenever their SVG changes**, so they never show an older map; `pdffonts` lists no fonts if all text became shapes.

## How the map is drawn

Settings are in `scripts/transit/settings.py`, the steps in the modules beside it (see Files).
- **Line:** averages the GTFS shapes of both directions (usually 3–4 m apart on U4 and U6, 30 m at most; usually 10–11 m on U1 and U3, up to 40 m on U1 and 67 m on U3), then smooths the result. Smoothing moves it by up to 3.3 m. Coordinates are in EPSG:31256 (metres).
- **Lines that run together:** `join_shared()` looks for stretches of at least 200 m where two lines are no more than 25 m apart. It puts both lines on one path (`stripes`) or side by side (`parallel`, so each moves about 40 m from the shared path). They return to their own routes over 250 m. Tunnels and stations are matched to the real routes first, then moved with the lines.
  - U4 and U6 run together for about 600 m at Längenfeldgasse. Before they're moved, their GTFS shapes come as close as 0.3 m. In the parallel version, U6 starts on the right (seen towards Margaretengürtel) and crosses over U4 after that section.
  - **Exceptions at single stations** are set in `settings.py`. Use them instead of changing the limits for the whole map:
    - `BESIDE`: U2 and U4 at Karlsplatz. They're 57–92 m apart there, too far for the 25 m limit, but each line is drawn 92 m wide, so U4 would partly cover U2.
    - `ON_TOP`: U1 over U2 at Praterstern. A piece of U1 (about 260 m) is drawn again on top of U2. Its dark outline is slightly shorter than its colour, which almost hides the seam.
  - `stripes` is still in the script, but isn't used for the U-Bahn. It looked busy there, because the section is short and mixes normal and tunnel colours.
  - Sections where three or more lines run together aren't supported, and each new line needs an outline colour in `CASING`.
- **Stations:** average of both directions' stops, moved onto the line (by less than 1 m on U4, up to 3.3 m on U3 and U6). Stations with the same name share one marker and label. If the lines' stops are at least 3 px apart on the map, the marker is stretched to reach them all (all ten shared stations except Schwedenplatz, which has a normal dot). With three or more stops, the marker is a straight line between the two furthest apart if it also reaches the others (Karlsplatz). Karlsplatz has a larger marker, a bold label and a U2 badge because U2 ends there. This relies on the names matching exactly, so check it for each new line.
- **Tunnels:** drawn in a lighter tint where the line's nearest OSM track (up to 40 m away) has `tunnel=yes`. The limit used to be 30 m, but U3's averaged line is up to 32 m from the tracks where its directions are far apart. Sections under 100 m take on the style next to them. The user has confirmed them for all five lines (see Decisions), including the short sections on U4.
- **Background:** OSM water, woods, parks and main roads (secondary and above, without tunnels), cut off at the city limits. **No more elements** (user, 2026-12-16): besides these, only district boundaries and numbers; no built-up areas, industry, railways or area names.
- **Districts** (user, 2026-12-16; `districts` in `Spec`, on the four finished maps, not on the U-Bahn check map): the lines between the 23 districts (OSM layer `districts`), thinner than the city boundary and in its purple (`DISTRICT_COLOR`, `DISTRICT_W`), and each district's number in Roman numerals (`roman()`, `district_numbers()`, `DISTRICT_SIZE` 34 px, upright with letter spacing, as the font has no italic). The numbers are placed **last**, so no name moves for them: where the visible part of the district (not under the legend) has most room, at least 10 px from lines and stops and 3 px from names and labels (on A3 the U-Bahn names aren't in `taken`, so they're passed separately). The text's box is kept as far as it can be from all of these and from the district's edge: positions on a grid in each district, then a finer grid around the best, with the distances from a spatial index (`short_pieces()` cuts long lines into short pieces so that it stays fast; names and dots stay whole, because a number can lie inside a name's box, far from its outline: "XV" once sat on "Hütteldorfer Str."). Using the text's box matters for wide numbers: XVIII once lay on S45 at Gersthof (the user agreed the new spot is better). A first version, which cut the free area out of the district and used `polylabel`, took 8 minutes on the red poster. The build lists numbers with little room.
- **Labels:** tries eight positions with horizontal text at three distances (`LABEL_GAPS`) and uses the one with the lowest cost. Overlaps add to the cost, and so does being less than 12 px from another station (`OTHER_CLEAR`), because the label would seem to belong there. Once all labels are placed, those not at termini can move to better positions. Long names are split at a hyphen if there is one. To put a label to the left of its station, add it to `LABEL_LEFT` in `settings.py`. These labels are placed right after the termini, so the others make room for them. After each change, check which other labels moved. Adding these two moved no others.
  - **No overlaps doesn't mean the labels are right.** The first U3 map had "Schweglerstr." under the Johnstraße dot and "Stubentor" under the Stephansplatz dot. Neither label touched a line, so only looking at the map showed the mistake. The distance rule fixed both and moved only five labels. Check each label's dot by eye for every new line, and look at both lists the script prints: `overlaps` and `labels close to another station`.
  - On the U3/U4/U6 map, no labels are close to another station. The only overlap is at Zieglergasse and rounds to 0 px². That label is a little further from its dot than the others.

**Page (user, 2026-12-16):** the A4 test prints showed the text was too small, so the finished maps (`crop` in `Spec`) are cropped to the lines and stops instead of the city: the drawing in px stays the same, only the frame is smaller, so on the same paper everything (map, text, lines, legend) is larger. `crop_page()` takes the outermost lines and stops (so the points where S-Bahn lines leave the city count too), adds `MARGIN` for names at the edge and a strip for the credits, then grows the page to the left and up as little as it can for the legend (top left) to be clear of lines and stops, and to the right and down for the scale bar; on posters, to the paper's shape on the legend's side. The SVG's viewBox then doesn't start at 0 0. Names keep clear of the legend (the frame has a hole for it). The build prints the gain ("page: ... larger on paper"): A3 1.20x, both A1 posters 1.19x (tram names now 5.6 pt instead of 4.7), the bus poster 1.15x (tram names 3.8 pt instead of 3.3); the user finds the bus poster "perfectly scaled" and the A3 map good. The cropped page cuts off parts of the city with no lines (Lobau, the northern tip), and the legend covers some Wienerwald inside the city, which is fine (user). The U-Bahn-only check map isn't cropped, so it stays comparable. On A3, "S50 nach Eichgraben-Altlengbach" has less room and now touches its line.
- **Legend size (user, 2026-12-16):** legend text no larger than the names on the map; A3 is the reference ("font sizes are balanced": names 17 px, legend text 22 px, headings 28 px). On the A1 posters the legend, scale bar and credits were enlarged twice (`frame_scale` 2), which the user found "huge"; now A1's `frame_scale` is 1 in `POSTERS`, so all three have the A3 balance (user: "nice catch" for the scale bar and credits, then "perfectly sized"), and the legend's samples are at map size. The bus poster keeps `frame_scale` 2 (the user finds it "perfectly scaled").

## Schnellverbindungen (2026-12-02)

`u-s-wien-a3.svg`: the A3 U-Bahn map with the S-Bahn and the Badner Bahn (`u-s-wien-a3` in `build_map.py`). The U-Bahn is drawn as before; the rest is placed around it.

**Decisions (user):**
- **Colours:** S-Bahn blue, with pink for the Stammstrecke and green for S45, the two busiest corridors. The colours are OSM's (`#159dd9`, `#fd8fb4`, `#bdd542`).
- **One stroke per corridor:** one pink Stammstrecke, and one blue line where several lines run together. S1–S4 and S7 are under the pink line on the Stammstrecke. S60 runs under it from Meidling to Südtiroler Platz ("the blue tracks there can go"), and S60 and S80 are one line from there to Grillgasse. S60 curves into the pink line at Südtiroler Platz; the user approved the curve (`S_EASE`).
- **Closure:** the Stammstrecke is closed for repairs (Praterstern–Hauptbahnhof, and S7's track to St. Marx). It's drawn in yellow and black with a crossed circle, as on the Stuttgart map, and the legend says "gesperrt (Bauarbeiten)". Remove this when it reopens (see backlog).
- **Shared stations use the U-Bahn's marker and name**, even where the names differ: Wien Mitte is "Mitte-Landstr." and Wien Hauptbahnhof is "Südtiroler Pl. - Hbf." (`RAPID_SAME`). Other names match without "Wien " or "Bahnhof ".
- **Abbreviations on this map:** "gasse" to "g.", "platz" to "pl." and "bahnhof" to "bf." (Westbf. and Franz-Josefs-Bf.; the user confirmed both).
- **Badner Bahn stops stay without names** (user, 2026-12-03): dots, like tram stops on A3.
- **Names that cross lines** are fine (user, 2026-12-13), because the pale outline keeps them readable: "Südtiroler Pl. - Hbf." (the blue line), "Kettenbrückeng." (U1 and the Badner Bahn) and "Tscherttegasse".
- **U6 and the Badner Bahn near Tscherttegasse:** the Badner Bahn is on top (user). OSM gives both the same level, so the script lists it as `SAME LEVEL`.

**How it's drawn:**
- `extract_sbahn.py` chains each relation's ways. Where the chain has a gap (the closure), it fills it with the shortest way along OSM's tracks without sharp turns (`railway=rail`, and `railway=construction` for the closed tracks) and adds the stations on it. Some relations end on a siding at Praterstern; it then starts the way on further back and says what it left out.
- `build_map.py` averages both directions where they're within 25 m; where they're further apart it takes the shorter one (at Süßenbrunn, one direction of S2/S7 loops under the Nordbahn). Lines are cut at the city limits, but S1 leaves the city between Leopoldau and Süßenbrunn and comes back, so the line runs from where it first enters to where it last leaves.
- Lines on the same track share one path (`follow()`, 40 m; blue lines 70 m). A stretch only counts as closed if no line runs there as usual.
- S45 is striped green and blue where it shares track with a blue line (Penzing–Hütteldorf, at Heiligenstadt).
- S-Bahn lines are as wide as the U-Bahn and are moved beside it where they would cover it, like trams. The Badner Bahn is narrower (6 px).
- Crossings: the U-Bahn is drawn below the S-Bahn, and the S-Bahn below the Badner Bahn, unless OSM's `layer`/bridge/tunnel says the lower one is higher. U2 is above S80 at Stadlau, and U6 above S40 at Spittelau.
- **Ends:** where S-Bahn lines or the Badner Bahn end in the city, there's a badge. Names are only large where a U-Bahn line ends. Where lines leave the city: "S2 nach Mödling", "BB nach Baden".
- **Badner Bahn stops** are small dots. They only share a name with a station they're at (Karlspl., Meidling, Matzleinsdorfer Pl.), and never stretch its marker.
- Names keep 3 px between them, and labels avoid BB dots as they do stations. "Südtiroler Pl. - Hbf." goes below its station (`RAPID_LABEL_AT`), because above it was beside Quartier Belvedere. 38 of the 99 U-Bahn names moved compared with the U-Bahn-only map, most by a few px.
- The script lists stations near a U-Bahn station that it didn't merge (`NOT merged`), for checking.

**On the A1 posters (user, 2026-12-03):** both posters have the S-Bahn too, drawn and merged as on A3. The Badner Bahn stays as it was (with the trams, striped where it shares track).
- S-Bahn station names are in capitals, like the U-Bahn's (Claude's choice; the rule "capitals for the U-Bahn only" now means "for U-Bahn and S-Bahn"). Names aren't shortened beyond the A1 rules (no "pl.", "bf.").
- Trams are moved beside S-Bahn lines like beside the U-Bahn, and are above the S-Bahn unless OSM's levels say otherwise (S-Bahn bridges are drawn again on top). At Gersthof, OSM gives 41 and S45 the same level, but 41 is below S45 (user), and it's drawn right: 40 runs on the same path there, and its crossing raises S45.
- **All 44 tram/S-Bahn crossings checked by the user** (2026-12-13, one by one). OSM's levels were right except at two, set in `TRAM_CROSSING`: tram 1 is above the Stammstrecke at Radetzkyplatz (near Wien Mitte; OSM puts the S-Bahn higher), and S45 is above tram 2 near Ottakring (OSM puts the tram higher). With the new feed (2026-12-15), 25, 26 and 27 pass under S1 between Hoßplatz and Floridsdorf (user; OSM gives the same level). The build marks these with `user` and their position in px.
- **Rule (user): on the posters, colours of trams may be close to those of the wider U-Bahn and S-Bahn lines.** Don't change tram colours because of that, for example the tram blue next to the S-Bahn blue.
- 14 tram names are no longer repeated because an S-Bahn station shows them (such as Rennweg, Franz-Josefs-Bahnhof, Quartier Belvedere). Result: 315 names placed together, 65 shown by U-Bahn or S-Bahn stations, 57 cross a line; the same two imperfect names as before.
- "GERSTHOF" is at the bottom left of its station (`POSTER_LABEL_AT`): on the left (colour poster), it pushed "Schöffelg." onto the line and the Alsegger Str. stop.
- The A1 builds now take about 1.5 minutes each (red and colour; 2026-12-16, see Speed).

## Bus poster (A0, 2026-12-12)

**Decisions (user):**
- **A0** (1189 × 841 mm), like the red tram poster (all trams red), plus all **bus lines in blue**. It's built from `build_map.py` as a new entry in `MAPS`, not a copy of the script. Before it, `main()` was cleaned up (map types instead of argument positions).
- **Day lines only:** 124 in the feed (no N lines, `SEV BB`, `U2E` or `ZF`).
- **Bus stop names** (user, 2026-12-13, replacing "dots without names" from 2026-12-12): **only stops whose name isn't on the map yet, as large as tram names.** A name counts as shown if a U-Bahn or S-Bahn station, a tram stop or a bus end has it within 300 m (`SAME_STATION`); stops with the same name within 200 m share one name; further apart, both get it, which is fine (user, 2026-12-13; such as "Brüßlg." in Ottakring). "Mommsengasse" is about as close to Argentinierstraße as to its own stop, which is fine (user, 2026-12-13). A name only counts as shown if it matches exactly or in a part separated by "/", not by a comma: the bus stop "Schedifkaplatz" has a name of its own next to the tram end "Meidling, Schedifkaplatz", and the user says that's right too. They're placed together with the tram names (`place_together()`). Ends have a name with the line numbers in blue, unless a U-Bahn station or tram end already shows it.
- **Bus end badges at their own end dot** (user, 2026-12-14, "option 2"): before, a line's numbers went to the first stop with its end's name, so 43A's badge at Neuwaldegg was far from where 43A ends, and 51A's "Ottakringer Bad" was at 46A's stop (the user spotted both). Now each badge is beside the dot where its line ends; lines that end at the same dot share one. **Except at U-Bahn hubs** (user): an end within 100 m of a U-Bahn station marker (`BUS_HUB`) has its numbers in one label beside the U-Bahn name, as before ("26A 27A 27B / 93A 94A" at Kagran); at their own dots, badges crowded the station marker, and 65 badges overlapped something (15 with this rule). Further from the station (34A at Floridsdorf), at its own dot. Badges at their own dot also try a second ring 9 px out (`BUS_BADGE_GAPS`), so that 59A no longer covered "Eichenstr.". Large end dots are only drawn at real ends.
- **Legend** (user, 2026-12-14, after the Wiener Linien network map `assets/reference/Gesamtnetzplan_Tag.pdf`, whose look the user doesn't like but whose legend is good): `full_legend()` (`full_legend` in `Spec`). **On all four maps** (user, 2026-12-15: "should be applied to all the maps"), each with only what it shows: the red poster has red tram samples, BB/tram stripes and "37 38" as numbers; the colour poster has three lines side by side with a white stop bar and the colour groups in two columns; A3 has no tram section, the wide Badner Bahn with its dots, normal names ("Hütteldorf" bold for U-Bahn ends) and "pl." and "bf." in the abbreviations. The U-Bahn-only check map keeps the old legend. On A3 (`compact`), the columns are narrower (470 instead of 700 units), so the panel keeps clear of "S40 nach St. Pölten"; it covers part of the Wienerwald inside the city, which is fine (user). The footer wraps to the panel. Samples are small pieces of map (a line with a station, an end, its badge; a fork with line numbers; the one-way triangle; a shared station; stripes; tunnel; closure), in sections "Schnellverbindungen", "Straßenbahn und Bus" and "Namen" (capitals, normal, bold, "g. = gasse, str. = straße"), with a "Datenstand" footer (`LEGEND_STAND`, update it with a new feed). German only. Samples are twice the map size: at map size they were far too small beside the legend text. The panel is 217 × 176 mm and fills the empty corner over the Wienerwald. The user liked the first version: "No critique at all." To try changes in seconds, `scripts/tools/legend_try.py MAP OUT.png` (MAP: `u-s-wien-a3`, `u-s-tram-wien-a1` or `u-s-tram-bus-wien-a0`) puts it into the finished map, with that map's transform.
- **U-Bahn names** (user, 2026-12-13): more of them overlap something than on A1, because they also avoid bus lines, but none bothered the user (the worst is Dresdner Str., with tram 2 and a bus through it). The pale outline around the dark text keeps names readable and helps the eye follow the line below; the user called it "a good choice".
- **Line numbers along the lines** (user, 2026-12-13, `hints` in `Spec`, `HINT_*`). **Along the line**, in its colour with the pale outline, printed over the line. **Two spaces between numbers, no "·"**: the line shows between them ("the line is it"). **A line that runs one way only** on a stretch gets a triangle (▶ ◀) pointing its way, beside its number; the line is its shaft. Ubuntu Sans has no ▶ or ◀, so it's drawn as a shape (`HINT_ARROW`). The user confirmed the directions at Pohlgasse (9A) and Spitalgasse (40A).
  - **Where (rule B, user):** first only at Spitalgasse and Pohlgasse ("incredibly good"); then the user asked for a strict rule rather than picking places. Numbers go next to every junction where someone following a line could take a wrong turn: where a line turns while another goes straight on, or where lines join or split. **Plain crossings count for buses only** (user): with rule B alone, the Pohlgasse grid had almost no numbers, because 9A turns where no other line is. Not where a line only ends: its end label shows it (`HINT_END`, 300 m). **A line's own two directions** count too: where a separately drawn direction splits off or meets the line again, and, for buses, where it crosses it. The user also tried "splits only, no bus crossings", side by side with this: it left the Pohlgasse grid bare again, so crossings for buses stay (`HINT_BUS_CROSSINGS`; "it really renders nicely").
  - **Schottentor:** one end label per level (user, 2026-12-14: one label, not one row, per level, so that each is small and easier to place): "43 44" left of the station, below U2, beside its loop (`NUMBERS_LEFT`: nearest free spot left of the tram dot), and "37 38 40 / 41 42" beside the name (user, 2026-12-14; the red poster's version is "perfect"); on the bus poster, that label goes above U2, between the name and the stop, and Landesgerichtsstraße moves left for it (user; `NUMBERS_LEFT`, "above") (user: then the loops need no numbers). On both posters with line numbers (`spec.hints`). "37 38 40 41 42" on Währinger Straße just before Schottentor (it touches "SCHOTTENTOR") is "really good" (user, 2026-12-14): keep it.
  - **Along curves** (2026-12-14): each number and triangle sits on its own piece of the line, turned to follow it; the numbers of one stretch may turn by up to 60° in all (`HINT_CURVE`) and never upside down. Before, a stretch needed one straight piece for all its numbers, and 69 long curved stretches ("54A 54B", "13A 14A", "46A 46B") had none. The user saw them side by side and had found no glitch before: the missing numbers only show as gaps.
  - **Result (2026-12-14):** 1056 sets of numbers at 1377 junctions; 335 stretches have no room, 21 of them too curved, the others too short (mostly between close junctions, or many numbers such as "43B 49A 50A 50B 52A 52B", about 450 m). The build lists them all, longest first, with their position.
  - **How many:** a stretch between two such junctions gets its numbers once in the middle if it's at most 800 m long, else close to each end (within `HINT_NEAR`, 400 m, about 15 mm on A0): twice at most (user).
  - How: the script walks along each drawn line in 2 px steps and notes which lines of the same colour are within 1.5 px. A change shorter than 12 px is a crossing; a line turns there if its direction changes by more than 35° (`HINT_TURN`). A direction is one-way if only one GTFS shape of the line is within 25 m of the stretch. Numbers are placed before all names, so the names avoid them, and avoid other lines, names and each other. Pieces too short or too curved for the numbers get none (the build lists them under "no room").
- **Buses are thinner than trams.**
- **26E isn't drawn** (user): it was the replacement bus for tram 26 until 2026-12-11. The new feed (2026-12-14) no longer has it, and 26 runs in full again.
- **Bus blue `#2a52be`** (user, 2026-12-13: "yes"). The user finds the first full poster "a lot less crowded" than expected (buses rarely share a street with another line) and "pretty elegant", and likes how the smoothing draws bends and loops. The user then asked for labels for bus stops (see above).
- **Bus/S-Bahn crossings (user, 2026-12-13)** where OSM says nothing (`BUS_CROSSING`): the S-Bahn is on top for 47A at Penzing and Hütteldorf, and for 5B and 11A at Heiligenstadt (they pass under S40 and S45 at the bus station); the bus is on top for 12A at Westbahnhof, 42A at Gersthof (Simonygasse–Czartoryskigasse) and 95A at Aspern Nord. 15A is on top at Grillgasse (S60) and Simmering (S80), as OSM's road bridges say.
- **Ask about crossing levels right away** (user, 2026-12-13: "if you have questions on crossing-levels, ask!", and "why don't you ask?" when Claude worked around an unclear case in code first). Ask as soon as one is unclear, with the stops on both sides, before changing code for it.
- **Font:** the user likes Ubuntu Sans ("really readable, also when zoomed out") and plans to use it more.
- **Scale:** everything except the map itself (text, line widths, dots, legend, scale bar, credits) is smaller than on A1, **also on paper**: the user will print it at A0 in a copy shop. So the map is twice as large as on A1 compared with the text (`zoom` 4 in `POSTERS`), and on the A0 print everything else is 71% of its A1 size: tram names 3.3 pt, tram lines 0.38 mm. On A0, the legend, scale bar and credits are twice their A3 size (`frame_scale` 2); on A1 they were too until 2026-12-16, when the user found them "huge" there (see Page).

```sh
python3 -I scripts/extract_line.py buses                  # about 15 s; 118 day lines on REF_DATE, writes work/lines/13A.json etc.
python3 -I scripts/build_map.py u-s-tram-bus-wien-a0 assets/osm/2026-12-01  # about 3.5 min; writes output/u-s-tram-bus-wien-a0.svg (A0)
```

**How it's drawn (Claude's choices so far, not yet confirmed by the user):**
- The map type `u-s-tram-bus-wien-a0` in `MAPS`: the red tram poster (all trams, S-Bahn, Badner Bahn) on A0, plus all bus lines. Test maps: add `bus` or `bus=13A,2A` after the page (`... parallel 1,2,D A0 bus=13A,2A,3A`, about 1 min).
- **Extraction:** `extract_line.py buses` takes lines called a number and a letter, without replacement services (`Ersatzverkehr`). 20B, 38B, 39B didn't run on the old `REF_DATE` (a Tuesday), so they aren't drawn; with the new feed there are still 118.
- **Colour:** `#2a52be` (`BUS_COLOR`), because the feed gives buses the Badner Bahn's `#0A295D`. Lines 2.6 px, with outline 3.6 px (trams 4 and 5.5).
- **Routes:** `tram_route()` without loops: both directions averaged where they're within 25 m, the other direction drawn separately where it takes another street for at least 150 m (one-way streets, such as 13A in the 8th district). For buses, a return to the main line shorter than 60 m only crosses it (`BUS_BRANCH_GAP`): before, 9A's direction 1 on Gatterholzgasse was cut where it crosses Pohlgasse, and its northern 150 m were missing (the user spotted it, 2026-12-13). This changed 17 bus lines, and added stretches to 36B, 44A, 44B and 63A. Buses have no OSM track network, so their ends are where the GTFS shapes end.
- **Same street:** `follow()`, like trams, so buses on one street share a path. Where a bus would cover a U-Bahn, S-Bahn or tram line for at least 150 m (`BUS_BESIDE_MIN`), it's moved beside it.
- **Above or below:** buses are above the U-Bahn and S-Bahn and below the trams. The U-Bahn is drawn again on top where OSM says it's on a bridge. For the S-Bahn, `bus_s_top()` decides on the real routes, in this order: a railway bridge (`rail` layer) that crosses the bus route, S-Bahn on top; a road bridge or tunnel (`roads` layer, main roads only) that crosses the railway; the S-Bahn in a tunnel or a cutting, bus on top; the S-Bahn's track higher than 0, S-Bahn on top. **A bridge only counts if it crosses the other route there**: a bridge within a few metres may be over a stream. The drawn crossing is matched to the nearest real one of the same bus line, with any S-Bahn line and up to 250 m away: where S-Bahn lines share a drawn path, the drawing crosses elsewhere (15A near Simmering, 200 m from the real crossing at Grillgasse). Of 85 crossings, this settled 78 (at Erzherzog-Karl-Straße, 26A goes through an underpass, so S80 is on top); the user decided the other 7 (`BUS_CROSSING`, see Decisions). The build lists any that are still unclear. Before, the build put S-Bahn tunnels (level −1) in its "same level" list; the bus was on top there, which is right. `scripts/tools/bus_cross_probe.py` lists all crossings with what OSM says, in 10 seconds.
- **Stops:** `tram_stops()` puts stops with the same name on one line into one dot. For buses, only if they're within 100 m of each other along the line (`BUS_STOP_MERGE`): bus directions often take different streets, and the average of both was up to 2 km from either stop. "Montecuccoliplatz" (58A, 58B) was drawn about 300 m away, at the Küniglberg loop, until the user spotted it (2026-12-13). Its six platforms are up to 350 m apart, so it now has three names, each at its own stops; the user approved this ("spot on!"). Trams merge as before (at most 151 m apart, at Arthaberplatz), so the tram posters don't change.
- **Leaving the city:** 26A, 70A and 71A are cut at the city limits with "nach Groß-Enzersdorf", "nach Kledering" and "nach Schwechat" (`BUS_EXIT`, like the S-Bahn). Other lines only have stops a few metres outside; the build lists any stop more than 150 m out.
- **Names:** a bus end with a name already on the map (a U-Bahn station within 300 m, a tram end, or another bus end) gets no second name; the others get a name of their own, like tram ends. Its badge is at its own dot (see Decisions). A tram stop with the same name as a bus end nearby doesn't get a second name. Tram and U-Bahn names avoid bus lines and dots.

## Trams

### A1 poster (2026-12-02)

**Decisions (user):**
- **Size:** text and lines suit A3, so scale them to suit A1 and add all lines and names at once. **Tram names are 4.7 pt.**
- **CAPITALS only for U-Bahn names**, so that they stand out. Tram names use normal text. (Tram names used to be in capitals.) The A3 map uses normal text for all names (the user confirmed this); on `u-s-wien-a3`, names are shortened as on A1 (see Schnellverbindungen).
- **Line numbers along the lines** (user, 2026-12-14): as on the bus poster (`hints`, see Bus poster), for the trams; with them, Schottentor has one end label per level. 159 sets of numbers at 149 junctions; 33 stretches have no room, among them "37 38 40 41 42" on Währinger Straße before Schottentor (too short on A1). Not on the colour poster.
- **Abbreviations:** "gasse" becomes "g." as well as "straße" becoming "str.". On the poster, this also applies to U-Bahn names (the user confirmed this).
- **Schottentor:** lines 37, 38, 40, 41 and 42 have a turning loop in the tunnel (Jonasreindl). **Lines 43 and 44 have no tunnel.** The label with the line numbers has two rows.
- **Turning loops:** all of Vienna's trams drive in one direction only, so **every end has a turning loop, and all loops must be closed**.
- **Badner Bahn:** in its blue (`#0A295D`, as in the feed), with red and blue stripes where it shares track with trams. It ends at Schönbrunner Allee.
- **"KARLSPLATZ" goes on the left of its station**, because on the right it was where Schwarzenbergplatz really is (`POSTER_LEFT_SIDE`: left, top left or bottom left). It's now at the bottom left and crosses U4, but is easy to read.
- **"MUSEUMS-/QUARTIER" is split over two lines** to keep it close to its stop (`POSTER_BREAKS`, posters only).
- **Names:** keep "Bahnhof Meidling" and "Hauptbahnhof" as well as the U-Bahn names. It's OK to show only the U-Bahn part of names with "/", such as Heiligenstadt/12.-Februar-Platz.
- **Crossings:** all crossings with U-Bahn bridges are right. The user corrected the tunnels at Schottentor, and confirmed the others (2026-12-13): Erzherzog-Karl-Straße (25, about 130 m), and 6, 18 and 62 near Matzleinsdorfer Platz.

```sh
python3 -I scripts/extract_line.py trams BB
python3 -I scripts/build_map.py u-s-tram-wien-a1 assets/osm/2026-12-01   # about 1.5 min; writes output/u-s-tram-wien-a1.svg
```

**Page:** 841 × 594 mm (8552 × 6040 units), with the city twice as large as on A3 (0.26 px per m). On paper, U-Bahn names are 4.7 pt and U-Bahn ends 7.0 pt, and tram ends are 5.3 pt. Tram lines are 0.54 mm wide and U-Bahn lines 1.18 mm. The legend, scale bar and credits have the same size in px as on A3 (since 2026-12-16, see Page; before, twice as large). These sizes are from before the crop, which makes them 1.19x larger. `a1` also halves the smoothing and `BESIDE_DIST`, and gives a more detailed background. **After every change, check that the U-Bahn-only map is still identical** (see All tram maps). A3 tram test maps have changed since `3c06f62`, because they now have loops and the new capitals.

**Turning loops:**
- **In GTFS, each loop is split in two:** the arriving direction has the way in, and the departing one the way out. At some ends, part of the track between them is missing. Using just one direction, or averaging both, leaves loops open.
- `split_point()` finds where the directions stop running side by side. `turning_loop()` then follows OSM's tracks (`tram_tracks`) in the direction of travel and without sharp turns: from there past the arrival and departure stops, and back. The main line only runs between the two ends.
- It tries every track close to the arrival stop and keeps the best way round. Using just the first one gave Baumgarten (52) a 2,671 m loop instead of 153 m.
- **Distance can't tell levels apart.** At Schottentor, the two loops are almost on top of each other, so the script once chose the wrong one. `LOOP_TUNNEL` sets this from what the user said. Add any similar places there.
- All 59 loops follow OSM's tracks (two for each tram line, one for the Badner Bahn). **After every change to routes, look at a close-up of every end**, not just the numbers. `scripts/tools/sheet.py SVG OUT_PREFIX` puts them on two numbered sheets in about 10 s, on any of the three posters (on the colour poster it also finds the end bars). U-Bahn bridges hide parts of the loops at Kagran, Josefstädter Straße and Hausfeldstraße.

**Tunnels:** loops use OSM's tags along their tracks. Other sections use the nearest track, whether in a tunnel or not. Tunnels are drawn first, so they never cover tracks above them.

**Badner Bahn (`BB`):**
- **Stripes:** it's striped red and blue where it shares track with trams (about 6.2 km, mainly with 1 and 62), and solid blue elsewhere. Claude chose stripes because these lines really share tracks, unlike the U-Bahn lines. The user agreed.
- **End:** it's drawn as far as Schönbrunner Allee (`CUT`), where it leaves the city, with a "BB nach Baden" label. The stop is about 20 m outside the city limits. That's also where the user ended it in `../vienna`.
- **Other end:** its stop "Oper" is called "Oper/Karlsplatz" here, so its "BB" label is at Karlsplatz (`STOP_ALIAS`). Its own track by the Opera is solid blue.
- The U-Bahn is in a tunnel at all its crossings (U1, U4 and U6).

**Placing names:** `place_together()` places 328 names at once. 31 more are at ends, and 51 use names the U-Bahn already shows.
- Each name has many possible positions, at five distances and with one to three lines of text. The best 130 are used. The search starts with a lot of randomness and ends with none. It runs once for each of three seeds, and the best result is kept, so it's always the same.
- The cost counts overlaps with names, dots and labels (10x) and with lines (1x). Being too close to another stop, or not clearly closer to its own, also costs a lot. Names also need some space between them: "Stollgasse" and "Mariahilfer Str./Kaiserstr." once looked like one name.
- **No overlaps doesn't mean the names are right.** When names could move far from their stops, there were no overlaps, but "Blechturmgasse" was next to Laurenzgasse. Check the `names closer to another stop` list, and look at the map.
- Normal text needs space below the line for letters like "g"; capitals don't. Only trim that space if all the names are in capitals.
- **Result:** one small overlap (Mariahilfer Str./Kaiserstr., 12 px²), one name slightly closer to another stop (Schöffelg.: 14 px from its own, 12 px from Alsegger Str.), and 42 names crossing a line. Some U-Bahn names cross lines too, and "KARLSPLATZ" crosses U4. The user finds all of these good enough (2026-12-13). Moving just one name can also move tram names far away, so check the whole map after every change.
- **U-Bahn names** also avoid tram lines. At U-Bahn ends, the name and badge are placed together, because Karlsplatz's U2 badge once hid a tram line. `LABEL_LEFT` isn't used on A1.
- **Matching names:** a final " U" is ignored, as in "Stubentor U" and "Vorgartenstraße U".

### Colour experiment (2026-12-02)

**The user's idea:** colour tram lines in groups, Stuttgart style. It's a separate poster: **both posters stay**, the red one (`u-s-tram-wien-a1.svg`) and the colour one (`u-s-tram-wien-a1-farben.svg`), as the user decided. The user first wanted the mixture of the lines' colours on shared track. **After seeing it, they switched to stripes** ("I declare failure on my idea of mixed hues"). The colour poster with mixtures is in commit `72bbbaa`.

```sh
python3 -I scripts/build_map.py u-s-tram-wien-a1-farben assets/osm/2026-12-01   # about 1.5 min; writes output/u-s-tram-wien-a1-farben.svg
```

- **Own tracks (user, 2026-12-02):** no shared track and no stripes on the colour poster. Every tram line, and the Badner Bahn, has its own track beside the others. **Stops on shared track are one white bar across all lines that stop there. Lines are thinner: 0.39 mm with their outline** (`OWN_W`, `OWN_CASING_W`; the user asked for about 0.40 mm, so five lines are about 2 mm). This version replaces the striped one, which is in commit `45d1d12`.
  - `own_tracks()` runs after `follow()`, so lines on the same track are exactly on one path. It moves each line sideways by its slot in the bundle. A line goes on the side where it leaves the bundle (where it is when the lines are `OWN_KEEP` line widths apart, or the way it turns if the other line ends there). Two lines that come in on one side and leave on the other swap once, in the middle of the track they really share. **No unnecessary crossings** (user, 2026-12-03): how a stretch end is judged was fixed one case at a time (`side()`):
    - where the lines go next decides first, along the direction of the shared track over its last 40 m (`OWN_END`), counting turns of up to 120° and only the piece of the line there (not its other direction on a nearby street); only if that's unclear, how far apart they are at the end;
    - if one line's turning loop goes round the other (5 and O at Praterstern), that end doesn't decide;
    - a stretch that neither line can decide (a second street of both lines, as 62 and the Badner Bahn) keeps the order they have on their main lines (`from_main()`).
    - The build lists pairs that cross twice within 1 km. The 12 left are all unavoidable: a line runs through another's loop (5/O, 2/12, 1/BB, 62/D), two lines use both streets of a block (2/9, 62/BB), a second direction has to cross (9/44), or nested loops at a shared end (27/30, and 37, 38, 40, 41 at Schottentor).
    - To work on one place: `scripts/tools/own/capture.py` saves the input of `own_tracks()` to `work/own/` (about 1.5 min, once), `scripts/tools/own/pair.py 5 O [--at x y radius] [--dbg]` runs it for just those lines in 2 seconds and draws them, `scripts/tools/own/twice.py` runs it for all lines (30 s). That point is the same for all lines there, so a line crosses several at once, as 9 crosses 18 and 6 between Urban-Loritz-Platz and Westbahnhof. Each pair's stretch is recorded by both lines, and the longer view wins: 9 is two pieces there (main line and loop), and its two halves used to choose different sides, which left a gap between 6 and 18 (the user spotted it).
  - Lines stay side by side until they're two line widths apart, so they don't touch where they split. Changes of position are smoothed over about 25 m.
  - **Beside a U-Bahn line** (where `move_beside()` moved the tram), the bundle grows away from the U-Bahn instead of around its middle. Without this, the 6/9/18 bundle on the Gürtel covered U6.
  - **Colours: Tableau 10** (user, 2026-12-03, chosen over Paul Tol's "muted" set in a side-by-side comparison; the user dropped the four colours). `spread_colours()` gives each line one of the ten: lines side by side must differ, all lines that share track at all should differ (they all do, also the five on Währinger Straße and the lines on the Ring), each colour is used about three times, and none is close to the Badner Bahn beside it. Local search from 20 starts, always the same result. The legend lists the tram colours in two columns under "Straßenbahn". The four-colour version (`neighbour_colours()`, lines only differing from their neighbours) is in commit `b4c58e1`.
  - **Rule (user):** tram colours may be close to those of the wider U-Bahn and S-Bahn lines.
  - Turning loops at shared ends (Burggasse, Stammersdorf, Dornbach, Kaiserebersdorf) are side by side too. At Schottentor, the five tunnel loops are drawn as rings inside each other, mostly hidden under the surface loop of 43/44; the user is fine with it.
- **The striped version (commit `45d1d12`):** four colours chosen so that lines that share track and split again at both ends (as on the Ring) differ, while bundles that end together (such as 37–42 to Schottentor) may share one. A one-off script (since deleted) sorted all pairs: 27 meet and split, 32 are bundles, 4 are one inside the other. Others searched for the groups and compared colours in OKLab. The four are at least 0.205 apart; closest to the U-Bahn is magenta and U2 (0.113). Before that, one colour per line by area, in commit `4b9bef2`.
- **Colours:** outlines are a darker shade of the line's colour, and tunnels a lighter shade. With all lines coloured, the legend has no red tram row.
- **Line numbers:** each number has its own colour within the combined label. On light colours, the number is black.
- **Why the mixtures didn't work:** they often looked like one of their lines. On Währinger Straße, the five-line mix (`#e99602`) was almost the same as line 40 (`#eb9500`), and the Ring mix (`#2d8ac2`) almost the same as line 1 (`#1f86cd`).
- **Previews:** `scripts/tools/crop.py SVG OUT.png X0 Y0 X1 Y1 WIDTH` (map units, as in the viewBox) fills the background (`--export-background`). Without it, close-ups far into the page were partly transparent, and the transparent part looked black. The map itself was fine.

### All tram maps

**Decisions (user):**
- **Style:** all trams are red (`#C00808`, as in the feed) and thinner than the U-Bahn. They all have the same colour, so lines on the same track look like one line.
- **Names:** the ends have a name and line numbers. On A3, other stops are just dots, unless at least 3 lines cross there. On A1, every stop has a name.
- **Tram text:** smaller than U-Bahn names on A3 (ends 13 px bold, crossings 11 px; see above for A1). Line numbers are **combined into one label**, such as `37 38 40` (without "·" since 2026-12-14, user: saves space; the colour poster never showed it). Labels with more than four numbers have at least two rows (`ROW_NUMBERS`).
- **Shared ends:** the line numbers are grouped. **Never repeat a name that the U-Bahn already shows** (the first 29-line preview had "Schottentor" seven times).
- **Line 1 at Karlsplatz:** showing both directions' routes is right.
- **File:** the tram map is a separate file (`u-s-tram-wien-a1.svg`), and the A3 map has no trams.
- **Crossings:** the user knows them all by heart, so ask them whenever the data isn't clear.

```sh
python3 -I scripts/fetch_osm.py assets/osm/2026-12-01 tram_tracks   # only this layer; already in assets/
python3 -I scripts/extract_line.py trams BB   # all 29 lines and the Badner Bahn; lines can also be listed, e.g. 1 2 D
python3 -I scripts/build_map.py U1,U3,U2,U4,U6 assets/osm/2026-12-01 parallel 1,2,71,D   # about 25 s; A3 test map, writes to work/
```

The A3 test map still works (checked 2026-12-16, about 20 s), so it's the quickest test for tram code; its names aren't tuned (Schwedenplatz is on Herrengasse, Kettenbrückengasse touches the U2 badge).

Only the map types in `MAPS` write to `output/`. `all` and both posters stand for `FINAL_TRAMS`, so update that list if the lines change. Any other selection is a test and goes to `work/`.

- **The U-Bahn must not change:** without trams, the script must still produce exactly the same map as the reference: build `ubahn` (it writes `work/ubahn-wien.svg`) and `cmp` it with `work/ubahn-wien-ref-2026-12-14.svg`. Until 2026-12-15, the reference was `output/ubahn-wien.svg` in commit `53de570`; the new feed's stop coordinates moved Aspern Nord by 4 px and Thaliastraße by 2 px, so the reference is now the `ubahn` build with the feed of 2026-12-14. If it's lost, build `ubahn` from the commit that switched to that feed. Check this after every change, and also that the maps in `output/` are unchanged (`git diff --quiet output/`; the bus poster takes 3.5 minutes, so only build it when bus or poster code changed). Trams are placed around the U-Bahn's lines, names and badges.
- **Stops depend on the date:** trams use only the trips on `REF_DATE` (2027-01-12; with the old feed 2026-11-10). On the dates checked, line 1 stopped at Parlament in March and June 2026, but not from mid-September on. The U-Bahn still uses the whole feed.
- **Directions on different streets:** they're only averaged where they're at most 25 m apart. Elsewhere, the line follows direction 0. If direction 1 takes another route for at least 150 m, it's drawn as well.
- **Beside the U-Bahn:** where a tram would cover a U-Bahn line for at least 300 m, only the tram is moved beside it.
- **Shared track:** where a line's real route is within 25 m of an earlier line's for at least 100 m, `follow()` puts it exactly on the earlier line's path. Stops with the same name on this track share one dot.
- **Names where lines cross (A3 only):** `crossing_stops()` needs at least 3 **tram lines on the map** and at least 3 different neighbouring stops. Without the second condition, shared track on the Ring would add names where the routes don't split. U-Bahn lines don't count. With four lines, the only new names are Börse and Schwarzenbergplatz. With 29, there would be 20.
- **Names the U-Bahn already shows:** the tram name, or a part of it separated by "/", must match a U-Bahn station within 300 m, as in Parlament/Volkstheater. "Hauptbahnhof" and "Südtiroler Pl. - Hbf." don't match.
- **Above or below:** trams are above U-Bahn lines, unless OSM says the U-Bahn is on a bridge; then a piece of it is drawn again above the tram. Trams are always below U-Bahn stations and names. For lines 1, 2, 71 and D, U6 is above line 2 at Josefstädter Straße and above D near Spittelau. The U-Bahn is in a tunnel at all other crossings. The user confirmed both bridges. With 29 lines, OSM doesn't say bridge or tunnel at three crossings, but the user says the tram is on top at all of them, as the script already draws it: U4 is below the surface where 6 and 18 cross it near Margaretengürtel, and 25 is on a bridge above U2 near Aspern Nord.
- **Tram tunnels** are lighter, like the U-Bahn's (see A1 poster). Only `tunnel=yes` counts, not `building_passage`. The user confirmed where line 1's tunnel near Matzleinsdorfer Platz starts and ends.
- **29 lines on A3:** the lines were readable, but some names covered others. The A1 poster replaces this preview.

## Reference map

By Maximilian Dörrbecker (Chumwa), 2806 × 2713 px PNG. Its Commons page confirms that the background uses OSM data, but doesn't say how the lines were drawn. The notes below come from looking at the image (version of 2024-11-05). Points marked (?) are guesses.

**Background**
- Muted, so the lines stand out: pale base, grey built-up areas, pale red industrial areas (?), pale green woods, blue-grey water, white roads and thin grey railway tracks.
- Thin purple administrative boundaries. District and area names are in pale purple italics, with wider letter spacing for the larger areas. There are no street names.

**Lines**
- Thick, smooth lines with a thin dark outline. They follow the real route, but fine detail is simplified.
- Colour shows the **line group** (such as Tallängslinien) or type of transport, **not the individual line**. Lines in the same group share one stroke.
- Where two groups share track, the stroke alternates between both colours along its length. They aren't drawn as parallel lines.
- Some sections have a lighter tint, including the city centre. These are probably tunnels (?).
- A yellow and black dashed section with a crossed circle near Rosensteinbrücke probably marks a closure (?).

**Stations and labels**
- Stops are small white dots with a black outline. Termini and some other important stations have larger dots and labels.
- Station names are black with a pale outline. They're horizontal almost everywhere; a few are diagonal where space is tight (Esslingen). Long names are split over two lines, and "Straße" is shortened to "Str.".
- Small line numbers in the group colour run along the route. In the crowded centre, the letters A, B and C refer to a small key listing the lines.
- Square badges with line numbers mark the termini. Most are filled; a few are white with a coloured outline, probably for lines or trips that only sometimes end there (?).
- Where S-Bahn lines leave the map, a badge and text show where they go ("nach Herrenberg").

**Frame:** white panel with rounded corners, title and legend (grouped by operator) at the top left, and a scale bar at the bottom right.

## What is likely to be hard

The background and the line routes come from data. The difficult parts are the choices the mapmaker made by hand:

1. **One clean stroke per route:** merge both directions, parallel tracks, route variants and lines that share track, without changing the route or making false connections.
2. **Shared sections:** work out which lines use each section, for the two-colour strokes and line numbers.
3. **Label placement:** place station names, line numbers and badges without overlaps, especially in the centre. Expect to need a way to correct positions by hand. Keep corrections in a file, so they survive regeneration; never edit the generated map.
4. **Simplifying:** smooth the lines and reduce background detail to suit the map's scale.
5. **Grouping Vienna's lines:** Stuttgart's line groups have no obvious equivalent here. Phase 1 avoids this by using the U-Bahn colours.

## Data sources

**GTFS (Wiener Linien and Wiener Lokalbahnen):** since 2026-12-15, the copy in `assets/gtfs/` is the feed for the timetable year 2027 (files dated 2026-12-14, 267 MB unpacked, valid 2026-12-13 to 2027-12-11; `https://www.wienerlinien.at/ogd_realtime/doku/ogd/gtfs/gtfs.zip`, about 36 MB; dataset page on [data.gv.at](https://www.data.gv.at/datasets/ab4a73b6-1c2d-42e1-b4d9-049e04889cf0?locale=de)). The user had the old one (files dated 2026-09-28, valid until 2026-12-12) deleted. Don't change it or add it to git. `REF_DATE` is 2027-01-12, a normal Tuesday.
- **Checked with the new feed (2026-12-15):** shapes are as detailed as before; the U-Bahn and the Badner Bahn are unchanged, and U1's most common shape is still the full line. Stop coordinates moved a little, so the U-Bahn-only map moved by up to 4 px (Aspern Nord, about 30 m) and has a new reference (see All tram maps). Trams: 25 Floridsdorf–Aspern Oberdorfstraße, 26 Strebersdorf–Hausfeldstraße (in full again), 27 Strebersdorf–Aspern Nord. About 30 bus directions changed by more than 30 m (5B, 16A, 74A, 33A, 80A, 50B, 1A and others). The replacement lines (E3, 26E, 41E, 71E, SEV BB, U2E) are gone. Licence and credit text unchanged.

Checked on 2026-12-01, with the old feed (the numbers are from then):
- It has U1–U4 and U6 (`route_type` 1), 30 tram lines and the Badner Bahn `BB` (both `route_type` 0), and buses (`route_type` 3). The tram lines include `E3`, a replacement service (Westbahnhof–Breitensee, 2026-07-12 to 2026-08-30), which didn't run on `REF_DATE` and isn't drawn. Replacement services have `Ersatzverkehr` in `route_long_name`. **The feed is valid from 2025-12-14 to 2026-12-12.**
- Every U-Bahn, tram and Badner Bahn trip has a shape that exists in `shapes.txt`. There are 3,484 of them. For all five lines, we use the most common shape in each direction (the full line from Seestadt to Karlsplatz for U2). For U1, that's the full line from Oberlaa to Leopoldau, but only just: in the whole feed, 565 trips towards Oberlaa use it, and 497 use the most common shape to Alaudagasse. Nearly half of U1's trains start or end at Alaudagasse, so check this again with a new feed. These are identical to the main shapes on 2026-11-10, except U6 towards Floridsdorf, where 2 of 574 points differ but the routes are at most 0.14 m apart. Every stop is within 5 m of its shape. U1, U2, U3 and U6 also have short trips, which aren't used.
- All these routes have a `route_color`. Only the U-Bahn values have been looked at (see Decisions); they haven't been compared with an official source.
- The station where U4 meets U3 is called `Mitte-Landstraße`, and the draft shows it as "Mitte-Landstr."
- **There's no S-Bahn.** It comes from OSM (see Schnellverbindungen). ÖBB has a GTFS feed too (CC BY 4.0, valid 2025-12-14 to 2026-12-12, https://data.oebb.at/de/datensaetze~soll-fahrplan-gtfs~); the download needs the user to accept its terms, so the user would have to download it. It hasn't been used.
- The columns we looked at (`shapes.txt`, `stops.txt`) have nothing that marks tunnels. OSM tags (`tunnel=*`) are a possible source, but would have to be matched to the lines.
- `routes.txt` starts with a BOM, so read the files as `utf-8-sig`. `stops.txt` has separate entries for individual platforms.

**OSM:** used for the background and tunnels. `fetch_osm.py` gets filtered layers from the public Overpass server (at most 25 MB each). Once saved, a layer isn't downloaded again.
- **`tram_tracks` was downloaded on 2026-12-02**, one day after the other layers in `2026-12-01/`. It replaced `tram_tunnels`.
- **`sbahn` was downloaded on 2026-12-02** (5.8 MB): the S-Bahn route relations (S, S1–S80), their ways with tags and their member nodes. OSM's colours: `#159dd9` for most lines, `#FD8FB4` for the Stammstrecke and `#BDD542` for S45. **The central section is missing:** all Stammstrecke relations and both S7 ones have a gap of about 3.5 km from Praterstern to Hauptbahnhof (S7: St. Marx), and the layer has no stops for Wien Mitte, Rennweg or Quartier Belvedere. The user says this is correct: the Stammstrecke is closed for major repairs, so OSM's relations show the diversion. The other lines' stops in Vienna look complete. `scripts/tools/sbahn_probe.py` checks this.
- **`rail` was downloaded on 2026-12-02** (3.7 MB): main-line tracks without sidings, the closed Stammstrecke (`railway=construction`) and train stations. `extract_sbahn.py` uses it to fill the gap.
- **`districts` was downloaded on 2026-12-13** (0.7 MB, all 23 districts with `name` and `ref`), after the server had returned error 502 four times on 2026-12-01. Used for the district boundaries and numbers since 2026-12-16.
- If you fetch it on a later day, it won't match the date of the other layers. Note that here, or download all layers again into a new folder.
- **Don't bulk-download map tiles from openstreetmap.org** (its tile policy forbids this).

## Licences

- OSM data is under the ODbL. Any map that uses it must visibly credit "© OpenStreetMap contributors".
- Commons lists the Stuttgart map as CC BY-SA 2.0. It's our style reference: **don't trace it or copy parts of it.** If we ever use any of it, we have to credit the author and follow the licence.
- **GTFS data: CC BY 4.0** (checked on 2026-12-01, and again on 2026-12-15 for the new feed). Commercial use is allowed. Maps must use the credit text from the dataset record, "Datenquelle: Stadt Wien - https://data.wien.gv.at", name and link the licence, and say that the data was changed ("bearbeitet"). `build_map.py` puts all of this in the credit line, so don't shorten it. The older maps in the git history have the old, incomplete credit, so don't publish those.
  - Source: the [dataset record](https://www.data.gv.at/api/hub/repo/datasets/ab4a73b6-1c2d-42e1-b4d9-049e04889cf0.jsonld) (last changed on 2025-11-20) lists this licence and credit text for each of the 9 files. The normal dataset page only loads its content with JavaScript, so a simple download shows nothing.
  - The user found an [article from 2017](https://www.data.gv.at/news/daten-der-wiener-linien-nun-auch-im-format-gtfs-verfuegbar?locale=de) that confirms CC BY and commercial use, but links to version 3.0 AT. We use the dataset record because it's the current entry for this dataset. Check it again when using a new feed.

## Useful lessons from `../vienna`

`../vienna/CLAUDE.md` has the details. Don't change anything in that project from here. Its LOOM layout steps make schematic maps, so they don't automatically suit this one. These points may still help:
- **False merges:** processing U-Bahn and tram track together created a false U3 detour at Schweglerstraße. Processing each type separately fixed it.
- **Trips:** depot runs and short turns clutter the map. `loom/filter_gtfs.py` keeps one weekday and only trips between a line's two most frequent endpoints. Check that this suits each line, including any branches.
- **Duplicate track:** sidings and one-way tracks show up as double lines (see `loom/debubble.py`).
- **Labels:** text widths measured from the real font file work better than estimates. A grid index keeps the overlap checks fast (`loom/geom.py`).

Its design choices (colours, abbreviations, label position order, ending the Badner Bahn after Schönbrunner Allee) were made for those maps. Don't assume they apply here.

## Open decisions

Open questions and work still to do are in [backlog.md](backlog.md). Add new ones there, and remove them when they're done.

## Working rules

The first three rules are carried over from `../vienna`, where the user set them. The user has since extended the first one to files (see Decisions).
- **Keep project knowledge in this file** (decisions, preferences, lessons and status) and open items in `backlog.md`, not in Claude's auto-memory. When the user asks Claude to save its memory, update these files. Remove anything outdated. If the file gets too big, move details into separate Markdown files in the project and link to them here.
- **Ask before any Docker build or long-running command.** This includes `docker compose up` or `run` if the image is missing. Say what it will do, the longest it could take and why it's needed. Once approved, run it in the background with a time limit.
- **Don't install compilers or build tools on the host**, not even via pip or a venv. Use ready-made programs in Docker where possible, and ask before compiling anything.
- Also ask before large downloads, such as a full OSM extract of Austria. Say how big they are.

- **Think before running a full map build** (user, 2026-12-03): is it really needed? To fix one place, test only the lines involved (for own tracks: `scripts/tools/own/capture.py` saves the input once, then run `own_tracks()` on just those lines). Build the whole map once at the end, to check. Before any run over a minute, say what runs and how long it takes. **Fix problems one at a time** (user): look only at the next one, fix it, then see what's left; no sheets of all cases first. A3 takes about 40 s, the red and the colour poster 1.5 minutes each and the bus poster 3.5. **Tests first** (user, 2026-12-16): after a change, run the tests (20 s; they include the quick check maps) on their own first, and start the long builds (posters) only once they pass; don't run them alongside the long builds, and don't build a check map that isn't needed as a gate. Write a test for a new helper or a bug that a test would have caught.

When working with the user:
- They know Vienna's network in detail and spot map errors by eye. Treat their facts about the network as reliable.
- They judge maps visually. Show design options as pictures side by side rather than explaining parameters, and check the pictures before showing them.
- Look at the rendered map before calling a change done. In `../vienna`, the Karlsplatz error passed the data check and was only visible in the drawing.
