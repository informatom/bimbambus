# Salzburg: transit maps in the style of the Stuttgart map

This folder is **Salzburg's own copy** of the code, data and maps: started on 2026-12-21 (user) as a copy of `../graz` at commit `d51eac9`, as Salzburg is also a city of few hubs and gets all its lines from OSM. Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items for Salzburg are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels, line numbers, loops, page and legend are drawn is described in [../wien/CLAUDE.md](../wien/CLAUDE.md), and Graz's differences in [../graz/CLAUDE.md](../graz/CLAUDE.md), both as of the copy. What's written here wins for this folder. Taken out at the start: every rule that names a place or line of Vienna or Graz, and their map types. Still here but unused: the code for the U-Bahn, the Badner Bahn and own tracks, `extract_line.py` (GTFS) and some tools.

**Status (2026-12-21):** the first map is done and **approved by the user**: `output/s-salzburg-a4` (S-Bahn and Lokalbahn, A4 portrait, SVG and PDF; builds in 1.5 s). All OSM layers are downloaded, also the O-Bus and the city buses. **Next, when the user says so: the O-Bus** (see below). Not yet on the site.

## S-Bahn and Lokalbahn (`s-salzburg-a4`, 2026-12-21)

- **Fine as they are** (user): Kasern's dot (S2 is cut at the city limits, about 240 m before the station, which is 6-16 m outside), the small bulge of S3 at Hauptbahnhof (its platforms are up to 55 m from S2's; lines share a path up to 40 m, `S_SHARED`), and the kink where S3 leaves S2.
- **Legend** (user: fix): the sample name is "Aiglhof" (was Graz's "Don Bosco"); the stripes are in the colours of two lines that really share track (`shared` in `full_legend()`: S3 and S2). The O-Bus and bus samples (`page.py`: "Jakominiplatz", "Andritz", "Steyrerg.", "13A") are still the other cities': change them with those maps.
- **Salzburg Süd is drawn** (user), although 101 m outside the limits (`S_OUTSIDE`; other stops only up to 50 m outside), with its whole name (`FULL_NAMES`; Claude: "Süd" alone isn't a name).
- **A4 portrait** (user: "better for sure"): `Spec.paper` gives the page's shape without a poster's rules, so Inkscape alone makes the PDF. **The legend is at the bottom left** (user; `Spec.legend_low`), above the scale bar and the credits: at the top left it pushed the lines down and left "S1 nach Lamprechtshausen" touching "Schlachthof". The map is 1.2x larger that way. The credit line shrinks to the page's width.

## The network (user, 2026-12-21)

- Salzburg is smaller than Graz. Its lines, confirmed by the user from OSM's list:
  - **S-Bahn:** S2 and S3 (ÖBB), and S1, the **Lokalbahn** ("a sort of tram train", Salzburg AG).
  - **O-Bus** (trolley buses), 12 lines: 1–10, 12, 14. **Handled like trams** (user): they have catenary and (mostly) follow fixed routes. **Red like Vienna's trams** (user, 2026-12-21; Wikipedia's O-Bus map is red too): `#C00808`, outline `#5e0404`. S1's red from OSM (`#b72841`) is close to it: look at both together on the O-Bus map.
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

## Next: the O-Bus (not started)

What Claude found out for it so far; the decisions are the user's:
- `extract_osm_routes.py` is still Graz's: its `MAIN` and `SHORTENED` name Graz's lines, and it reads `tram_routes`. The O-Bus is in `obus_routes` (`route=trolleybus`) and runs on roads, so its routes should be found like the buses' (`bus_route()`), not chained like tram tracks.
- There's no `tram_tracks` layer: `Tracks` (turning loops, tunnels, levels) needs the O-Bus's own roads instead. Maps without trams don't load it.
- The legend says "Straßenbahn" and has Graz's and Vienna's sample names; it's at the bottom left on the S-Bahn map, where O-Bus lines may run.
- S1's red is close to the O-Bus red.

## Tests

`python3 -I -m unittest discover -s tests -t .`: the helpers on made-up inputs (under a second). `tests/test_steps.py` also builds `s-salzburg-a4` and compares every step with its fingerprints in `tests/data/` (about 2 s). Add each approved map to `QUICK` in `tests/steps.py`.
