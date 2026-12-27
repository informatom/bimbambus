# Vienna: a diagram of all tram lines, with parallel lines

Started on 2026-12-27 (user: "start with the trams on and around the ring"), as a copy of `../wien/` at `ce477b9`. All 29 tram lines at once seemed too many for a first try, so it began with the lines on the Ring and those that end at it, to see whether it stays readable, and grew from there. Read [../graz/CLAUDE.md](../graz/CLAUDE.md) for the idea, how it works and what the Deutschlandkarte 2027 taught, and the `CLAUDE.md` of the other diagrams for what each added; here is only what's different. No code is shared.

**Status:** third version, on A1 landscape, `output/tram-wien-schema-a1.svg` and `.pdf`: all 29 lines, 400 stops, 50 hubs (2026-12-27; user: "now add the last six lines too"). Approved by the user the same day, and on the site since then, on a page of its own, "Der Endgegner" / "Final boss" (`endgegner.md`), and since it's finished also on the Vienna page (`wien.md`; user, 2026-12-27; the PDF and `wien-tram-schema-a1.png`). The pictures are `wien-tram-schema-a1.png`, `wien-tram-schema-ring.png`, `wien-tram-schema-guertel.png`, `wien-tram-schema-31.png`, `wien-tram-schema-floridsdorf.png` and `wien-tram-schema-kreuzung.png`, all in `docs/media/`: when the diagram changes, import the PDF and the pictures there again. Earlier versions are in git: 14 lines on A2 (`tram-ring-wien-schema-a2`) at `6c53c67`, 23 lines up to the Gürtel and the Donau (340 stops, 44 hubs) at `85518ff`.

## Files

As in `../wien/`, but `scripts/stops.py` works differently: the GTFS feed isn't on this computer, and the OSM extract has tracks but no tram stops. The stops were read off the geographic colour poster (`u-s-tram-wien-a1-farben.svg`, drawn from the feed of 2026-12-14), where each line is a path of its own with a mark at each stop. The lists are in `stops.py`; it checks them against the names along each line on the poster and writes `assets/lines/`. Its output names what it can't check: stops for which the poster only shows the U-Bahn station's name or none.

```sh
../../.venv/bin/python -I scripts/stops.py ../../cities/wien/output/u-s-tram-wien-a1-farben.svg    # only for other data
../../.venv/bin/python -I scripts/build.py                          # about 1 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests
inkscape output/tram-wien-schema-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/tram-wien-schema-a1.pdf
```

## New in the code

- The legend's groups stand where `legend_groups` says (right of and below `legend_at`); it has an entry for the arrows.
- The credit is Wiener Linien's (`credit`), not OSM's: only their timetable is used here.
- The check allows a stop that's served one way only on a line that has no `back`.
- A test that no number or arrow stands on a stop, and one that lines of the same colour never share a stop.
- A line that ends in a hub ends in a semicircle, not a rectangle (user, 2026-12-27): `stroke-linecap="round"`.

## Decisions so far (Claude's unless marked)

- **First the trams on and around the Ring, then up to the Gürtel and the Donau** (user). Claude's reading: 1, 2, 71 and D, which run on the Ring; 31, 37, 38, 40, 41, 42, 43, 44, 46 and 49, which end at it; and 5, 6, 9, 12, 18, 52, 60, 62 and O, which run between Ring, Gürtel and Donau or reach the Gürtel. All are drawn to their ends. Then the last six (user): 10, 11, 25, 26, 27 and 30, in the legend as "Die Außenbezirke" (the user's title).
- **Two arcs around the Ring:** the 5 and 12 inside the Gürtel, the 6 and 18 on it. They cross the lines from the Ring in hubs, which is why there are so many.
- **The 62 isn't on the Ring:** since the timetable of 2026-12-14 it ends at Quartier Belvedere (as on the poster). **No Badner Bahn**, which ends at Oper/Karlsplatz: the user said trams.
- **The Ring is a loop**, roughly in its real shape, with the names of its stops inside. The lines around it keep their direction from the centre; lengths mean nothing.
- **Order on the Ring:** 71 inside, 1 outside, D between them; the 2 joins on the inside at Ring/Volkstheater. So the lines cross only in hubs. The one crossing outside a hub on the whole sheet is the 10 over the 44's terminal loop, north of Maroltingergasse.
- **Colours** are the colour poster's, but for 42, 44 and 46, which would meet a line of the same colour (71, 40, D), and a darker yellow for 41. The 5 (dark blue), 6 (purple), 12 (light green) and 60 (green) have other colours than there. Lines that share a colour never meet: 31 and 49, 37, 46 and 18, 1 and 9, 2 and 52, 38 and 62, 40 and 6, 43 and O, 71 and 60, and with the last six: 10 and 25 with 38 and 62, 11 with 31 and 49, 26 with 6 and 40, 27 with 60 and 71, 30 with 18, 37 and 46.
- **Names** with g., str. and pl. for Gasse, Straße and Platz, only on this diagram, not on the other cities' (user, 2026-12-27). `build.py` shortens them (`shorten`), the legend's too; `layout.toml`, `stops.py` and `assets/lines/` keep them in full. "Ring/Volkstheater", "Oper/Karlsplatz", "Heiligenstadt", "Nußdorf", "Johnstraße" and "Michelbeuern-AKH" (42) aren't written at the trams' stops on the poster.
- **Two corrections by the user** (2026-12-27) to what the poster shows: at Kliebergasse the 1, 18 and 62 stop (the poster has only the 1's mark), so the 1 runs with them from Matzleinsdorfer Platz to there; at Dommayergasse the 10 and 60 stop (the poster has only the 10's mark). And the 25's stop without a name on the poster is Hardeggasse (user).
- **Enkplatz is one stop** for the 11 and 71, though the poster has two marks for the 11 there (confirmed by the user, 2026-12-27). The 10 ends at the same Dornbach stop as the 2 and 43 (user).
- **Terminal loops:** the 44 returns from Maroltingergasse by Ottakring, so Weinheimergasse and Johannes-Krawarik-Gasse are only on its way out. Mariahilfer Straße/Kaiserstraße (5; confirmed by the user), Döblinger Bad (37) and Eckpergasse (40) are only served on the way back; Eckpergasse really lies on the loop beyond Herbeckstraße, not between it and Alsegger Straße.
- **The Donau is two rivers**, Donau and Neue Donau (user, 2026-12-27). They're drawn for orientation, their course by eye, but on the right sides of the 31's stops: Floridsdorfer Brücke is on the Donauinsel between them, Hubertusdamm beyond the Neue Donau.
