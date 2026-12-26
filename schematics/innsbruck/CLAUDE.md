# Innsbruck: a tram diagram with parallel lines

Started on 2026-12-27 (user: "another easy win (I hope)"), as a copy of `../graz/` at `f859dd8`. Read [../graz/CLAUDE.md](../graz/CLAUDE.md) for the idea, how it works and what the Deutschlandkarte 2027 taught; here is only what's different. No code is shared.

**Status:** a first version on A3 landscape, `output/tram-innsbruck-schema-a3.svg` and `.pdf`: trams 1, 2, 3, 5, 6, the Stubaitalbahn (STB) and the Hungerburgbahn (HBB). On the site since 2026-12-27, on the Innsbruck page (`innsbruck.md`, with `docs/media/innsbruck-schema-gesamt.png`): when the diagram changes, import the PDF and the picture there again.

## Files

As in `../graz/`. `assets/lines/`: copied from `../../cities/innsbruck/work/lines/` on 2026-12-27 (OSM of 2026-12-24).

```sh
../../.venv/bin/python -I scripts/build.py                          # under 1 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests    # 1 s
inkscape output/tram-innsbruck-schema-a3.svg --export-type=pdf --export-text-to-path --export-filename=output/tram-innsbruck-schema-a3.pdf
```

Run Inkscape exports one after the other: two at once sometimes crash, also with `--app-id-tag`, and leave the old file in place.

## New in the code

- **A line's way back can be another one** (`back` in `[lines]`): 3 and STB run around the centre clockwise. Each direction is compared with OSM on its own.
- **Arrows** (`arrows`) where a line runs one way only; the check lists stretches without one. `towards` names, per line, a stop served one way only.
- **A crossing outside a hub** (`[[crossings]]`): 5 below 1, 6 and STB at Anichstraße/Bürgerstraße, where no line stops, so a hub box would be wrong.
- `[names]`: line breaks by hand. Numbers may have three letters; along vertical lines these are turned.

## Decisions so far (Claude's unless marked)

- **Title "Innsbruck und Rum"**, as on the other maps (user, 2026-12-24).
- **Colours are our own** (user, 2026-12-27: "I like them"): OSM's are six shades of red and pink, which can't be told apart side by side. HBB's amber is the user's from the other maps.
- **The Stubaitalbahn is drawn to its end, Fulpmes** (26 stops): a diagram has no scale, so it needn't run off the sheet.
- Four hubs: Landesmuseum, Hauptbahnhof, Leipziger Platz, Stubaitalbahnhof.
- Haydnplatz only towards Mühlauer Brücke (1 and 6, a loop), as in OSM. **6 stops at Bergisel both ways** (user, 2026-12-27); OSM has it only towards Igls (`osm_lacks`, here with `towards`).
- **Line 2 goes straight down between Terminal Marktplatz and Klinik** (user, 2026-12-27: Klinik was too far west). At 45° every mm down costs one sideways, and the ring's height (the names inside it, the hub boxes) sets how far down it is; a vertical stretch costs no width. This gave the west arm 15.4 mm from stop to stop instead of 11.4. Bürgerstraße's name moved inside the ring to make room, and the Inn moved east, so that it still passes between Fürstenweg and Klinik.
- The Inn is drawn for orientation, its course by eye from the geographic map.
