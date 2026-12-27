# Gmunden: a tram, bus and ship diagram with parallel lines

Started on 2026-12-27 (user: "yes, do gmunden next"), as a copy of `../st-poelten/` at `4cbadcd`. Read [../graz/CLAUDE.md](../graz/CLAUDE.md) for the idea, how it works and what the Deutschlandkarte 2027 taught, and the `CLAUDE.md` of [../innsbruck/](../innsbruck/CLAUDE.md), [../linz/](../linz/CLAUDE.md), [../salzburg/](../salzburg/CLAUDE.md) and [../st-poelten/](../st-poelten/CLAUDE.md) for what each added; here is only what's different. No code is shared.

**Status:** a first version on A3 landscape, `output/tram-bus-schiff-gmunden-schema-a3.svg` and `.pdf`: tram 161, Citybus 511, 512 and 513, and the ship from Rathausplatz to Grünbergseilbahn. Approved by the user (2026-12-27). On the site since then, on the Gmunden page (`gmunden.md`, with `docs/media/gmunden-schema-gesamt.png`): when the diagram changes, import the PDF and the picture there again.

## Files

As in `../st-poelten/`. `assets/lines/`: copied from `../../cities/gmunden/work/lines/` on 2026-12-27 (OSM of 2026-12-25). `assets/ships.json`: the descriptions of the ships' ways, from `ferry.json` there.

```sh
../../.venv/bin/python -I scripts/build.py                          # under 1 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests
inkscape output/tram-bus-schiff-gmunden-schema-a3.svg --export-type=pdf --export-text-to-path --export-filename=output/tram-bus-schiff-gmunden-schema-a3.pdf
```

## New in the code

- **A lake** (`[lake]`): an area with rounded corners. Its outline begins and ends on a long side, or the corner there gets too tight.
- **Ships** (`[ships]`): landing stages, and which of them a ship runs between, straight and dashed. The check compares the links with OSM's ways between the stages drawn and keeps names clear of them; a test checks that the stages lie on the shore.
- **`[alias]`:** OSM's other names for a stop, the same as in `../../cities/gmunden/` (`STOP_ALIAS`).
- Badges of lines with three digits stand further apart.
- `inside` also marks a stretch whose other direction is a stretch of its own at the same place: the 511 passes Einnehmerstraße twice and stops there once.

## Decisions so far (Claude's unless marked)

- **The same lines as on the geographic map** (user, 2026-12-25); that decision also covers what's left out.
- **Colours are our own**, as OSM has none: red for the tram (as on the map), blue, amber and purple for the buses.
- **The tram is drawn to its end**, Vorchdorf-Eggenberg (27 stops): a diagram has no scale, so it needn't run off the sheet.
- **Of the ships only Rathausplatz – Grünbergseilbahn** (user, 2026-12-27, who asked whether to keep just that or none): it links the centre with the 511's stop at the cable car. The first version had all six stages down to Ebensee, with Hoisn in the middle of the lake; stages belong on the shore. The dashes only say that a ship runs there, not how often.
- Six hubs: Keramik, Busbahnhof, Klosterplatz, Krankenhaus, Cumberlandpark, Weinberghof. Two crossings outside them: 511 over 512 at Druckereistraße/Bahnhofstraße, 161 over 513 west of Bezirkshauptmannschaft. Beside both, two lanes are left free, so that the bends don't get cut.
- 513 runs from Rathausplatz up to Busbahnhof and back down to Franz-Josef-Platz.
- "Abzw Bahnhof" is written out as Abzweigung Bahnhof, "Kirchham b.Vorchdorf" as Kirchham bei Vorchdorf.
- The Traun and the lake are drawn for orientation, not in their real shape.
