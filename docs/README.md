# Pictures for the websites

This folder holds the pictures that describe the project on its two websites. The pages themselves aren't here: they live on the sites, and the sites are their source.

- **[maps.mittenin.at](https://maps.mittenin.at/)**: the maps' own website (BimBamBus), in German and English, in `/daten/DATA/rust/sites/maps.mittenin.at`. Its `CLAUDE.md` says how to work on it.
- **[ki.mittenin.at](https://ki.mittenin.at/)**: one project page about the maps (`pages/projekte/oeffi-karten.md`), in `/daten/DATA/rust/sites/ki.mittenin.at`. Claude changes it only after asking.

The first drafts of both were written in this folder and moved to the sites on 2026-12-16. They were deleted here on 2026-12-20; they're in the git history before that date.

## `media/`

- **Close-ups of the maps**, made from the maps in `cities/<city>/output/` with `cities/<city>/scripts/tools/crop.py` (run from the city's folder). The before-and-after pictures come from older maps in the git history, and the two raw-data pictures (`daten-roh.png`, `daten-karte.png`) from a one-off script that drew the OSM tracks and GTFS shapes in the A1 poster's frame. Each one is on maps.mittenin.at under the same name, as an identical copy: a new version goes into both places (on the site through its qed server, `import_file`).
- **`teufel-*.png`** (2026-12-20, "Der Teufel steckt im Detail" on "Was schwierig war"): four before-and-after pairs from `todo/`, with the label band ("vorher (git)", "nachher") cut off, so the captions say which side is which: `teufel-schottentor.png` (A0; left the poster, right the shared-ends rule), `teufel-kagran.png` (A0; the shared-ends rule at a bus hub), `teufel-huetteldorf.png` (red A1; badge rows never split), `teufel-schottenring.png` (red A1; "1 71 D" gone). The Vienna maps with the Graz rules were never kept, so these can't be made again.
- **`regel-burgring.png`** (2026-12-20, "Welche Regeln eine Karte hat"): 57A at Burgring on the A0, before the bus loops were closed (left, `output/u-s-tram-bus-wien-a0.svg` at commit `e112f24`) and after (right, at `8dd3c9c`), map units 7700 6780 8040 7020, 800 px each, 20 px apart, made with `crop.py`.
- **`regel-froedenplatz.png`** (2026-12-20, the same page): line 11 at Frödenplatz on the red A1, before the tram splits (left, `output/u-s-tram-wien-a1.svg` at `8dd3c9c`) and after (right, at `b10db6e`), map units 3800 4800 4060 4990, 800 px each, 20 px apart.
- **`register-namen.png`** (2026-12-20, "Wie die Karten schneller wurden"): the centre of the red A1 poster (`cities/wien/output/u-s-tram-wien-a1.svg`, map units 3850 3080 4550 3330, 1680 px wide, made with `crop.py`), with the box of every name in purple, one place being tried for "Gredlerstr." in blue (map units 4182 3147 4263 3167), and the two boxes it meets ("31 71", NESTROYPLATZ) in orange. The boxes were measured from the SVG's text with Ubuntu Sans by a one-off script (deleted); turned line numbers along the lines have none.
- **`test-karte.png`** (2026-12-20, "Wozu Tests?"): Schottentor on the red A1 poster (left, `cities/wien/output/u-s-tram-wien-a1.svg`) and on Vienna's test map `places-a1` (right, `cities/wien/work/test-places-a1.svg`, made by `python3 -I tests/steps.py update places-a1`), the same area (map units 3680 2890 4280 3320, 900 px each, 20 px apart), made with `crop.py`.
- **`salzburg-*.png`** (2026-12-21), made with `crop.py` from Salzburg's maps: `salzburg-s-gesamt.png` (A4, without the credit line), `salzburg-obus-zentrum.png` (A2) and `salzburg-bus-zentrum.png` (A1, map units 2330 4500 3450 5315) on the page "Salzburg"; `salzburg-drei-karten.png` (all three sheets at their true relative sizes, transparent between them) on "Was macht eine Stadt besonders?"; on "Was schwierig war", two pairs, each 900 px a side, 20 px apart: `salzburg-ausschnitt.png` (left a draft with all labels on the big map, right the cut-out "Zentrum") and `salzburg-linie-11.png` (map units 1950 5030 2850 5600; left the draft with line 11's false terminus, right the finished map). The two drafts were never committed, so the left halves can't be made again.
- **`projekt-oeffi-karten.png`**: the project's picture on ki.mittenin.at; the site tilts it with its own `assets/tilt.sh`, like its other project pictures.
- **The mascot Bimbam**:
  - `mascot.jpg`: the first version, kept for a T-shirt or so.
  - `mascot2.jpg`: made from it with Google Gemini (Nano Banana).
  - `mascot2.png`: cut out from that, transparent and trimmed. It's at the top of the README; until 2026-12-21 it was also at the top of the site's start page.
- **Surri, Bimbam's friend from Salzburg** (2026-12-21): an O-Bus, named after its hum ("surrt") as Bimbam is after its bell; turquoise, with two trolley poles, rubber tyres and a Mozart wig under the same cap. Made with Google Gemini (Nano Banana), with `mascot2.jpg` as the model:
  - `surri.jpg`, and `surri.png`, cut out from it, transparent and trimmed; on the site's Salzburg page.
  - `surri+bimbam.jpg`, the two giving each other a high five, and `surri-bimbam.png`, cut out from it (no "+", as it's awkward in web addresses).
- **Tutti, the S-Bahn, and Wuschl, the U-Bahn** (2026-12-21), also made with Google Gemini (Nano Banana), named after the horn ("tut-tut"; "tutti" is also "all together" in music) and the wind from the tunnel ("wusch", which leaves the hair "verwuschelt"):
  - `tutti.png`: Tutti on white, as generated; the second carriage is cut off at the picture's right edge, so the cut-out of Tutti alone, `tutti-graz.png`, ends after the first one. It's on the site's Graz page (as `tutti.png`).
  - `wuschl.jpg`, and `wuschl.png`, cut out from it, transparent and trimmed. For Vienna (user), once the site has a Vienna page.
- **The four together**: `group.png` (transparent, 2379 px wide): Tutti, Wuschl, and Surri and Bimbam's high five, put together from the single pictures, not generated; Wuschl hides Tutti's cut-off end. At the top of the site's start page (as `bimbam-gruppe.png`, 1800 px).
- **Favicon**: `favicon.ico` (16 to 256 px; the site's tab icon) and `favicon.png` (512 px, the source): Bimbam's face, cut from `mascot2.png`, with rounded corners.

## `todo/`

Pictures for the "Der Teufel steckt im Detail" section on maps.mittenin.at, rewritten on 2026-12-20 with four of them (moved to `media/` as `teufel-*.png`; the originals are in git). They come from the rebuilds of 2026-12-20, when Vienna's maps were built with the rules found on the Graz maps, and show what went wrong at places such as Schottentor, Hütteldorf, Karlsplatz and the hubs at Heiligenstadt, Kagran, Liesing and Reumannplatz. Delete each one once it's on the site or no longer needed. Each is before (the approved map, from git) and after (with the Graz rules); "rot" is the red A1 poster, "farben" the colour A1 poster, "a0" the bus poster, "hub" bus hubs on A0:
- `a0-schotten-wide.png` (and `a0-schottentor.png`, now `media/teufel-schottentor.png`): "37 38 40 41 42" on Währinger Straße before Schottentor gone. Cause: `HINT_TOGETHER` 2.5, so 43/44 no longer counted as crossing there and there was no junction (first wrongly blamed on the name SCHOTTENTOR).
- `schotten-test.png`: the shared-ends rule on a small test map with only the Schottentor lines: "37 38 40 41 42" back, "43 44" new on Alser Straße.
- `hub-liesing.png`, `hub-kagran.png` (shows the rule best; now `media/teufel-kagran.png`), `hub-heiligenstadt.png`, `hub-reumannplatz.png`: the shared-ends rule; each street out of a hub gets its bus numbers. The user: the rule is right.
- `rot-huetteldorf.png` (now `media/teufel-huetteldorf.png`), `farben-huetteldorf.png`, `a3-huetteldorf.png`: badge rows never split; U4 and S45 in one row only fit right of the station, the name below them, the S45 badge on tram 49 at Deutschordenstr. (on A3 no visible change).
- `a3-karlsplatz.png`: badges together; BB next to U2 at Karlspl. (the user: better, but not worth a rebuild).
- `rot-1.png` (Josefstadt): "43 44" new on Landesgerichtsstraße (shared ends), Albertg. moved, "12▶" at Thaliastraße gone. `rot-2.png` (Matzleinsdorfer Platz): numbers moved a few px.
- `rot-3.png`: "37 38" before Alserbachstr. gone; numbers may only touch names, and stop dots counted as names (the user then allowed numbers on dots again).
- `rot-4.png` (Praterstern): shared ends put two "5"s on 5's tiny loop, "5 O" gone (the user: the tiny loops keep their numbers).
- `rot-5.png` (Johann-Nepomuk-Berger-Platz): "44" new east of the junction; `rot-6.png`: "18 62 O" clear of the Hauptbahnhof marker; `rot-7.png`, `rot-8.png`, `rot-9.png` (Maroltingerg., Penzinger Str., Gersthof): small moves; at Gersthof "Schöffelg." now touches a "9". All fine or too small to matter.
- `rot-10.png`: not described in the old session.
- `rot-11.png` (now `media/teufel-schottenring.png`): "1 71 D" on the Ring between SCHOTTENTOR and Börse gone (it lay partly on the name); "Salztorbrücke" now touches a "1". `rot-12.png`: "◀1" on 1's loop by the Oper gone (it lay on the KARLSPLATZ marker). Both left open by the user.
