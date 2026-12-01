# Vienna transit map in the style of the Stuttgart map

Goal: find out whether a map of Vienna's public transport like the [Wikipedia map of the Stuttgart Stadtbahn](https://commons.wikimedia.org/wiki/File:Karte_der_Stadtbahn_Stuttgart_und_des_O-Bus_Esslingen.png) can be generated **programmatically**. The Stuttgart map was probably drawn by hand on top of an OpenStreetMap (OSM) background.

This is a **geographic** map: lines follow their real routes on a real background. It isn't schematic. The schematic (octilinear) maps are in the separate project `../vienna`.

**Status (2026-12-01):** phase 1 (U-Bahn only) has started. The user liked the first U4 draft, `output/u4.svg` ("Stunning!"), and chose U6 as the next line. U4 and U6 are now drawn together in `output/u4-u6-parallel.svg`, the version the user chose. They haven't answered the questions about the U4 draft under Open decisions yet.

## Decisions (user, 2026-12-01)

- **Phase 1 is U-Bahn only.** Trams, Badner Bahn, S-Bahn and buses aren't part of it.
- **Area:** the city limits.
- **Colours:** only the Vienna U-Bahn colours for now. The GTFS `route_color` values used are U1 `#E3000F`, U2 `#A862A4`, U3 `#EF7C00`, U4 `#319F49`, U6 `#9D6830`.
- **Start with U4 only**, because it has the most complex shape. Measured on 2026-11-10's main routes, it's 1.7x as long as the straight line between its ends (U2: 1.6x) and has the most total turning. U4 alone doesn't test crossings, shared stations or parallel lines.
- **U-Bahn lines that run together are drawn in parallel, not striped.** They don't share tracks: at Längenfeldgasse, U4 and U6 run next to each other on separate tracks. The user decided this for the metro only, so ask again for types of transport that do share tracks, such as trams.
- **U6 is above U4 in real life**, so it's drawn on top where they cross. Keep the order `U4,U6`, because later lines are drawn on top. Ask about crossings with other lines.
- **The tunnels are 100% accurate**, according to the user, who was asked about U6. Don't remove or merge the tunnel sections shown on U6.
- **Keep everything inside the project folder** (see Files). Don't put files in temp folders outside it, even if default instructions say to, and don't let scripts read from `../vienna` or system folders.

## Run

Run from the project folder. The scripts use the host's Python with packages that were already installed (shapely, pyproj, Pillow, requests).

```sh
python3 -I scripts/fetch_osm.py assets/osm/2026-12-01     # skips layers already there
python3 -I scripts/extract_line.py U4                     # about 15 s; writes work/lines/U4.json
python3 -I scripts/extract_line.py U6
python3 -I scripts/build_map.py U4 assets/osm/2026-12-01  # about 6 s; writes output/u4.svg
python3 -I scripts/build_map.py U4,U6 assets/osm/2026-12-01 parallel  # writes output/u4-u6-parallel.svg
inkscape output/u4-u6-parallel.svg --export-type=png --export-filename=work/u4-u6-parallel.png  # to check it by eye
```

`scripts/check_subway_shapes.py` compares the lines' shapes and checks U4's stops.

## Files

- `assets/`: everything the scripts need, plus reference material
  - `gtfs/`: copy of the feed (about 800 MB, not in git)
  - `osm/<date>/`: OSM layers (about 18 MB)
  - `fonts/`: Ubuntu Sans, used to measure labels, and its package's copyright file. The SVG refers to the font by name, so it must be installed wherever the map is viewed.
  - `reference/`: the Stuttgart map and its Commons data (not in git)
- `scripts/`: all scripts
- `work/`: temporary files, such as extracted lines, previews and crops (not in git)
- `output/`: generated maps

## How the map is drawn

Settings are at the top of `build_map.py`.
- **Line:** averages the GTFS shapes of both directions (usually 3–4 m apart, 30 m at most), then smooths the result. Smoothing moves it by up to 3.3 m. Coordinates are in EPSG:31256 (metres).
- **Lines that run together:** `join_shared()` looks for stretches of at least 200 m where two lines are no more than 25 m apart. It puts both lines on one path (`stripes`) or side by side (`parallel`, so each moves about 40 m from the shared path). They return to their own routes over 250 m. Tunnels and stations are matched to the real routes first, then moved with the lines.
  - U4 and U6 run together for about 600 m at Längenfeldgasse. Before they're moved, their GTFS shapes come as close as 0.3 m. In the parallel version, U6 starts on the right (seen towards Margaretengürtel) and crosses over U4 after that section.
  - `stripes` is still in the script, but isn't used for the U-Bahn. It looked busy there, because the section is short and mixes normal and tunnel colours.
  - Sections where three or more lines run together aren't supported, and each new line needs an outline colour in `CASING`.
- **Stations:** average of both directions' stops, moved onto the line (by less than 1 m on U4, up to 3.3 m on U6). Stations with the same name share one marker and label. If the lines' stops are at least 3 px apart on the map, the marker is stretched to reach them all (Spittelau and Längenfeldgasse). This relies on the names matching exactly, so check it for each new line.
- **Tunnels:** drawn in a lighter tint where the line's nearest OSM track has `tunnel=yes`. Sections under 100 m take on the style next to them. The user has confirmed U6's tunnels (see Decisions), but hasn't separately confirmed U4's. Some short U4 sections look patchy, such as those around Schönbrunn, Meidling Hauptstraße, Längenfeldgasse and Kettenbrückengasse.
- **Background:** OSM water, woods, parks and main roads (secondary and above, without tunnels), cut off at the city limits. Built-up areas, industry, railways and area names are still missing.
- **Labels:** tries eight positions with horizontal text, then the same eight a little further away, and uses the one with the least overlap. Long names are split at a hyphen if there is one. On 2026-12-01, the script found no overlaps on the U4/U6 map. There's no way to correct positions by hand yet.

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
- Every U-Bahn, tram and Badner Bahn trip has a shape that exists in `shapes.txt`. There are 3,484 of them. For U4 and U6, we use the most common shape in each direction. These are identical to the main shapes on 2026-11-10, except U6 towards Floridsdorf, where 2 of 574 points differ but the routes are at most 0.14 m apart. Every stop is within 5 m of its shape. U6 also has short trips, which aren't used. U1, U2 and U3 haven't been checked in this way and also have short trips.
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
- Check the GTFS licence and its required credit on data.gv.at before publishing a map.

## Useful lessons from `../vienna`

`../vienna/CLAUDE.md` has the details. Don't change anything in that project from here. Its LOOM layout steps make schematic maps, so they don't automatically suit this one. These points may still help:
- **False merges:** processing U-Bahn and tram track together created a false U3 detour at Schweglerstraße. Processing each type separately fixed it.
- **Trips:** depot runs and short turns clutter the map. `loom/filter_gtfs.py` keeps one weekday and only trips between a line's two most frequent endpoints. Check that this suits each line, including any branches.
- **Duplicate track:** sidings and one-way tracks show up as double lines (see `loom/debubble.py`).
- **Labels:** text widths measured from the real font file work better than estimates. A grid index keeps the overlap checks fast (`loom/geom.py`).

Its design choices (colours, abbreviations, label position order, ending the Badner Bahn after Schönbrunner Allee) were made for those maps. Don't assume they apply here.

## Open decisions

Ask the user before settling these:
- **U4:** are its tunnel sections right too? How should station names be shown ("Mitte-Landstr.")?
- **Background:** how much detail should it have?
- **Size:** showing the whole city makes U4 small: 3947 × 3080 px at 130 px per km, close to Stuttgart's scale.
- **Output:** the draft is an SVG with a vector background. Is a PNG needed too?
- **Next step:** which line comes after U6? Claude suggested U3, because it meets U6 at Westbahnhof and U4 at Landstraße.
- **Later phases:** which other types of transport, and which colours for them?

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
