# Vienna: a diagram of the U-Bahn and all trams, with parallel lines

Started on 2026-12-27 (user: "let's tackle 1.", the U-Bahn and the trams on one diagram; the user's "final boss" behind the final boss), as a copy of `../wien-tram/` at `4b13427`. Read [../wien-tram/CLAUDE.md](../wien-tram/CLAUDE.md) first: its decisions on the trams (stops, colours, names, terminal loops, the Donau) hold here too. [../graz/CLAUDE.md](../graz/CLAUDE.md) has the idea and how it works. Here is only what's different. No code is shared.

**Status:** first version, on A1 landscape, `output/u-tram-wien-schema-a1.svg` and `.pdf`: U1, U2, U3, U4, U6 and all 29 trams, 452 stops, 86 of them hubs. The user looked at it on 2026-12-27 and asked for the S-Bahn and the Badner Bahn too, and for smaller boxes: both are in `../wien-u-s-tram/`, which goes on from here. Not on the site.

```sh
../../.venv/bin/python -I scripts/build.py                          # about 2 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests    # about 4 s
inkscape output/u-tram-wien-schema-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/u-tram-wien-schema-a1.pdf
```

**Data:** `assets/lines/` holds copies: the trams' from `../wien-tram/` (timetable of 2026-12-14, read off the colour poster), the U-Bahn's from `../wien/` (OSM, 2026-12-02), so the credit names both. When stops change there, copy them again.

## New in the code

- A line may have a `width` of its own: the U-Bahn's is 2.3 mm, the trams' 1.5. Lines with one are drawn below the others, with larger stops.
- **A tram may cross over the U-Bahn outside a hub**, with a white edge around it, drawn without an entry in the layout. The check reports such a crossing too near a stop, a number or a hub. Two trams or two U-Bahn lines still cross only in hubs (but for the 10 over the 44's loop, in `[[crossings]]`).
- The check also finds a line that runs through a hub where it doesn't stop, and hubs that touch.
- `[alias]` is per line: "Karlsplatz" is part of Oper/Karlsplatz, "Volkstheater" (U2, U3) of Ring/Volkstheater, "Südtiroler Platz – Hauptbahnhof" of Hauptbahnhof.
- Tests: the U-Bahn's ends, the crossings over it, and that U-Bahn and trams share a stop only in a hub.

## Decisions so far (Claude's unless marked)

- **The trams' layout came first**, and the U-Bahn was fitted in. The trams kept their shape; where they meet the U-Bahn, their stops moved. New long straights: the U6 along the Gürtel, the U3 from Stubentor to Schlachthausgasse, the U1 from Kagraner Platz to Vorgartenstraße.
- **Every stop where one can change between U-Bahn and tram is a box.** Which ones: the stops with the same name, as the geographic poster writes each of them once for both (Vorgartenstraße, U1 and 12, too).
- **Volkstheater:** the U2 and U3 stop in the box Ring/Volkstheater. The 49's next stop, also called Volkstheater, stays a stop of its own beside the U3 (user: "yes it's two stops for the tram (you can walk into the subway station from both)").
- **Not linked, as the names differ:** Schönbrunn (U4) and Schloss Schönbrunn (10, 60), Keplerplatz (U1) and Columbusplatz (O), Stadtpark (U4) and Weihburggasse (2), Zieglergasse (U3) and Westbahnstraße/Zieglergasse (49).
- **No S-Bahn and no Badner Bahn:** the user asked for U-Bahn and trams.
- The U-Bahn has its own colours. Some trams have similar ones (71 and U4, O and U3, 6 and U2); the wider stroke tells them apart.
