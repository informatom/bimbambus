# Linz: transit maps in the style of the Stuttgart map

This folder is **Linz's own copy** of the code, data and maps: started on 2026-12-22 (user) as a copy of `../salzburg` at commit `8a6b35c`, the closest city: all lines from OSM, taller than wide (portrait), a Lokalbahn counted as S-Bahn, and trolleybuses, which Salzburg's copy draws like trams. Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items for Linz are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels, line numbers, loops, page and legend are drawn is described in [../wien/CLAUDE.md](../wien/CLAUDE.md), Graz's differences in [../graz/CLAUDE.md](../graz/CLAUDE.md) and Salzburg's in [../salzburg/CLAUDE.md](../salzburg/CLAUDE.md), each as of its copy. What's written here wins for this folder. Taken out at the start: Salzburg's map types and every rule that names a place or line of Salzburg (Salzburg Süd, S3's relation pair, 5 to Grödig, the cut-outs, Ferdinand-Hanusch-Platz, the bus exits and the stop-name fixes in `extract_osm_routes.py` still to do with the trams). Still here but unused: the code for the U-Bahn, the Badner Bahn and own tracks, `extract_line.py` (GTFS) and some tools.

**Status (2026-12-22):** copied; the lines confirmed by the user; Leonding added; **the S-Bahn map `s-linz-a4` (A4 portrait) and the tram and O-Bus map `s-tram-obus-linz-a2` (A2 portrait) are done** (user, 2026-12-22: "I think it's well done"; the names Hauptbahnhof and Hessenplatz, which cross a line, didn't disturb the user). All twelve layers are there, from 2026-12-22. Next: the city buses.

**The S-Bahn map** (2026-12-22): not cropped (`crop` off): all lines run south of the Danube, east to west, so the crop cut off Urfahr and gained only 10%; the whole city is on the page, the legend in the empty corner beside Urfahr (top left). Hauptbahnhof's five end badges in two rows (user: "make it 2 rows of labels"; `BADGE_ROW = 3` in `settings.py`, for every map of this copy). The S4 leaves "nach Kirchdorf an der Krems" (user: "better-known" than Micheldorf, where OSM's relation ends; `END_NAMES` in `extract_sbahn.py`). The stations confirmed by the user. The legend's panel is at least as wide as its title (`page.py`). No fingerprints yet: the tests haven't been run.

## The network (user, 2026-12-22)

Linz is about twice Salzburg's size, also taller than wide. The lines, confirmed by the user from OSM's list (`work/overview.json`, tags only):
- **S-Bahn:** S1 to S4 (ÖBB) and **S5, the Lokalbahn** (Stern & Hafferl; counts as S-Bahn, user). Regional (R, REX) and long-distance trains are left out.
- **Tram:** 1, 2, 3, 4 and **50, the Pöstlingbergbahn** (an adhesion railway, one of the steepest; not a cog railway). The night tram N82 is left out.
- **Trolleybus (O-Bus):** 41, 43, 45, 46.
- **City buses** (Linz Linien): 11, 12, 17, 18, 19, 25, 26, 27, 33, 33a, 38, 70, 71, 72, 73, 77, and the district lines ("Stadtteillinien") 101-108, 150, 191, 192, 194: at first left out, then put in (user, 2026-12-22), as Linz AG's own map shows them (`work/liniennetzplan-stadtverkehr-linz.pdf`, "Verkehrslinienplan", valid from January 2026, downloaded by the user; not in git, used only to check which lines run, never traced). It draws them thinner; how we draw them is decided at the bus map. Left out: the rail replacement buses 600 and 603, and the night bus N83. Buses of other operators (Postbus, Welser, ...) are regional.
- **The map is Linz and Leonding** (user, 2026-12-22: "quite a bit of linz's public transport covers leonding"; Linz AG's map shows both): tram 3 to Trauner Kreuzung, buses 11, 17, 19, 191, 192, 194 and the S2's and S5's stations are in Leonding. The title is "Linz und Leonding" (`CITY_TITLE`; user: "that would be fair"); `CITY_NAME` stays "Linz", as it is taken off station names. The city is the union of both boundary relations (`steps/base.py`).
- In OSM, trams and trolleybuses have `network=OÖVV`, the S-Bahn and most buses `Oberösterreichischer Verkehrsverbund`, so the buses are chosen by `operator` (`fetch_osm.py`). Linz is relation 86708 (admin_level 6); Leonding is relation 86316 (admin_level 8).

**The user's expectation:** Linz has no dominant hubs, so labels should find room more easily than in Graz or Salzburg. Claude's thought, unchecked: the trams may share long stretches (Landstraße, Nibelungenbrücke), which is a question of line numbers along a stretch rather than of a crowded hub.

**Trams and trolleybuses together, for the first time** (2026-12-22): Salzburg drew its O-Bus as trams. Here the trolleybuses (`OBUS_LINES`) go through the tram code as a second kind, as the Badner Bahn does in Vienna: their own colour and outline (`tram_colors()`), routed on their own layers (`OBUS_LAYERS`, a second `Tracks`), sharing a path only with their own kind and moved beside the trams where they run along one (45 and 46, 245 m near the Hauptbahnhof), their own line numbers along the lines and at the ends, their own row in the legend. The trams are extracted by `extract_osm_routes.py ... tram` (routed stop to stop along the relation's tracks). **Colours:** trams red as in Vienna; trolleybuses **amber** `#e8a317` (user, 2026-12-22: "I am fine with the color choice", after amber and brown side by side). Green was ruled out: red beside green is the pair colour-blind readers confuse, and S4 is lime. Text in a light colour is darkened (`on_white()`), numbers on an amber box are black (`ink_on()`).

**The tram and O-Bus map** `s-tram-obus-linz-a2` (2026-12-22): A2 portrait, cropped to the lines (`crop`), which gains only 11%: S5 and S1 leave at the city's western and eastern edges, so the lines span almost its full width. On paper: names 4.2 pt, lines 0.48 mm, 1:33,000 (Graz's A2: 5.6 pt, 0.64 mm, 1:25,000). Kept so (user: "we reevaluate after the bus map").

## Data

All from OSM, in `assets/osm/linz-2026-12-22/`. **The user downloads the layers with curl** (`fetch_osm.py DIR --curl` prints the commands; give DIR as a full path, so that they work from any folder: the first command, run from the repo's root, saved nothing). On 2026-12-22, Overpass answered with 504s and 502s, overpass.private.coffee with an error page under HTTP 200, and maps.vk.com once with railways from July: `work/fetch-linz.sh` (made from `fetch_osm.py --curl`) works in rounds over private.coffee and maps.vk.com (overpass-api.de taken out by the user), tries each missing layer once per round, and keeps a file only if it has elements, no error remark and data at most two days old. S2's relation runs out of order near Wels: `extract_sbahn.py` takes only member ways in a box around Linz (`NEAR`).

```sh
python3 -I scripts/fetch_osm.py $PWD/assets/osm/linz-2026-12-22 --curl     # what's there, and the curl commands for the rest
python3 -I scripts/extract_sbahn.py assets/osm/linz-2026-12-22 work/lines
python3 -I scripts/extract_osm_routes.py assets/osm/linz-2026-12-22 work/lines tram 1 2 3 4 50
python3 -I scripts/extract_osm_routes.py assets/osm/linz-2026-12-22 work/lines obus
python3 -I scripts/build_map.py s-linz-a4 assets/osm/linz-2026-12-22   # output/s-linz-a4.svg
inkscape output/s-linz-a4.svg --export-type=pdf --export-text-to-path --export-filename=output/s-linz-a4.pdf
python3 -I scripts/build_map.py s-tram-obus-linz-a2 assets/osm/linz-2026-12-22   # output/s-tram-obus-linz-a2.svg, 9 s
inkscape output/s-tram-obus-linz-a2.svg --export-type=pdf --export-text-to-path --export-filename=output/s-tram-obus-linz-a2.pdf
```
