# Vienna transit map in the style of the Stuttgart map

Goal: find out whether a map of Vienna's public transport like the [Wikipedia map of the Stuttgart Stadtbahn](https://commons.wikimedia.org/wiki/File:Karte_der_Stadtbahn_Stuttgart_und_des_O-Bus_Esslingen.png) can be generated **programmatically**. The Stuttgart map was probably drawn by hand on top of an OpenStreetMap (OSM) background.

This is a **geographic** map: lines follow their real routes on a real background. It isn't schematic. The schematic (octilinear) maps are in the separate project `../vienna`.

**Status (2026-12-01):** phase 1 (U-Bahn only) is done. The finished map is `output/ubahn-wien.svg`, with all five lines. The user is happy with it ("regarding the metros it's fine"), and it's finished. **Phase 2 adds trams in a separate file, `output/oeffis-wien.svg`:** it shows the U-Bahn and lines 1, 2, 71 and D. The user has confirmed its crossings and tunnel. **They're planning a bigger change soon** but haven't said what it is, so ask before fine-tuning labels or adding lines. `output/ubahn-wien.*` must stay as it is. The lines were added one at a time (U4, U6, U3, U1, U2). The user had the maps from each step deleted; they're still in the git history up to commit `2423877`.

## Decisions (user, 2026-12-01)

- **Phase 1 is U-Bahn only.** Trams, Badner Bahn, S-Bahn and buses aren't part of it. The user first said trams would make the map too crowded, but later asked to try line 1 (see Trams). **Keep `ubahn-wien` without trams** unless the user says otherwise.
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
python3 -I scripts/build_map.py U1,U3,U2,U4,U6 assets/osm/2026-12-01 parallel  # writes output/ubahn-wien.svg
inkscape output/ubahn-wien.svg --export-type=png --export-filename=work/ubahn-wien.png  # to check it by eye; delete the PNG afterwards
```

`scripts/check_subway_shapes.py` compares the lines' shapes and checks U4's stops.

## Files

- `assets/`: everything the scripts need, plus reference material
  - `gtfs/`: copy of the feed (about 800 MB, not in git)
  - `osm/<date>/`: OSM layers (about 18 MB)
  - `fonts/`: Ubuntu Sans, used to measure labels, and its package's copyright file. The SVG refers to the font by name, so it must be installed wherever the map is viewed.
  - `reference/`: Commons data about the Stuttgart map (not in git). The user had the image deleted; the link at the top of this file still leads to it.
- `scripts/`: all scripts
- `work/`: temporary files, such as extracted lines, previews and crops (not in git)
- `output/`: the finished maps. `oeffis-wien.svg` has the U-Bahn and trams (see Trams). `ubahn-wien.svg` has only the U-Bahn, and there's the same map as `ubahn-wien.png` (3947 × 3080 px). The user asked for the PNG to post on fosstodon.org, which doesn't accept SVGs. After every change to the SVG, export the PNG again: `inkscape output/ubahn-wien.svg --export-type=png --export-dpi=96 --export-filename=output/ubahn-wien.png`. On 2026-12-01, Fosstodon allowed images up to 33.2 megapixels and 16.8 MB. The user doesn't want any other SVGs or PNGs kept. The script writes all other maps to `work/`; delete them and any preview PNGs when you're done.

## How the map is drawn

Settings are at the top of `build_map.py`.
- **Line:** averages the GTFS shapes of both directions (usually 3–4 m apart on U4 and U6, 30 m at most; usually 10–11 m on U1 and U3, up to 40 m on U1 and 67 m on U3), then smooths the result. Smoothing moves it by up to 3.3 m. Coordinates are in EPSG:31256 (metres).
- **Lines that run together:** `join_shared()` looks for stretches of at least 200 m where two lines are no more than 25 m apart. It puts both lines on one path (`stripes`) or side by side (`parallel`, so each moves about 40 m from the shared path). They return to their own routes over 250 m. Tunnels and stations are matched to the real routes first, then moved with the lines.
  - U4 and U6 run together for about 600 m at Längenfeldgasse. Before they're moved, their GTFS shapes come as close as 0.3 m. In the parallel version, U6 starts on the right (seen towards Margaretengürtel) and crosses over U4 after that section.
  - **Exceptions at single stations** are set at the top of `build_map.py`. Use them instead of changing the limits for the whole map:
    - `BESIDE`: U2 and U4 at Karlsplatz. They're 57–92 m apart there, too far for the 25 m limit, but each line is drawn 92 m wide, so U4 would partly cover U2.
    - `ON_TOP`: U1 over U2 at Praterstern. A piece of U1 (about 260 m) is drawn again on top of U2. Its dark outline is slightly shorter than its colour, which almost hides the seam.
  - `stripes` is still in the script, but isn't used for the U-Bahn. It looked busy there, because the section is short and mixes normal and tunnel colours.
  - Sections where three or more lines run together aren't supported, and each new line needs an outline colour in `CASING`.
- **Stations:** average of both directions' stops, moved onto the line (by less than 1 m on U4, up to 3.3 m on U3 and U6). Stations with the same name share one marker and label. If the lines' stops are at least 3 px apart on the map, the marker is stretched to reach them all (all ten shared stations except Schwedenplatz, which has a normal dot). With three or more stops, the marker is a straight line between the two furthest apart if it also reaches the others (Karlsplatz). Karlsplatz has a larger marker, a bold label and a U2 badge because U2 ends there. This relies on the names matching exactly, so check it for each new line.
- **Tunnels:** drawn in a lighter tint where the line's nearest OSM track (up to 40 m away) has `tunnel=yes`. The limit used to be 30 m, but U3's averaged line is up to 32 m from the tracks where its directions are far apart. Sections under 100 m take on the style next to them. The user has confirmed them for all five lines (see Decisions), including the short sections on U4.
- **Background:** OSM water, woods, parks and main roads (secondary and above, without tunnels), cut off at the city limits. Built-up areas, industry, railways and area names are still missing.
- **Labels:** tries eight positions with horizontal text at three distances (`LABEL_GAPS`) and uses the one with the lowest cost. Overlaps add to the cost, and so does being less than 12 px from another station (`OTHER_CLEAR`), because the label would seem to belong there. Once all labels are placed, those not at termini can move to better positions. Long names are split at a hyphen if there is one. To put a label to the left of its station, add it to `LABEL_LEFT` in `build_map.py`. These labels are placed right after the termini, so the others make room for them. After each change, check which other labels moved. Adding these two moved no others.
  - **No overlaps doesn't mean the labels are right.** The first U3 map had "Schweglerstr." under the Johnstraße dot and "Stubentor" under the Stephansplatz dot. Neither label touched a line, so only looking at the map showed the mistake. The distance rule fixed both and moved only five labels. Check each label's dot by eye for every new line, and look at both lists the script prints: `overlaps` and `labels close to another station`.
  - On the U3/U4/U6 map, no labels are close to another station. The only overlap is at Zieglergasse and rounds to 0 px². That label is a little further from its dot than the others.

## Trams

**Decisions (user):**
- **Style:** all trams are red (`#C00808`, as in the feed) and thinner than the U-Bahn. They all have the same colour, so lines on the same track look like one line.
- **Names:** the ends have a name and line numbers. Other stops are just dots, unless at least 3 lines cross there.
- **Tram text:** stop names are in CAPITALS and smaller than U-Bahn names (ends 13 px bold, crossings 11 px; `ß` becomes `SS`). Line numbers are small (12 px) and **combined into one label**, such as `37 · 38 · 40`, in up to three rows. Sizes are in `TRAM_END_SIZE`, `TRAM_NAME_SIZE` and `TRAM_NUMBER_SIZE`.
- **Shared ends:** the line numbers are grouped. **Never repeat a name that the U-Bahn already shows** (the first 29-line preview had "Schottentor" seven times).
- **Line 1 at Karlsplatz:** showing both directions' routes is right.
- **File:** the tram map is a separate file (`oeffis-wien.svg`), and `ubahn-wien` has no trams.
- **Crossings:** the user knows them all by heart, so ask them whenever the data isn't clear.

```sh
python3 -I scripts/fetch_osm.py assets/osm/2026-12-01 tram_tunnels   # only this layer; already in assets/
python3 -I scripts/extract_line.py trams   # all 29 lines; lines can also be listed, e.g. 1 2 D
python3 -I scripts/build_map.py U1,U3,U2,U4,U6 assets/osm/2026-12-01 parallel 1,2,71,D   # about 25 s; writes output/oeffis-wien.svg
```

To add a line to the finished map, add it to `FINAL_TRAMS` and to this command. Any other selection is a test and goes to `work/`.

- **The U-Bahn must not change:** without trams, the script must still produce exactly the same `ubahn-wien.svg`. Check this after every change. Trams are placed around the U-Bahn's lines, names and badges.
- **Stops depend on the date:** trams use only the trips on `REF_DATE` (2026-11-10). On the dates checked, line 1 stopped at Parlament in March and June 2026, but not from mid-September on. The U-Bahn still uses the whole feed.
- **Directions on different streets:** they're only averaged where they're at most 25 m apart. Elsewhere, the line follows direction 0. If direction 1 takes another route for at least 150 m, it's drawn as well.
- **Beside the U-Bahn:** where a tram would cover a U-Bahn line for at least 300 m, only the tram is moved beside it.
- **Shared track:** where a line's real route is within 25 m of an earlier line's for at least 100 m, `follow()` puts it exactly on the earlier line's path. Stops with the same name on this track share one dot.
- **Names where lines cross:** `crossing_stops()` needs at least 3 **tram lines on the map** and at least 3 different neighbouring stops. Without the second condition, shared track on the Ring would add names where the routes don't split. U-Bahn lines don't count. With four lines, the only new names are Börse and Schwarzenbergplatz. With 29, there would be 20.
- **Names the U-Bahn already shows:** the tram name, or a part of it separated by "/", must match a U-Bahn station within 300 m, as in Parlament/Volkstheater. "Hauptbahnhof" and "Südtiroler Pl. - Hbf." don't match, so both would be shown if enough lines are added.
- **Above or below:** trams are above U-Bahn lines, unless OSM says the U-Bahn is on a bridge; then a piece of it is drawn again above the tram. Trams are always below U-Bahn stations and names. For lines 1, 2, 71 and D, U6 is above line 2 at Josefstädter Straße and above D near Spittelau. The U-Bahn is in a tunnel at all other crossings. The user confirmed both bridges. With 29 lines, OSM doesn't say bridge or tunnel at three crossings, but the user says the tram is on top at all of them, as the script already draws it: U4 is below the surface where 6 and 18 cross it near Margaretengürtel, and 25 is on a bridge above U2 near Aspern Nord.
- **Tram tunnels** are lighter, like the U-Bahn's. They use OSM tram tracks with `tunnel=yes`, not `building_passage`. With these four lines, that's only line 1's tunnel near Matzleinsdorfer Platz (about 1.2 km). The user confirmed where it starts and ends. The download only has tunnels, so a tram on the street directly above one could wrongly be drawn as in a tunnel.
- **29-line preview** (`work/tram-vorschau/`): the lines are readable and no names are repeated at shared ends. The smaller text lowered Schottentor's overlap score from 3401 to 745, and its label no longer covers "Michelbeuern-AKH", but still covers parts of lines. To fix before adding all lines: "ALSERBACHSTR." covers part of "FRANZ-JOSEFS-BAHNHOF", "BLINDENGASSE" and "ALBERTGASSE" are right above each other, and some crossing names still overlap lines.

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

**GTFS (Wiener Linien and Wiener Lokalbahnen):** the copy in `assets/gtfs/` (about 800 MB, files dated 2026-09-28) is identical to the one in `../vienna` on 2026-12-01 (source: [data.gv.at](https://www.data.gv.at/datasets/ab4a73b6-1c2d-42e1-b4d9-049e04889cf0?locale=de)). Don't change it or add it to git. Checked on 2026-12-01:
- It has U1–U4 and U6 (`route_type` 1), 30 tram lines and the Badner Bahn `BB` (both `route_type` 0), and buses (`route_type` 3). The tram lines include `E3`; check what that is before drawing it.
- Every U-Bahn, tram and Badner Bahn trip has a shape that exists in `shapes.txt`. There are 3,484 of them. For all five lines, we use the most common shape in each direction (the full line from Seestadt to Karlsplatz for U2). For U1, that's the full line from Oberlaa to Leopoldau, but only just: in the whole feed, 565 trips towards Oberlaa use it, and 497 use the most common shape to Alaudagasse. Nearly half of U1's trains start or end at Alaudagasse, so check this again with a new feed. These are identical to the main shapes on 2026-11-10, except U6 towards Floridsdorf, where 2 of 574 points differ but the routes are at most 0.14 m apart. Every stop is within 5 m of its shape. U1, U2, U3 and U6 also have short trips, which aren't used.
- All these routes have a `route_color`. Only the U-Bahn values have been looked at (see Decisions); they haven't been compared with an official source.
- The station where U4 meets U3 is called `Mitte-Landstraße`, and the draft shows it as "Mitte-Landstr."
- **There's no S-Bahn.** Its lines and stations need another source, such as OSM or ÖBB.
- The columns we looked at (`shapes.txt`, `stops.txt`) have nothing that marks tunnels. OSM tags (`tunnel=*`) are a possible source, but would have to be matched to the lines.
- `routes.txt` starts with a BOM, so read the files as `utf-8-sig`. `stops.txt` has separate entries for individual platforms.

**OSM:** used for the background and tunnels. `fetch_osm.py` gets filtered layers from the public Overpass server (at most 25 MB each). Once saved, a layer isn't downloaded again.
- **`districts` is missing:** the server returned error 502 four times on 2026-12-01. The draft doesn't use this layer.
- If you fetch it on a later day, it won't match the date of the other layers. Note that here, or download all layers again into a new folder.
- **Don't bulk-download map tiles from openstreetmap.org** (its tile policy forbids this).

## Licences

- OSM data is under the ODbL. Any map that uses it must visibly credit "© OpenStreetMap contributors".
- Commons lists the Stuttgart map as CC BY-SA 2.0. It's our style reference: **don't trace it or copy parts of it.** If we ever use any of it, we have to credit the author and follow the licence.
- **GTFS data: CC BY 4.0** (checked on 2026-12-01). Commercial use is allowed. Maps must use the credit text from the dataset record, "Datenquelle: Stadt Wien - https://data.wien.gv.at", name and link the licence, and say that the data was changed ("bearbeitet"). `build_map.py` puts all of this in the credit line, so don't shorten it. The older maps in the git history have the old, incomplete credit, so don't publish those.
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

Nothing is open for the U-Bahn map.
- **Trams:** what's the bigger change the user is planning? "SCHWARZENBERGPLATZ" is right below "Stadtpark" and crosses U4; the user wants to leave it until then. Which lines come next? Is a PNG of `oeffis-wien` needed?

If the project continues, also ask the user about:
- **Background:** should it have more detail, such as built-up areas, railways and district names?
- **Publishing:** where, and as what? If the repository is published too, it needs the OSM and font licence notices for the files in `assets/`.
- **Other types of transport** besides trams: which ones, and in which colours?

## Working rules

The first three rules are carried over from `../vienna`, where the user set them. The user has since extended the first one to files (see Decisions).
- **Keep project knowledge in this file** (decisions, preferences, lessons, status, open points), not in Claude's auto-memory. Remove anything outdated. If the file gets too big, move details into separate Markdown files in the project and link to them here.
- **Ask before any Docker build or long-running command.** This includes `docker compose up` or `run` if the image is missing. Say what it will do, the longest it could take and why it's needed. Once approved, run it in the background with a time limit.
- **Don't install compilers or build tools on the host**, not even via pip or a venv. Use ready-made programs in Docker where possible, and ask before compiling anything.
- Also ask before large downloads, such as a full OSM extract of Austria. Say how big they are.

When working with the user:
- They know Vienna's network in detail and spot map errors by eye. Treat their facts about the network as reliable.
- They judge maps visually. Show design options as pictures side by side rather than explaining parameters, and check the pictures before showing them.
- Look at the rendered map before calling a change done. In `../vienna`, the Karlsplatz error passed the data check and was only visible in the drawing.
