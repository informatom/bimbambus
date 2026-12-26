# Linz: a tram and trolleybus diagram with parallel lines

Started on 2026-12-27 (user: "next city: Linz"), as a copy of `../innsbruck/` at `f196bcf`. Read [../graz/CLAUDE.md](../graz/CLAUDE.md) for the idea, how it works and what the Deutschlandkarte 2027 taught, and [../innsbruck/CLAUDE.md](../innsbruck/CLAUDE.md) for ways back, arrows and crossings; here is only what's different. No code is shared.

**Status:** a first version on A3 portrait, `output/tram-obus-linz-schema-a3.svg` and `.pdf`: trams 1, 2, 3, 4, 50 and trolleybuses 41, 43, 45, 46. The user finds the positions right (2026-12-27). On the site since 2026-12-27, on the Linz page (`linz.md`, with `docs/media/linz-schema-gesamt.png`): when the diagram changes, import the PDF and the picture there again.

## Files

As in `../innsbruck/`. `assets/lines/`: copied from `../../cities/linz/work/lines/` on 2026-12-27 (OSM of 2026-12-22).

```sh
../../.venv/bin/python -I scripts/build.py                          # under 1 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests    # 1 s
inkscape output/tram-obus-linz-schema-a3.svg --export-type=pdf --export-text-to-path --export-filename=output/tram-obus-linz-schema-a3.pdf
```

## New in the code

- The legend's groups, the lines in its examples and the title's size are in `layout.toml` (`legend`, `examples`, `title_size`).
- Numbers with two digits are as narrow as a lane, so that they fit side by side.
- `[[osm_swapped]]`: two neighbouring stops OSM's route has the wrong way round. The check says so once OSM has them right.

## Decisions so far (Claude's unless marked)

- **Portrait**, as Linz is taller than wide; title "Linz und Leonding" as on the other maps (user, 2026-12-22).
- **Colours are our own** (user, 2026-12-27: "really pretty"): OSM gives the trams four shades of pink, and 41 and 45 one colour, as well as 43 and 46. Here the trams 1 to 4 are warm, the trolleybuses blue and teal, 50 green as in OSM; green isn't beside red.
- **45 and 46 stop at Hauptbahnhof** (user, 2026-12-27): OSM has only the bus terminal's platforms A1 and A2 for them, no stop positions, so the extraction in `cities/linz` left them out, and the maps there lack the stop (`osm_lacks` here); they stay as they are (user).
- OSM's route of 1 to JKU | Universität has Taubenmarkt before Mozartkreuzung: wrong (`osm_swapped`).
- Four hubs: Mozartkreuzung, Hauptbahnhof, Unionkreuzung, Hessenplatz. Lines cross nowhere else. With 2 and 1 to the east and 3, 4 and 50 to the west of the shared stretch, the trams never cross each other.
- 41 and 43 run a loop between Hessenplatz and Unionkreuzung: south by Humboldtstraße, back by Rilkestraße and Dinghoferstraße. Their two ways meet in the hub at Unionkreuzung; in the street, one block before it.
- The Danube is drawn for orientation, its course by eye from the geographic map; the Traun isn't drawn.
