# Vienna: a diagram of the trams on the Ring, with parallel lines

Started on 2026-12-27 (user: "start with the trams on and around the ring"), as a copy of `../wien/` at `ce477b9`. All 29 tram lines at once seemed too many for a first try, so it has the lines on the Ring and those that end at it, to see whether it stays readable. Read [../graz/CLAUDE.md](../graz/CLAUDE.md) for the idea, how it works and what the Deutschlandkarte 2027 taught, and the `CLAUDE.md` of the other diagrams for what each added; here is only what's different. No code is shared.

**Status:** a first version on A2 landscape, `output/tram-ring-wien-schema-a2.svg` and `.pdf`: 14 lines, 225 stops. Approved by the user (2026-12-27; the questions on stop names and the one-way stops below weren't answered one by one). On the site since then, on a page of its own, "Der Endgegner" / "Final boss" (`endgegner.md`; user: not on the Vienna page), with `docs/media/wien-tram-schema-gesamt.png`, `wien-tram-ring.png` and `wien-tram-schema-donau.png`: when the diagram changes, import the PDF and the pictures there again.

## Files

As in `../wien/`, but `scripts/stops.py` works differently: the GTFS feed isn't on this computer, and the OSM extract has tracks but no tram stops. The stops were read off the geographic colour poster (`u-s-tram-wien-a1-farben.svg`, drawn from the feed of 2026-12-14), where each line is a path of its own with a mark at each stop. The lists are in `stops.py`; it checks them against the names along each line on the poster and writes `assets/lines/`. Its output names what it can't check: stops for which the poster only shows the U-Bahn station's name or none.

```sh
../../.venv/bin/python -I scripts/stops.py ../../cities/wien/output/u-s-tram-wien-a1-farben.svg    # only for other data
../../.venv/bin/python -I scripts/build.py                          # about 1 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests
inkscape output/tram-ring-wien-schema-a2.svg --export-type=pdf --export-text-to-path --export-filename=output/tram-ring-wien-schema-a2.pdf
```

## New in the code

- The legend has its groups side by side (`legend_columns`), and an entry for the arrows.
- The credit is Wiener Linien's (`credit`), not OSM's: only their timetable is used here.
- The check allows a stop that's served one way only on a line that has no `back`.
- A test that no number or arrow stands on a stop.

## Decisions so far (Claude's unless marked)

- **Trams on and around the Ring** (user). Claude's reading: 1, 2, 71 and D, which run on it, and 31, 37, 38, 40, 41, 42, 43, 44, 46 and 49, which end at it. All are drawn to their ends. The other lines aren't there, not even where they share a stop or a track (5, 9, 10, 18, O and others).
- **No 62:** since the timetable of 2026-12-14 it ends at Quartier Belvedere (as on the poster). **No Badner Bahn**, which ends at Oper/Karlsplatz: the user said trams.
- **The Ring is a loop**, roughly in its real shape, with the names of its stops inside. The lines around it keep their direction from the centre; lengths mean nothing.
- **Order on the Ring:** 71 inside, 1 outside, D between them; the 2 joins on the inside at Ring/Volkstheater. So the lines cross only in hubs, and there's no crossing outside them.
- **Colours** are the colour poster's, but for 42, 44 and 46, which would meet a line of the same colour (71, 40, D), and a darker yellow for 41. 31 and 49 share a brown, 37 and 46 a red: they never meet.
- **Names** in full, after the poster's short ones. "Ring/Volkstheater", "Oper/Karlsplatz", "Heiligenstadt", "Nußdorf", "Johnstraße" and "Michelbeuern-AKH" (42) aren't written at the trams' stops on the poster.
- **Terminal loops:** the 44 returns from Maroltingergasse by Ottakring, so Weinheimergasse and Johannes-Krawarik-Gasse are only on its way out. Döblinger Bad (37) and Eckpergasse (40) are only served on the way back; Eckpergasse really lies on the loop beyond Herbeckstraße, not between it and Alsegger Straße.
- 19 hubs.
- **The Donau is two rivers**, Donau and Neue Donau (user, 2026-12-27). They're drawn for orientation, their course by eye, but on the right sides of the 31's stops: Floridsdorfer Brücke is on the Donauinsel between them, Hubertusdamm beyond the Neue Donau.
