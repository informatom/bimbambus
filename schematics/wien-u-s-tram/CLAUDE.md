# Vienna: one diagram of the U-Bahn, S-Bahn, all trams and the Badner Bahn, with parallel lines

Started on 2026-12-27 (user, on the U-Bahn and the trams: "no, let's add S-Bahn and Badner Bahn"), as a copy of `../wien-u-tram/` in the state it had then (not committed). Read [../wien-u-tram/CLAUDE.md](../wien-u-tram/CLAUDE.md), [../wien-tram/CLAUDE.md](../wien-tram/CLAUDE.md) and [../wien/CLAUDE.md](../wien/CLAUDE.md) (the S-Bahn) first: their decisions hold here too. [../graz/CLAUDE.md](../graz/CLAUDE.md) has the idea and how it works. Here is only what's different. No code is shared.

**Status:** first version, on A1 landscape, `output/u-s-tram-wien-schema-a1.svg` and `.pdf`: 5 U-Bahn lines, 10 S-Bahn lines, 29 trams and the Badner Bahn, 476 stops, 99 of them hubs. The user looked at it on 2026-12-27 ("the routing seems perfect, it's just labels"); their points are done (see "Names and line ends"). On the site's "Der Endgegner" and Vienna pages since the same day (user); when the diagram changes, import the PDF and the pictures (`docs/media/wien-alle-schema-*.png`) again.

```sh
../../.venv/bin/python -I scripts/build.py                          # about 4 s
../../.venv/bin/python -I -m unittest discover -s tests -t tests    # about 7 s
for t in svg pdf; do inkscape work/u-s-tram-wien-schema-a1.svg --export-type=$t --export-plain-svg --export-text-to-path --export-filename=output/u-s-tram-wien-schema-a1.$t; done
```

**Data:** `assets/lines/` holds copies: the trams from `../wien-tram/`, the U-Bahn and the S-Bahn from `../wien/`. `BB.json` was read off the colour poster (`../../cities/wien/output/u-s-tram-wien-a1-farben.svg`, 2026-12-27): its stop marks on the Badner Bahn's path. The poster draws tunnels apart, so four stops weren't checked there: Laurenzgasse, Kliebergasse, Matzleinsdorfer Platz and Eichenstraße, where it stops as the 1 and the 62 do (confirmed by the user, 2026-12-27).

## New in the code

- **A hub's box is as large as its lines need** (user, 2026-12-27: "simple perpendicular crossings seem to be unnecessarily big, e.g. Radetzkyplatz could have the size of Nordbahnstraße's width squared"; the very big ones were clear to them). `hub_boxes()` works it out: where each line comes nearest to the hub's middle, as wide as a stop; where the lines cross or change lanes; where they end. The smallest is 4.9 mm square, a stop on two trams; before, it was 12. A `size` in the layout still wins, but none is needed now. Two pitfalls: a line bending near a hub must be measured on its real course, not on its lane (the box stood beside it), and lines that all run one way give a box without height (a test finds both).
- **A hub's name** stands on a side of its box (`label = "tr"`), so it moves along when the box changes.
- **Three thicknesses:** U-Bahn 2.3 mm, S-Bahn 1.9, trams and Badner Bahn 1.5. A thinner line may cross over a thicker one outside the hubs, with a white edge. Equally thick ones cross only in hubs, but for S80 over S7 (as in `../wien/`) and the 10 over the 44's loop, in `[[crossings]]`.
- From `../wien/`: `exit` (where lines leave the city), `second` (a line's part beyond the closed Stammstrecke), `osm_shorter`.

## Finished, and why it's wide (user, 2026-12-27)

- **No buses** ("we won't tackle the busses"). Asked about the 52's tight row and the U1's long stretch, the user said both are easy to read. Change the map only where something bothers a reader.
- **Horizontal names stretch the map sideways** (user): stops on a vertical line are 4.6 mm apart at the least, on a horizontal one 9 mm, with the names above and below in turn. Vienna itself is 29 by 23 km. So height is cheaper than width here. It's on the site's "Der Endgegner" as "Warum der Plan so breit ist".
- **The boundary conditions come first** (user: "lines have to meet where they meet and all the stops have to find some space"): so hardly anything can be moved on its own. On the same page as "Was man sich nicht aussuchen kann".

## Names and line ends (user, 2026-12-27)

- **A line ends in its hub before the lines it needn't cross** (user: "All the S-Bahns cross line O without need", at Praterstern). The check reports a line that ends beyond another (`beyond()`); it found the same in 11 more hubs. The place is `start` in the layout; a line may end on the one it meets.
- **Hubs and last stops are in the narrow Ubuntu Sans** (`font-stretch="condensed"`, 75 % as wide; the user on the sample: "looks even more beautiful"); last stops at 2.8 mm instead of 2.5, as narrow letters look smaller. Inkscape's PDF export only takes the keywords, not `75%` or `font-variation-settings`.
- **The SVG in `output/` has its letters as outlines, like the PDF** (since 2026-12-27; 4.9 MB, 0.5 MB compressed). `build.py` writes the one with text to `work/`. Reason: GNOME's image viewer (Loupe) doesn't find Ubuntu Sans and takes the wider DejaVu Sans, so names ran over the numbers (the user's "end stop labels are on top of the station names, e.g. Baumgarten"); Chrome, Firefox and inkscape did find it. To see what Loupe shows: `glycin-thumbnailer --input file://… --output x.png --size 6000`.
- **The numbers of lines that end somewhere follow the name**, on its left side too; before, they stood in front of it there ("52 Baumgarten").
- **Names side by side are at least 1.1 mm apart**, and a name isn't too near its own numbers (both in the check). Long names break inside a word ("Hüttel-|dorfer Str.", user), never leaving "Str." or "G." alone.
- **"Zentralfriedhof Tor 1", then only "Tor 2", "Tor 3", "Tor 4"** (user).

## The Ring's size (user, 2026-12-27)

- **The Ring is 134 mm wide**; it was 172, a leftover of the first tram diagram (user: the first district is surprisingly big, "the stretch Karlsplatz - Schlachthausgasse feels pretty loose"). First a draft beside the map, then taken. As high as before: the user didn't feel the height as much. Everything south-east of the Ring moved 38 mm to the left; the north, Floridsdorf and Kagran didn't, so the 2, the 31 and the D have a bend more, and the U1 a long stretch from Praterstern to Vorgartenstraße. The room went to the row from Simmering to Kaiserebersdorf. The narrow place is Salztorbrücke, between Schottenring and Schwedenplatz.
- **The U-Bahn bends as little as possible; a tram bends instead** (user, on Rathaus: "a tram is easier to bend than a subway ;-)", the U2's 90° there "feels wrong", "45 degrees would be ok"). The U2 has one bend of 45° between Schottentor and Museumsquartier, at Rathaus; the 2 goes up to it. The user on the picture: "exactly like this!"

## Decisions so far (Claude's unless marked)

- **Shared boxes:** every S-Bahn station with the name of a tram or U-Bahn stop, as the colour poster writes each of them once. New ones: Traisengasse, Brünner Straße, Hernals, Breitensee, Oberdöbling, Nußdorf, Hetzendorf, Geiselbergstraße, Erzherzog-Karl-Straße. The poster writes St. Marx twice; here it's one box (user: "it's only one stop").
- **S60 and S80 pass Matzleinsdorfer Platz** outside its box, as they don't stop there.
- **The Stammstrecke's closed section is left out**, as in `../wien/` (user), with the same note in the legend.
- **The Badner Bahn** runs with the 1 and the 62 as far as Meidling, in its blue, as thick as a tram. Its stops have names here, unlike on the A3 map.
- The U4 between Schönbrunn and Margaretengürtel, the Gürtel trams, the row of the 6 and 11 in Favoriten, the 71's end and the S-Bahn stations' neighbours moved to make room; the trams' shape west of the Ring is otherwise that of `../wien-tram/`.
