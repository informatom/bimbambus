# Salzburg: an O-Bus diagram with parallel lines

Started on 2026-12-27 (user: "next city: Salzburg"), as a copy of `../linz/` at `a2726dc`. Read [../graz/CLAUDE.md](../graz/CLAUDE.md) for the idea, how it works and what the Deutschlandkarte 2027 taught, [../innsbruck/CLAUDE.md](../innsbruck/CLAUDE.md) for ways back, arrows and crossings, and [../linz/CLAUDE.md](../linz/CLAUDE.md) for the legend and `osm_swapped`; here is only what's different. No code is shared.

**Status:** a first version on A2 landscape, `output/obus-salzburg-schema-a2.svg` and `.pdf`: the twelve O-Bus lines 1 to 10, 12 and 14. Approved by the user (2026-12-27). On the site since then, on the Salzburg page (`salzburg.md`, with `docs/media/salzburg-schema-gesamt.png`): when the diagram changes, import the PDF and the picture there again.

## Files

As in `../linz/`, and `scripts/untangle.py`. `assets/lines/`: copied from `../../cities/salzburg/work/lines/` on 2026-12-27 (OSM of 2026-12-21).

```sh
../../.venv/bin/python -I scripts/build.py                          # about 1 s
../../.venv/bin/python -I scripts/untangle.py HUB...                # about 2 s per hub
../../.venv/bin/python -I -m unittest discover -s tests -t tests    # 4 s
inkscape output/obus-salzburg-schema-a2.svg --export-type=pdf --export-text-to-path --export-filename=output/obus-salzburg-schema-a2.pdf
```

## New in the code

- **Bends by rank:** the innermost line of a bend has the style's radius, each further one a lane more. With the radius set by the widest bundle, as before, eight lines bent far too wide.
- **`radius` of a hub:** tighter bends inside it (Ferdinand-Hanusch-Platz).
- **`change` of a hub** now counts right of or below the hub's middle, whichever way the line runs.
- **`untangle.py`** looks for the `change` values that leave the fewest lines on top of each other in a hub, and prints them; it changes nothing. In hubs with up to nine lines, trying by hand took too long.
- The legend's stops have their own place (`stops_at`), beside the lines.

## Decisions so far (Claude's unless marked)

- **A2**, not A3 as in the other cities: twelve lines with 187 stops, at the same line width and type size.
- **Colours are OSM's**, one per line; 10, 12 and 14 are a little stronger, as OSM's are very pale.
- **The centre is a ring around the Salzach:** 3, 5, 6, 7, 8, 9, 10 and 14 run out along the left bank (Rathaus, Mozartsteg/Rudolfskai) and back along the right bank (Mozartsteg/Imbergstraße), so each has one lane per direction there, with arrows.
- 15 hubs. Three crossings outside them, where a line doesn't stop: at Staatsbrücke (3, 5, 6 and 14 over 7, 8, 9 and 10), near Hans-Schmid-Platz (1 and 12 over 9), near Esshaverstraße (14 over 8).
- **5 is drawn to its end**, Grödig Untersbergbahn: a diagram has no scale.
- The Salzach is drawn for orientation, its course by eye from the geographic map.
