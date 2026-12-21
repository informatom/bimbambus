# Salzburg: transit maps in the style of the Stuttgart map

This folder is **Salzburg's own copy** of the code, data and maps: started on 2026-12-21 (user) as a copy of `../graz` at commit `d51eac9`, as Salzburg is also a city of few hubs and gets all its lines from OSM. Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items for Salzburg are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels, line numbers, loops, page and legend are drawn is described in [../wien/CLAUDE.md](../wien/CLAUDE.md), and Graz's differences in [../graz/CLAUDE.md](../graz/CLAUDE.md), both as of the copy. What's written here wins for this folder. Taken out at the start: every rule that names a place or line of Vienna or Graz, and their map types. Still here but unused: the code for the U-Bahn, the Badner Bahn and own tracks, `extract_line.py` (GTFS) and some tools.

**Status (2026-12-21):** three maps are done and **approved by the user**, as SVG and PDF: `output/s-salzburg-a4` (S-Bahn and Lokalbahn, A4 portrait; builds in 1.5 s) and `output/s-obus-salzburg-a2` (with the O-Bus, A2 portrait; 16 s; "I like it a lot") and `output/s-obus-bus-salzburg-a1` (with the city buses, A1 portrait; 35 s; "I am happy with it"). On the site since 2026-12-21 (page "Salzburg"; published by the user, who found the text fine).

## S-Bahn and Lokalbahn (`s-salzburg-a4`, 2026-12-21)

- **Fine as they are** (user): Kasern's dot (S2 is cut at the city limits, about 240 m before the station, which is 6-16 m outside), the small bulge of S3 at Hauptbahnhof (its platforms are up to 55 m from S2's; lines share a path up to 40 m, `S_SHARED`), and the kink where S3 leaves S2.
- **Legend** (user: fix): the sample name is "Aiglhof" (was Graz's "Don Bosco"); the stripes are in the colours of two lines that really share track (`shared` in `full_legend()`: S3 and S2). The bus samples (`page.py`: "13A", "14A", "9A") are still Vienna's: change them with the bus map.
- **Salzburg Süd is drawn** (user), although 101 m outside the limits (`S_OUTSIDE`; other stops only up to 50 m outside), with its whole name (`FULL_NAMES`; Claude: "Süd" alone isn't a name).
- **A4 portrait** (user: "better for sure"): `Spec.paper` gives the page's shape without a poster's rules, so Inkscape alone makes the PDF. **The legend is at the bottom left** (user; `Spec.legend_low`), above the scale bar and the credits: at the top left it pushed the lines down and left "S1 nach Lamprechtshausen" touching "Schlachthof". The map is 1.2x larger that way. The credit line shrinks to the page's width.

## The network (user, 2026-12-21)

- Salzburg is smaller than Graz. Its lines, confirmed by the user from OSM's list:
  - **S-Bahn:** S2 and S3 (ÖBB), and S1, the **Lokalbahn** ("a sort of tram train", Salzburg AG).
  - **O-Bus** (trolley buses), 12 lines: 1–10, 12, 14. **Handled like trams** (user): they have catenary and (mostly) follow fixed routes; they can also run on batteries. **Red like Vienna's trams** (user, 2026-12-21; Wikipedia's O-Bus map is red too): `#C00808`, outline `#5e0404`. S1's red from OSM (`#b72841`) is close to it: look at both together on the O-Bus map.
  - **City buses**, 14 lines: 11, 17, 21, 22, 23, 24, 25, 27, 28, 32, 34, 35, 36, 37. Regional buses (three digits, such as 120 or 150X) are left out, as in Graz.
- Some lines have more than two relations in OSM (O-Bus 4, 5, 9, 12; buses 23, 27, 28, 34), and 37 has only one: their two directions have to be chosen, as for Graz's buses.

## Data

All from OSM (`network=Salzburger Verkehrsverbund`), in `assets/osm/salzburg-2026-12-21/`. **The user downloads the layers with curl** (2026-12-21): `fetch_osm.py ... --curl` checks what's there and prints the commands for what's missing, 5 s apart.

- **S-Bahn:** S3 has two pairs of relations, to Schwarzach-St. Veit and to Saalfelden. `MAIN` in `extract_sbahn.py` takes **Saalfelden** (user, 2026-12-21: further away and well known; its relations also have no gaps); it only matters for the exit label.
- S1's stop "Salzburg Hauptbahnhof (S-Bahn)" is renamed to "Salzburg Hauptbahnhof", so that all lines share one station (Claude).
- Colours are OSM's, as in Graz: S1 `#b72841`, S2 `#0072bc`, S3 `#22b24c`; striped where S2 and S3 share track.
- Districts: OSM has 27 (`admin_level=10`), without numbers, so the first map doesn't draw them (`DISTRICT_NUMBERS` is empty).

```sh
python3 -I scripts/fetch_osm.py assets/osm/salzburg-2026-12-21 --curl     # prints the curl commands
python3 -I scripts/extract_sbahn.py assets/osm/salzburg-2026-12-21 work/lines
python3 -I scripts/build_map.py s-salzburg-a4 assets/osm/salzburg-2026-12-21   # output/s-salzburg-a4.svg
inkscape output/s-salzburg-a4.svg --export-type=pdf --export-text-to-path --export-filename=output/s-salzburg-a4.pdf
```

## S-Bahn and O-Bus (`s-obus-salzburg-a2`, approved by the user on 2026-12-21)

```sh
python3 -I scripts/extract_osm_routes.py assets/osm/salzburg-2026-12-21 work/lines obus
python3 -I scripts/build_map.py s-obus-salzburg-a2 assets/osm/salzburg-2026-12-21   # 16 s, with the cut-outs (in work/)
inkscape output/s-obus-salzburg-a2.svg --export-type=pdf --export-text-to-path --export-filename=output/s-obus-salzburg-a2.pdf
```

How it's made (user's decisions are marked, the rest is Claude's, approved with the map):
- **A2 portrait** as Graz's trams (`POSTERS["A2"]`), the legend at the bottom left. The network fills the width from Walserfeld to Mayrwies, so the legend's corner costs nothing.
- **Routes** stop to stop along the relations' roads (`bus_route()`), no gaps. Of lines with more than two relations, the longest plain pair: 4 to Mayrwies (short runs to Langwied), 5 to Grödig (short runs to Birkensiedlung, which is on the way), 9 to Kommunalfriedhof (Justizgebäude), 12 to Josefiau (Fanny-von-Lehnert-Str.). Ends of short runs aren't marked.
- **5 is cut at the city limits** ("5 nach Grödig", `TRAM_EXIT`): Grödig is 3 km outside. 1, 2, 4, 10 end up to 450 m outside and 7 passes through Elsbethen: drawn whole.
- **Stop names** without "Salzburg ", " S-Bahn" and platform letters ("(A)"), so that "Aigen S-Bahn" shares the station's name (`clean()`).
- **Turning loops, tunnels and levels** come from the O-Bus's own roads (`TRAM_LAYERS`). The layer `obus_wires` (every road with trolley wires, fetched by the user on 2026-12-21) adds the roads they turn on, and `LOOP_TURN` 120° lets them turn at street corners (70° for trams): all loops follow real roads. **O-Buses also run on batteries** (user), so the wires don't show every way they take: where the way round would be over 500 m longer (`LOOP_DETOUR`; 14 at Polizeidirektion: 2.4 km), the loop is a simple turn at the stop.
- **Line numbers with no room on their stretch become a horizontal label beside it**, with intervals (user's idea, 2026-12-21: "allow a hint to become a label for a segment"): `segment_labels()`, `with_ranges()`. "1–4 6" means 1, 2, 3, 4 and 6: three or more in a row, never over a missing number (12 14 stays). **No smaller gaps between numbers on the line** (user: a hint that isn't horizontal is harder to read already); intervals on the line alone would have saved only 1 of 27. Placed last, so no name moves; a thin line leads to the stretch if the label isn't right beside it; one-way lines get an arrow with a shaft (a turned triangle doesn't show where it points). **An arrow right behind a number or an interval is only for that one ("1 3↙"); with a space, it's for all of them ("3 5–10 14 ↖")** (user, who read "1 3 ↙" as both), also for the numbers on the lines (`HINT_ARROW_GAP`); the legend shows both. Stretches under 40 m get none. The legend explains it.
- **Two enlarged cut-outs** (user's ideas, 2026-12-21; dropped once as "not helpful", then kept with these labels on them): "Zentrum" (Karajanplatz to Mirabellplatz, 3x) and "Karolinenbrücke" (the bridge near UKH, 4.8x), square white panels side by side above the legend, as wide as it is; dashed frames show the parts on the big map. Inside the frames, the big map has no such labels: they're **on the cut-outs** (user). The cut-outs are maps of their own (`Spec.window`, `Spec.insets`; `s-obus-salzburg-zentrum` and `-bruecke`), built at the same time as the big map in their own processes (19 s for all with the PNG), with names and lines as large as there; their reports are in `work/s-obus-salzburg-*.txt`. On "Zentrum", Ferdinand-Hanusch-Platz goes south of its stop (user; `Spec.names_below`), so that the numbers of the Staatsbrücke are right beside it. First ruled out for the bus map (user), which then got one after all (below).
- **Where 14 turns round at Polizeidirektion** the user doesn't know; at Alpensiedlung P+R they remember strange routes: both stay as drawn.
- **Level crossings** with S1 at Itzling (6): **S1 on top** (user, 2026-12-21; `LEVEL_S_TOP`), as for Graz's buses.

**Compared with Wikipedia's O-Bus map** (user, "just out of curiosity"; done 2026-12-21): ["Map of the Salzburg trolleybus"](https://commons.wikimedia.org/wiki/File:Map_of_the_Salzburg_trolleybus.png) by Maximilian Dörrbecker (Chumwa), the author of the Stuttgart map; state January 2018, CC BY-SA 2.0, in `assets/reference/` (not in git). Only looked at, nothing copied.
- **The same:** all 12 lines, nearly the same routes, the tunnels under the airport and through the Mönchsberg, and the one-way loops at Alpensiedlung P+R that the user remembered as strange.
- **Changed since 2018:** 5 ended at Birkensiedlung and Hauptbahnhof (now Grödig and Itzling Pflanzmann), 10 mostly at Himmelreich (now Walserfeld); about ten stops have new names (Moosstr. is Quartier Riedenburg).
- **He does differently:** thicker lines and larger text; numbers beside the lines, fewer, once for both banks of the Salzach, none on the Staatsbrücke; arrows apart from the numbers; a thin line from a crowded stop to its name in free space (Hanuschplatz, Karajanplatz); white badges where only some trips end (we don't mark those); buildings, streets and the runway in the background.
- **Where 14 turns:** his map has the depot (Betriebshof) right at Polizeidirektion. 14 may turn there; not checked.

## S-Bahn, O-Bus and buses (`s-obus-bus-salzburg-a1`, approved by the user on 2026-12-21)

```sh
python3 -I scripts/extract_osm_routes.py assets/osm/salzburg-2026-12-21 work/lines/bus bus
python3 -I scripts/build_map.py s-obus-bus-salzburg-a1 assets/osm/salzburg-2026-12-21   # 35 s, with the cut-out (in work/)
inkscape output/s-obus-bus-salzburg-a1.svg --export-type=pdf --export-text-to-path --export-filename=output/s-obus-bus-salzburg-a1.pdf
```

**A1 portrait, with one cut-out** (user; first tried without). User's decisions are marked, the rest is Claude's, approved with the map:
- **12 of the 14 lines:** without 35 (540 m of 13 km inside the city) and 37 (91 m of 11 km, no stop inside); confirmed by the user.
- **Cut at the limits** (`BUS_EXIT`): 21 at both ends (Fürstenbrunn, Bergheim: a pair, first where direction 0 starts), 24 Freilassing, 25 Grödig, 36 Wals. 27, 28 and 32 are drawn whole (up to 1.1 km outside).
- Stop names that OSM spells in two ways get one spelling (`clean()`: Kreuzstraße, Poschingerstraße, Viehhausen, Christian-Doppler-Klinik).
- **Tight legend** (user, 2026-12-21: "removing the wide white gaps right to the text columns"): on the bus map each column is as wide as its longest text, and "Namen" stands under the S-Bahn's column. The legend is 28 % narrower and fits between the limits and the page's edge, so the map is 9 % larger. The other two maps' legends are unchanged.
- **Own page size `A1-salzburg`** (names a fifth smaller: Claude's choice, confirmed by the user 2026-12-21): the space gained by the smaller names goes to the centre; names are 5.6 pt, as on Graz's A2 and Vienna's red A1 (`A1-hoch`: 6.9 pt).
- **Line 11, a wrong stop order in OSM** (found by the user, 2026-12-21: no numbers between Karl-Höller-Str. and Akademisches Gymnasium, where 11 and 23 run one way): its relation to Salzburgarena lists Karl-Höller-Straße after the terminus, so the route went 5 km back over itself: a false terminus there and missing numbers. `in_order()` in `extract_osm_routes.py` puts stops listed after the terminus back in their place and lists them. Only 11 had this.
- **Ferdinand-Hanusch-Platz south of its stop** (user; `names_below`, now also for bold names: `NAME_BELOW_GAPS`): the bridge's labels have the north side. Stretches of 40 m or more without numbers: 2 instead of 6.
- **One cut-out, "Zentrum"** (user agreed, 2026-12-21; `s-obus-bus-salzburg-zentrum`): Karajanplatz to Mirabellplatz, 2.4x, as wide as the legend and above it. The labels beside the lines, up to six in a stack over the river, are only on it. On the big map Ferdinand-Hanusch-Platz stays as it was (user: "surprisingly well for the actual mess of lines there"): don't move it. On the cut-out, "17 21 22 23 27" goes right of its stretch, over the river, as the label next to it (user; `HINT_LABEL_RIGHT`), and the heading says "2,4-fach vergrößert" (user; only on panels wider than 1000 px, it doesn't fit on the O-Bus map's). The bridge near UKH needs no cut-out: its labels are readable.
- Left as it is: HAUPTBAHNHOF touches a line a little (62 px²).

## Tests

`python3 -I -m unittest discover -s tests -t .`: the helpers on made-up inputs (under a second). `tests/test_steps.py` also builds the two quick maps (`QUICK` in `tests/steps.py`: A4 and A2) and compares every step with its fingerprints in `tests/data/` (about 20 s; the cut-outs aren't compared, only built). The bus map is slower and checked on its own, as Graz's: `python3 -I tests/steps.py check s-obus-bus-salzburg-a1` (about 40 s). The quick maps have no buses, so **run it after every change to the code**.
