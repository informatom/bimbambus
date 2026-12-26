# Graz: a tram diagram with parallel lines (prototype)

Started on 2026-12-27 (user), after the user found the "Deutschlandkarte 2027" and was stunned that so many parallel lines are possible. A **schematic** map, unlike those in `../../cities/`: straight lines at 0, 45 and 90 degrees, every line in its own colour on its own lane, positions chosen by hand. The geographic Graz maps in `../../cities/graz/` stay as they are. Nothing here reads from there. The rules for every map (`../../CLAUDE.md`) hold here too.

**Status:** a first version of the tram map on A3 landscape, `output/tram-graz-schema-a3.svg` and `.pdf`. The user is "blown away" and finds the positions "totally" right (2026-12-27).

## Files

- `layout.toml`: **the map, edited by hand**: corridors (their middle, their lanes from left to right, their stops), hubs, each line's route, the legend's place. Its head explains the format.
- `scripts/schema.py`: the geometry. A line's bends are where one lane's straight cuts the next one's, so bundles split, join and turn without special cases; bends of a bundle share their centre. A line may change its lane only in a hub, else the build stops with an error.
- `scripts/build.py`: draws the SVG, then lists names that touch something, lines that touch outside a hub, and differences from OSM's stops.
- `assets/lines/`: the nine lines with their stops, copied from `../../cities/graz/work/lines-graz/` on 2026-12-27 (OSM of 2026-12-19, made by that folder's `extract_osm_routes.py`). Only the stops' names and order are used. `assets/fonts/`: Ubuntu Sans.
- `tests/test_schema.py`: the geometry on small layouts, and the real layout against OSM's stops.

```sh
../../.venv/bin/python -I scripts/build.py                          # under 1 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests    # under 1 s
inkscape output/tram-graz-schema-a3.svg --export-type=pdf --export-text-to-path --export-filename=output/tram-graz-schema-a3.pdf
```

## What the Deutschlandkarte 2027 taught (measured in its PDF, 2026-12-27)

By costamiri (2024 edition), continued by adridoesthings, techtoto and julian_b (2027 edition); made in Affinity, a drawing program. Its address, as printed on the map: deutschlandkarte.adrn.dev. The PDF is in `../../handover/` on the user's computer only (in `.gitignore`, user). No licence found in the PDF: **a style model only, copy no parts of it.**

- 98.8 % of the regional lines' straight length is at 0, 45 or 90 degrees.
- Lines are 5.5 units wide and 11 apart: the gap is as wide as the line. (Here 1.5 mm wide, 2.6 mm apart.)
- About 80 % of the bends have a radius that's a multiple of 11, so bundles bend like lanes of a running track.
- 98 hub boxes with a translucent white filling; lines cross and change their order beneath them. That was the hard part on our geographic maps.
- One white pill across all lines that stop; line numbers inside the lines; colours repeat and only differ locally.

## Decisions so far (Claude's unless marked)

- Colours are those in OSM, where 6 and 16 share one, and so do 7 and 17. **16 and 17 are lighter shades** of them (user, 2026-12-27).
- Two hubs, Hauptbahnhof and Jakominiplatz. Lines cross nowhere else. At Hauptbahnhof, 16 and 17 move to the side where they later leave for Andreas-Hofer-Platz.
- At Jakominiplatz, 16 changes its lane a little earlier (`change` of the hub), one lane beside 4 instead of on top of it (user, 2026-12-27, who saw it through the translucent box and likes that it shines through). The check now also finds lines on top of each other in hubs.
- **23 begins just after 6** at Jakominiplatz (`start` of the hub), so that it needn't cross it (user, 2026-12-27).
- The Mur is drawn for orientation, its course by eye from the geographic map.
- Asperngasse has a stop only towards Eggenberg (OSM), shown with an arrow.
- **16 stops at Münzgrabenkirche** (user, 2026-12-27); OSM lists that stop for 6 only. `osm_lacks` in `layout.toml` holds such corrections, so the check still compares everything else.
