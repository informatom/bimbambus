# Backlog

Open items for every city, and the rest of the move, as of 2026-12-20. Each city's own items are in its folder: [cities/wien/backlog.md](cities/wien/backlog.md), [cities/graz/backlog.md](cities/graz/backlog.md). Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Start here: the move into one folder per city

Decided with the user on 2026-12-20 (see CLAUDE.md, Layout); one step at a time, each only when the user says so.
- **Done:** step 1, `cities/wien/` from `7cddf81` and `cities/graz/` from `f1564e5`, checked identical (commit `cade714`; then moved under `cities/` at the user's request); step 2, the files git doesn't track moved into the city folders (`446e09e`); step 3, each folder holds only its own city's maps, data and fingerprints (`5ff93ed`); step 4, CLAUDE.md and the backlog split, `handover/` started, README rewritten.
- **Step 4b: the rule register** in `handover/` (user): the code doesn't show where a rule holds; its comments say who decided a rule and when, not for which city. List each rule once: scope (generic / probably generic, tuned on Vienna or Graz / city / place), origin (city, date, user or Claude), place in the code. Found so far: city values in `CITIES`/`CITY_SETTINGS`; place exceptions spread through `settings.py` (`BESIDE`, `ON_TOP`, `LOOP_TUNNEL`, `NUMBERS_LEFT`, `TRAM_CROSSING`, `BUS_CROSSING`, `CUT`, `STOP_ALIAS`, `S_FOLLOW`, `RAPID_SAME`, `BUS_EXIT`, …); about 80 thresholds, all tuned on Vienna (`HINT_TOGETHER` showed it); Vienna written into the steps (`"BB"` in about 40 places, legend texts, the U-Bahn order in `Spec`, `EPSG:31256`, Austria east only); rules inside the logic with no setting (bus crossings, capitals for U-Bahn and S-Bahn, large S-Bahn ends without U-Bahn). The register also says which of each copy's leftovers of the other city can go (`MAPS` and `CITIES` entries, Vienna-only tools in `cities/graz/`). Splitting each `settings.py` into these sections can come later.
- **Step 5: the gate run** (only when the user allows it): in each city folder the quick tests, then the slow maps (`python3 -I tests/steps.py check MAP`); all have to pass **with the fingerprints unchanged**, which proves that both approved states came across. Time Vienna's run as a whole, as the user experiences it (see cities/wien/backlog.md, slow builds). Expect about 8 minutes for Vienna, maybe more, and about a minute for Graz.
- **Step 6: maps.mittenin.at:** its `CLAUDE.md` names this project's old paths (`output/`, `docs/`, `scripts/tools/crop.py`, `scripts/tools/qed_mcp.py`); point them to `cities/<city>/…`. Its downloads stay as they are (the same PDFs).
- **`docs/`:** delete the drafts `docs/ki.mittenin.at/` and `docs/maps.mittenin.at/` (user; git keeps them), and rewrite `docs/README.md` (out of date: the drafts moved to the sites on 2026-12-16, its "Not decided yet" items are settled), so that `docs/` holds the pictures and `todo/`.
- **Names of the folder and repos** (user): `osm-wien` (folder and Gitea) and `vienna-transit-maps` (GitHub) no longer fit. Rename, in a way that survives Claude's memory: everything Claude needs is in the project's files, not in its auto-memory, whose folder is tied to the project's path; also the paths in maps.mittenin.at's `CLAUDE.md`.
- **Delete `../osm-graz`** (user) once it isn't needed any more.

## Tests in each city folder (user, 2026-12-20)

Quick tests after every change, extended with small test maps that have line numbers, buses and badges (until now the quick maps had none of these, which is why the Graz rules got through); the slow maps (Vienna: A3 and the three posters; Graz: mainly the bus map on A1) as a gate before every commit that touches code, each run only when the user allows it. Commits of docs only need neither.

## Every city

- **The map's own date on the legend** (user): besides "Datenstand", the date the map was made. In each city's copy separately.

## maps.mittenin.at (Claude writes, saves versions; publishing is the user's)

- **Publish together:** the new page "Die beste Lösung ausrechnen?" (`loesung.md`, saved 2026-12-20) says each city has its own copy of the code; `stadt.md` still says "nur noch ein Programm für beide Städte". Publish them together, once `stadt.md` is rewritten.
- **"Der Teufel steckt im Detail"** (on "Was schwierig war"; user): don't hold it back; rewrite it and make it bigger (user: "I learned how big the devil is"). The shared-ends rule was found and is right at Schottentor, but it isn't on the poster: it came with the Graz rules, which made Vienna worse, and that led to one copy of the code per city. Pictures: `docs/todo/`. Its last sentence, "Jetzt stehen sie mit Grund dort", and the picture `schottentor-nummern.png` show a poster that can't be downloaded.
- **`stadt.md`** (user): "Was Graz Wien gelehrt hat" becomes "Was Graz Wien nicht lehren konnte": each Graz rule with one sentence on why it fits Graz's few big hubs and not Vienna's grid. The devil section tells the story, `stadt.md` the reason. Its start ("Das Programm ist dasselbe geblieben") changes too.
- **The in-memory spatial index** (user): explain it for map lovers (the speed-up of 2026-12-16: asking shapely once with an index instead of hundreds of thousands of single questions; the same maps, about twice as fast).
- **A page about rules** (user), from the rule register: what kinds of rules a map like this has (for every map, for one city, for one place), with examples from Vienna and Graz. After the register; it may take over part of the `stadt.md` rewrite.
