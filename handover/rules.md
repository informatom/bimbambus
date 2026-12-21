# Rule register

Which rule holds where, as of 2026-12-20: `cities/wien/` at commit `7cddf81`, `cities/graz/` at `f1564e5` (see [../CLAUDE.md](../CLAUDE.md), Layout). The code's comments say who decided a rule and when, but not for which city; this list adds that. Paths are relative to a city folder; "both" means the code is in both copies.

**Scope:**
- **every map**: a design rule meant for any city; keep it.
- **probably generic**: a general mechanism, but its number was set by looking at one city; check it by eye on the first maps of a new city.
- **city**: a value or rule that belongs to one city; replace or remove it for a new one.
- **place**: names a place or a line; remove all for a new city, and collect the new city's own as the user decides them.

**Origin:** "user" means the user decided it, "Claude" that Claude chose it and the user accepted it or hasn't looked at it yet; the date is when. Details and reasons are in the city's `CLAUDE.md`.

**Keep it up to date:** when a rule is added or changed, add or change its line here, with its scope. A rule found on one city's map is "city" until the user decides that it holds for another.

## Rules for every map

| Rule | Origin | Where |
|---|---|---|
| Geographic, not schematic: lines follow their real routes on a quiet background (water, woods, parks, main roads, district boundaries and numbers; nothing else) | user, 2026-12-01 and 2026-12-16 | both |
| One stroke per route: both directions averaged where close, drawn separately where they take other streets | user | both, `tram_route()` in `transit/trams.py` |
| Lines on the same track share one path (`follow()`); lines of the same colour then look like one | user | both |
| Every tram end is a closed turning loop, along OSM's tracks in the direction of travel | user, 2026-12-02 (Vienna's trams run one way only); all 18 Graz loops followed OSM's tracks too | both, `turning_loop()` |
| Tunnels lighter; at crossings, OSM's bridges, tunnels and levels decide which line is on top, and the user is asked where OSM says nothing | user, 2026-12-13 ("if you have questions on crossing-levels, ask!") | both |
| Names: never closer to another stop than to their own; a pale outline keeps them readable over lines; labels may cross lines if easy to read | user, 2026-12-01 and later | both, `place_label()`, `place_together()` |
| Line numbers along the lines next to every junction where someone could take a wrong turn (rule B), not where a line only ends, in the line's colour, two spaces apart, never upside down, never on other numbers ("fit in what fits") | user, 2026-12-13 to 12-16 | both, `tram_names` in `transit/steps/names.py` |
| A triangle (▶ ◀) beside the number of a line that runs one way on a stretch | user, 2026-12-13 | both |
| Never repeat a name another line already shows nearby (`SAME_STATION`) | user, 2026-12-02 | both |
| Capitals for U-Bahn and S-Bahn names, normal text for trams and buses (posters) | user (U-Bahn), Claude (S-Bahn), 2026-12-03 | both |
| Page cropped to the lines and stops; legend made of small pieces of the map; scale bar; credits with every data licence | user, 2026-12-14 to 12-16 | both, `transit/page.py` |
| Each map states its data date ("Datenstand") | user, 2026-12-14 | both (`LEGEND_STAND`, typed by hand) |
| Font Ubuntu Sans | user, 2026-12-13 | both |
| Shared stations: one marker, stretched to reach every line's stop | user | both |
| On a map without U-Bahn, stations where S-Bahn lines end are large, like U-Bahn ends | user, 2026-12-19 (Graz Hauptbahnhof) | both, `transit/steps/metro.py` (about line 163) |

## Thresholds (probably generic)

About 80 numbers in `transit/settings.py`, all set by looking at Vienna's maps; the Graz maps were made with them unchanged, except where noted. Sizes in px are at the A3 scale (130 px per km) and are scaled per map (`PER_MAP`, `POSTERS`).

| Group | Settings | Tuned on | Graz differs |
|---|---|---|---|
| Lines and smoothing | `STEP`, `SMOOTH`, `TUNNEL_MATCH`, `MIN_RUN`, `TRAM_TUNNEL_MATCH` | Vienna (U-Bahn, then trams) | no |
| Lines that run together | `SHARED_DIST`, `SHARED_MIN`, `SHARED_FADE`, `PARALLEL_GAP`, `TRAM_APART`, `TRAM_SHARED_MIN`, `TRAM_BRANCH_MIN`, `BUS_BRANCH_GAP`, `TRAM_BESIDE_MIN`, `BUS_BESIDE_MIN` | Vienna | no |
| S-Bahn | `S_APART`, `S_OUTSIDE_MIN`, `S_SHARED`, `S_SHARED_MIN`, `S_SHARED_BLUE`, `S_BLUE_BRIDGE`, `S_BLUE_FADE`, `S_SAME`, `CLOSED_MIN`, `RAPID_CHECK` | Vienna (the blue ones for Vienna's blue lines) | no |
| Turning loops | `LOOP_CLOSE`, `LOOP_SIDE`, `LOOP_MAX`, `LOOP_STEP`, `LOOP_SMOOTH` | Vienna (59 loops) | no (all 18 Graz loops followed OSM) |
| Own tracks (colour poster only) | `OWN_*`, `SPREAD_*`, `OWN_PALETTE` | Vienna | not used |
| Labels and names | `LABEL_GAPS`, `OTHER_CLEAR`, `OTHER_COST`, `NAME_GAPS`, `NAME_CLEAR`, `NAME_CLOSER`, `NAME_WRONG_STOP`, `NAME_SPACE`, `NAME_CLUSTER`, `NAME_KEEP`, `NAME_ROUNDS`, `NAME_SEEDS`, `TRAM_NAME_LINES`, `SAME_STATION`, `ROW_NUMBERS` | Vienna | no |
| Buses | `BUS_STOP_MERGE`, `BUS_BADGE_GAPS`, `BUS_HUB`, `BUS_OUTSIDE` | Vienna | no |
| Line numbers | `HINT_NEAR`, `HINT_END`, `HINT_TURN`, `HINT_ON_NUMBERS`, `HINT_BEND`, `HINT_ONE_WAY`, `HINT_MIN_RUN`, `HINT_BUS_CROSSINGS` | Vienna | **`HINT_TOGETHER`**: 2.5 px in Graz (a setting), 1.5 px in Vienna (written into `transit/steps/names.py` line 128). With 2.5, Vienna lost line numbers it needed (Schottentor) |
| Districts | `DISTRICT_*` | Vienna | no |
| Sizes and colours of the drawing | `LINE_W`, `CASING_W`, `TRAM_*` sizes, `BUS_*` sizes, `EXIT_SIZE`, `DASH`, `BB_DASH`, `BASE`, `OUTSIDE`, `GREEN`, `WATER`, `ROADS`, `DISTRICT_COLOR`, `CLOSED_*` | Vienna (A3 as the reference) | no |
| Paper | `POSTERS`, `Spec.legend_scale`, `Spec.paper_down` | each map | Graz: A2 and A1 portrait, legend at 80 % on A4, the extra height below the city |

## City values

| Value | Vienna | Graz | Where |
|---|---|---|---|
| City settings (`CITY_SETTINGS`): `CITY_NAME`, `LINES_DIR`, `BUS_DIR`, `BUS_NAME`, `S_LINES`, `S_COLOR`, `S_STRIPED`, `LEGEND_STAND`, `DISTRICT_NUMBERS`, `TRAM_COLOR`, `TRAM_CASING`, `TRAM_COLOR_WORD`, `LEGEND_TRAM_NUMBERS`, `OSM_ONLY`, `BUS_EXIT` (the place rules among them are listed below) | defaults at the top of `settings.py` | `CITIES["graz"]` | both (Graz's copy has more of them in the list) |
| Colours: U-Bahn lines and their outlines (`CASING`), S-Bahn (`S_BLUE`, `S_PINK`, `S_GREEN`), Badner Bahn (`BB_COLOR`, `BB_CASING`), buses (`BUS_COLOR`) | Wiener Linien's, OSM's; bus blue Claude's | S-Bahn Steiermark's (in `S_COLOR`); bus blue as in Vienna (user) | `settings.py` |
| Projection `EPSG:31256` (Austria, central meridian 16°20′ E) | right | good enough (15°26′ E) | `TO_M` in `settings.py`; less accurate further west, wrong outside Austria |
| Abbreviations "str.", "g.", "pl.", "bf." | user | the same (German names) | `transit/labels.py` |
| Map types (`MAPS`), U-Bahn lines and their drawing order (`Spec.metro`) | `U1,U3,U2,U4,U6` (user) | no U-Bahn (`metro=()`) | `build_map.py` |
| Data source and extraction | GTFS: `extract_line.py`, `REF_DATE` 2027-01-12, `route_type`, `Ersatzverkehr` left out, " U" taken off stop names, bus names "13A"; S-Bahn: `extract_sbahn.py` | OSM: `extract_sbahn.py`, `extract_osm_routes.py` (trams, buses routed along their relations' ways) | `scripts/` |
| OSM layers and filters | `fetch_osm.py` (`CITIES` there: area, S-Bahn network) | the same, `--city graz`, plus `tram_routes`, `bus_routes` | `fetch_osm.py` |
| Lines drawn (`FINAL_TRAMS`) | the 29 tram lines and BB | not used (all lines in `work/lines-graz/`) | `settings.py` |

## Place rules

| Rule | City | Origin | Where |
|---|---|---|---|
| `BESIDE`: U2 and U4 side by side at Karlsplatz | Vienna | user, 2026-12-01 | `settings.py` |
| `ON_TOP`: U1 over U2 at Praterstern | Vienna | user | `settings.py` |
| `LABEL_LEFT`: Museumsquartier, Burggasse-Stadthalle (A3) | Vienna | user | `settings.py` |
| `POSTER_LEFT_SIDE`: Karlsplatz; `POSTER_LABEL_AT`: Gersthof; `POSTER_BREAKS`: Museums-/quartier | Vienna | user, 2026-12-02/03 | `settings.py` |
| `CUT`, `CUT_LABEL`: Badner Bahn to Schönbrunner Allee, "BB nach Baden"; `STOP_ALIAS`: Oper is Oper/Karlsplatz; and in `transit/osm.py` (about line 78) the stop name "Oper" written into the code | Vienna | user, 2026-12-02 | `settings.py`, `transit/osm.py` |
| `LOOP_TUNNEL`: 37–42 turn in the tunnel at Schottentor | Vienna | user | `settings.py` |
| `NUMBERS_LEFT`: Schottentor's end labels per level, per paper | Vienna | user, 2026-12-14 | `settings.py` |
| `TRAM_CROSSING`: 1 over the Stammstrecke, S45 over 2, S1 over 25/26/27 | Vienna | user, 2026-12-13/15 | `settings.py` |
| `BUS_CROSSING`: 7 bus/S-Bahn crossings | Vienna | user, 2026-12-13 | `settings.py` |
| `BUS_EXIT`: 26A, 70A, 71A cut at the city limits | Vienna | Claude, 2026-12-12 | `settings.py` |
| `BUS_EXIT`: 32, 48, 48S, 53, 58, 78, 80 (72 not cut) | Graz | user, 2026-12-20 | `CITIES["graz"]` |
| `S_FOLLOW`, `S_EASE`, `STAMM_LINES`: S60 and S80 on the Stammstrecke and each other, S60's curve at Hauptbahnhof | Vienna | user, 2026-12-02 | `settings.py` (empty for Graz) |
| `RAPID_SAME`: Wien Mitte, Wien Hauptbahnhof use the U-Bahn's names; `RAPID_LABEL_AT`: "Südtiroler Pl. - Hbf." below | Vienna | user | `settings.py` (empty for Graz) |
| The Stammstrecke closure (yellow and black) | Vienna | user, 2026-12-02; remove when it reopens | `extract_sbahn.py`, drawing in `transit/steps/rapid.py` |
| `MAIN`: line 6's relation pair (to Schulzentrum St. Peter), line 48's weekday route | Graz | user, 2026-12-19/20 | `extract_osm_routes.py` |
| `SHORTENED`: line 1 ends at Hilmteich/Botanischer Garten | Graz | user, 2026-12-19 | `extract_osm_routes.py` |
| "/tim" taken off stop names | Graz | Claude, 2026-12-19 | `extract_osm_routes.py` |
| `DISTRICT_NUMBERS`: Graz's 17 districts by name (OSM has no ref) | Graz | Claude, 2026-12-19 | `CITIES["graz"]` |

## Vienna written into the code

Not settings, but Vienna all the same; a new city copied from Vienna's folder has to look at each.

| What | Where (both copies) |
|---|---|
| The Badner Bahn (`"BB"`): its own colour, stripes with trams, its stops as dots, its exit, its legend rows; 37 places | `transit/steps/rapid.py` (10), `trams.py` (9), `names.py` (5), `page.py` (5), `metro.py` (3), `base.py` (1), `settings.py` (3), `extract_line.py` (1) |
| Legend texts with Vienna's names: "Karlsplatz"/"Karlspl." and "Hütteldorf" as name samples, "S45 Handelskai – Hütteldorf", "S-Bahn-Stammstrecke", "Badner Bahn (BB)", "Badner Bahn und Straßenbahn" | `transit/page.py`, `transit/steps/page.py` |
| Map titles from the modes ("U-Bahn, Straßenbahn und Badner Bahn") | `transit/steps/page.py` |
| Graz's names as legend samples on maps without U-Bahn: "Hauptbahnhof" (both copies, from the Graz S-Bahn map), "Jakominiplatz" (Graz's copy) | `transit/page.py` |
| `HINT_TOGETHER` as the number 1.5 | Vienna's `transit/steps/names.py` line 128 |

## Rules only in Graz's copy

Found on the Graz maps (2026-12-19/20). With them, Vienna's maps got worse (user, 2026-12-20), so Vienna's copy doesn't have them. All are "city" for Graz until the user decides otherwise for another city.

| Rule | Origin | Where (Graz's copy) |
|---|---|---|
| A station's badges as one row, centred on the name, which moves as a whole | user, 2026-12-19 (Hauptbahnhof) | `transit/steps/metro.py` (about line 214) |
| Badge rows never split: if no position is free, the row goes where it covers least | 2026-12-20 (bus map) | `transit/steps/metro.py` (about line 260) |
| Names split after "/" first, then at a hyphen, then at a space | user, 2026-12-19 ("Smart City/") | `transit/labels.py` (about line 35) |
| Exits close together share a label only within one kind (bus with bus) | user, 2026-12-20 | `transit/steps/metro.py` (about line 307) |
| Line numbers may only touch names, as other numbers (`HINT_ON_NUMBERS` also for names) | user, 2026-12-20 ("1 6 16" through HAUPTBAHNHOF) | `transit/steps/names.py` (about line 234) |
| Lines up to 2.5 px apart count as one for line numbers (`HINT_TOGETHER`) | user, 2026-12-20 (Köflacher Gasse) | `settings.py` |
| Buses drawn again over tram tunnels | user, 2026-12-20 (52, 52Z) | `buses_over()` in `transit/steps/trams.py` |
| A bus way that shares a point with the railway is a level crossing, S-Bahn on top; buses from OSM bring their bridges and tunnels | user, 2026-12-20 | `bus_s_top()` in `transit/trams.py` (about line 405), `transit/steps/buses.py` |
| On a map without U-Bahn, tram ends with a name are hubs for bus ends nearby | user, 2026-12-20 (Jakominiplatz) | `transit/steps/names.py` (about line 413) |
| A taller page grows down, not up (`paper_down`) | user, 2026-12-20 ("push Graz upwards") | `crop_page()` in `transit/page.py`, `Spec` |
| Bus routes stop to stop along the relation's own ways, one-way streets respected; directions from plain relation pairs | Claude and user, 2026-12-20 | `extract_osm_routes.py` |
| The legend without U-Bahn with trams in a second column | 2026-12-19 | `full_legend()` in `transit/page.py` |

The shared-ends rule (commit `19c9c41`: line numbers where lines end together but leave on several tracks, `shared_end()` in `transit/steps/names.py`) is in Vienna's copy since 2026-12-20 (user: right at the bus hubs; scope "every map" in Vienna, not in Graz's copy).

## Rules only in Salzburg's copy

`cities/salzburg/` started on 2026-12-21 as a copy of Graz's, so it has Graz's rules above; the place rules of Vienna and Graz were emptied. All "city" for Salzburg until the user decides otherwise.

| Rule | Origin | Where (Salzburg's copy) |
|---|---|---|
| A station outside the limits that's drawn anyway: Salzburg Süd, 101 m outside (`S_OUTSIDE`; place) | user, 2026-12-21 | `CITIES["salzburg"]`, `load_sbahn()` in `transit/osm.py` |
| Its name keeps the city's name in front (`FULL_NAMES`; place) | Claude, 2026-12-21 | `CITIES["salzburg"]`, `transit/steps/metro.py` |
| Trolley buses are drawn like trams, but may turn at street corners (`LOOP_TURN` 120° instead of 70°); a turning loop with a detour of over 500 m is a simple turn at the stop (`LOOP_DETOUR`) | user (like trams) and Claude, 2026-12-21 | `transit/trams.py` |
| At level crossings, the S-Bahn is on top (`LEVEL_S_TOP`) | user, 2026-12-21 | `transit/steps/trams.py` |
| A tram line that goes far outside is cut at the limits, with its destination (`TRAM_EXIT`; 5 to Grödig; place) | Claude, 2026-12-21 | `CITIES["salzburg"]`, `transit/steps/trams.py` |
| Line numbers with no room on their stretch become a horizontal label beside it, with intervals ("1–4 6"; never over a missing number) | user, 2026-12-21 | `segment_labels()` in `transit/steps/names.py`, `with_ranges()` |
| An arrow right behind a number is only for that line; with a space, for all of them (`HINT_ARROW_GAP`) | user, 2026-12-21 | `transit/steps/names.py`, `transit/page.py` |
| The most crowded places as enlarged cut-outs above the legend (`Spec.insets`), if the page has an empty corner; the labels above only on them there | user, 2026-12-21 | `scripts/build_map.py`, `transit/page.py` |
| A stop's name forced south of its stop (`Spec.names_below`; Ferdinand-Hanusch-Platz on the cut-out and on the bus map; place) | user, 2026-12-21 | `scripts/build_map.py` |
| A label beside its stretch forced to the right of it (`HINT_LABEL_RIGHT`; "17 21 22 23 27" at Ferdinand-Hanusch-Platz; place) | user, 2026-12-21 | `CITIES["salzburg"]`, `segment_labels()` |
| Stops that OSM lists after a line's terminus go back in their place on the route (bus 11) | user (found it), 2026-12-21 | `in_order()` in `extract_osm_routes.py` |
| On the bus map, the legend's columns only as wide as their longest text, so that the map gets larger | user, 2026-12-21 | `full_legend()` in `transit/page.py` (`tight`) |
| Bus lines that are almost only outside the city are left out (35, 37; place) | Claude, confirmed by the user, 2026-12-21 | `scripts/build_map.py` |
| S3's relation pair to Saalfelden (`MAIN`; place) | user, 2026-12-21 | `extract_sbahn.py` |
| The legend at the bottom left, where the lines leave room there (`Spec.legend_low`) | user, 2026-12-21 | `crop_page()`, `legend_top()` in `transit/page.py` |
| The S-Bahn map on A4 portrait, the page in the paper's shape without a poster's rules (`Spec.paper`) | user, 2026-12-21 | `build_map.py`, `transit/steps/base.py` |
| The legend's stripes in the colours of two lines that really share track | user (the wrong colours), 2026-12-21 | `transit/steps/page.py` |
| The credit line never wider than the page | Claude, 2026-12-21 | `finish()` in `transit/steps/base.py` |

## Leftovers of the other city

Harmless, but they can go once the user agrees (each a commit of one city):
- **Vienna's copy:** `CITIES["graz"]`, the map type `s-graz-a4` in `MAPS` (its data isn't there), `--city graz` in `fetch_osm.py`, the branch for maps without U-Bahn in `full_legend()` (with "Hauptbahnhof" as a sample).
- **Graz's copy:** Vienna's map types in `MAPS`, all of Vienna's place rules (above), `FINAL_TRAMS`, the Badner Bahn code, the own-track code (colour poster), `extract_line.py` (GTFS), `check_subway_shapes.py`, and the tools `excerpt.py`, `tools/own/`, `legend_try.py`, `bus_cross_probe.py`, `sbahn_probe.py`.
