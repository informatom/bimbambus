# St. Pölten: a city bus diagram with parallel lines

Started on 2026-12-27 (Claude's suggestion, user: "yes"), as a copy of `../salzburg/` at `89f73b6`. Read [../graz/CLAUDE.md](../graz/CLAUDE.md) for the idea, how it works and what the Deutschlandkarte 2027 taught, and [../innsbruck/CLAUDE.md](../innsbruck/CLAUDE.md), [../linz/CLAUDE.md](../linz/CLAUDE.md) and [../salzburg/CLAUDE.md](../salzburg/CLAUDE.md) for what each added; here is only what's different. No code is shared.

**Status:** a first version on A2 portrait, `output/bus-st-poelten-schema-a2.svg` and `.pdf`: LUP 1 to 13, the first diagram of a bus network. Approved by the user (2026-12-27). On the site since then, on the St. Pölten page (`st-poelten.md`, with `docs/media/st-poelten-schema-gesamt.png`): when the diagram changes, import the PDF and the picture there again.

## Files

As in `../salzburg/`. `assets/lines/`: copied from `../../cities/st-poelten/work/lines/bus/` on 2026-12-27 (OSM of 2026-12-25).

```sh
../../.venv/bin/python -I scripts/build.py                          # about 1 s
../../.venv/bin/python -I scripts/untangle.py HUB...                # Hauptbahnhof Süd takes longest
../../.venv/bin/python -I -m unittest discover -s tests -t tests
inkscape output/bus-st-poelten-schema-a2.svg --export-type=pdf --export-text-to-path --export-filename=output/bus-st-poelten-schema-a2.pdf
```

## New in the code

- **A line with two routes** (`second`, `second_back`): LUP 8, by Josefstraße or by Landsbergerstraße. Each of OSM's four ways is compared with the closest one here.
- **`bend` of a hub:** the radius of single lines' bends in it. Two lines that turn in opposite directions side by side cross at a very flat angle if their bends are wide; with tight bends they cross squarely.
- **`title` of a hub:** its name as drawn, also on two lines ("|"). `beside`: the numbers of the lines that end there stand beside the name.
- **`inside`:** a stretch within a hub's box needs no arrow.
- A line may start in a hub at either end of a corridor.

## Decisions so far (Claude's unless marked)

- **Only the LUP lines**, no trains, as the diagrams of Salzburg and Linz have no S-Bahn.
- **Colours are OSM's**, as on the geographic map (user, 2026-12-25).
- **Hauptbahnhof is one large box** for Hauptbahnhof Süd, with eleven of the thirteen lines. The stop Hauptbahnhof Kremser Landstraße is drawn with its name, as other lines stop there; on the geographic map both are nameless (user, "Hauptbahnhof is enough").
- **4 and 6 run the western ring** (Friedhof, Universitätsklinikum) in opposite directions, so each has arrows. 13 runs around the outside, one way too.
- **A one-way ring in the centre:** 1, 3, 5, 9 and 12 leave by Linzer Tor and come back by Schneckgasse and Rathaus.
- 12 hubs. Three crossings outside them: 7 below 1, 5, 12 and 13 north of Mühlweg/Westbahn, and 9 and 3 below the ring's way out.
- 12 passes the box of Einkaufszentrum Süd before it ends there: coming from the north, it stops at Karl-Pfeffer-Gasse first (OSM).
- "Leobersdf. Bahnstr." is written out as Leobersdorfer Bahnstraße; "Freiligrathstr.", "Josef-Trauttmansdorff-Str." and "Ferd.-Strasser-Weg" are shortened for lack of room.
- The Traisen is drawn for orientation, its course by eye from the geographic map.
