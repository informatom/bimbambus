# Vienna: a U-Bahn and S-Bahn diagram with parallel lines

Started on 2026-12-27 (user: "start with the vienna u-bahn plus s-bahn, but only stops within vienna like on the existing poster"), as a copy of `../firenze/` at `af96225`. Read [../graz/CLAUDE.md](../graz/CLAUDE.md) for the idea, how it works and what the Deutschlandkarte 2027 taught, and the `CLAUDE.md` of the other diagrams for what each added; here is only what's different. No code is shared.

**Status:** a first version on A2 landscape, `output/u-s-wien-schema-a2.svg` and `.pdf`: U1 to U4, U6 and ten S-Bahn lines, 130 stops. Approved by the user (2026-12-27). On the site since then, on the Vienna page (`wien.md`, with `docs/media/wien-schema-gesamt.png`): when the diagram changes, import the PDF and the picture there again. The trams would be a diagram of their own (Claude's suggestion, not decided).

## Files

As in `../firenze/`, and `scripts/stops.py`, which makes `assets/lines/` from the OSM extract of 2026-12-02 in `../../cities/wien`. The GTFS feed isn't needed (and isn't on this computer).

```sh
../../.venv/bin/python -I scripts/stops.py ../../cities/wien/assets/osm/2026-12-01    # only for other data
../../.venv/bin/python -I scripts/build.py                          # about 1 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests
inkscape output/u-s-wien-schema-a2.svg --export-type=pdf --export-text-to-path --export-filename=output/u-s-wien-schema-a2.pdf
```

## New in the code

- **`stops.py`:** the extract has no U-Bahn routes, so a line's stops are the stations along its tracks, between two ends given by hand. Tracks of the U2's extension, under construction, are in OSM too; stations are therefore measured against the route, not against all tracks.
- **`exit` of a corridor:** where lines leave the city, with "nach …" and their numbers. Such a line has no end badge there. Lines not in its `to` end at their last stop (S1 at Liesing).
- **`second`** is here a line's other part, beyond the closed section. The check also finds a part that OSM lacks.
- **`words`** of a line: its ends in the legend, outside the city too.
- Several rivers (`[[rivers]]`), each with its width.

## Decisions so far (Claude's unless marked)

- **Only stops in Vienna** (user), by OSM's city boundary; where lines go on: "S2 nach Mödling".
- **The Stammstrecke's closed section is left out** (user, 2026-12-27: "you can leave the under construction stammstrecke out"): S1 to S4 end at Praterstern and start again at Hauptbahnhof, S7 starts again at St. Marx. Wien Mitte, Rennweg and Quartier Belvedere are therefore missing, and Landstraße is only a U-Bahn hub. A note in the legend says why (Claude). When it reopens, empty `CLOSED` in `stops.py`, join the parts, and draw the stretch: there's room east of the U4, down from Praterstern.
- **S1 runs on to Liesing, S80 to Meidling** (user, 2026-12-27); in OSM they end at Meidling and at Hauptbahnhof (`osm_shorter`; the check says when OSM no longer has those ends). S80 passes Matzleinsdorfer Platz without stopping, like S60 in OSM (Claude's assumption). The maps in `../../cities/wien` use the same OSM routes, so they probably still have OSM's ends (not checked, not changed).
- **Lina-Loos-Platz** (U2) is new and in service (user, 2026-12-27).
- **No Badner Bahn**, though it's on the A3 map: the user named only U-Bahn and S-Bahn.
- **OSM's "S"** (the Stammstrecke as a whole) isn't a line of its own here: S1 to S4 and S7 have the same stops.
- **Colours:** the U-Bahn has its official ones, as on the maps. The S-Bahn is blue as a family, each line its own shade where lines run side by side; S40, S50 and S80 share OSM's blue, as they never meet. S45 is green, as on the maps.
- **Shared stations have the U-Bahn's name** (user, on the maps), here in full: Südtiroler Platz – Hauptbahnhof, Bahnhof Meidling.
- 21 hubs, and one crossing outside them: S80 over S7 between St. Marx and Geiselbergstraße, by OSM's track levels.
- The Donau and the Neue Donau, with Donauinsel between them, are drawn for orientation, their course by eye.
