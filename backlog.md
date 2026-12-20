# Backlog

Open items for the transit maps of Vienna and Graz, as of 2026-12-20. Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Start here: handover from the session of 2026-12-20

The session ended because the Graz rules broke Vienna's maps (user: "this session cannot be used any more"). Read this section first. The strategy is decided (below); start only when the user says so, one step at a time.

**What went wrong**
- One code base for both cities: rules found while building the Graz maps (badge rows never split, names split after "/", exits grouped by kind, `HINT_TOGETHER` 2.5, line numbers may only touch names and markers, buses drawn over tram tunnels) also changed Vienna's maps. Rebuilt and checked with the user place by place, Vienna's maps got worse (user: "basically any change was a change for the worse", "the new rules are unusable for vienna").
- **The user had offered a copy of the code per city** when Graz started; Claude argued for one code base (because `../osm-graz`, a copy, had drifted) and the user agreed. A copy would have prevented all of this.
- **The tests didn't catch it**: the step tests only build the quick maps (`ubahn`, `trams-a3`, `s-graz-a4`, `s-tram-graz-a2`), which have no line numbers, buses or poster badges, and Claude had updated their fingerprints to the new output after the Graz maps. Passing tests said nothing about Vienna's posters (user: the unit tests "are useless").
- Claude rebuilt without asking, more than once, and gave too low times (user: builds take up to 15 minutes). Now in CLAUDE.md: rebuild (also the tests) only when the user allows it.

**Decided (user, 2026-12-20): a copy per city.** "Go back with vienna to the approved state. Fork graz code and reapply the changes for graz."
1. **Vienna:** the code in this project goes back to the approved state: commit `7cddf81` (the last before any Graz rule; its fingerprints match the approved maps in `output/`). Discard the uncommitted city-settings attempt. Commits after it that Vienna keeps, to be checked one by one with the user: the docs and site commits are fine; the shared-ends rule (`19c9c41`) was approved for Vienna but isn't on any approved map, so ask before taking it over (and only with a rebuild the user allows). Keep the Graz maps, data and docs in this project's `output/`, `assets/` and `docs/` until the fork exists.
2. **Graz:** a fork of the code (a new folder, name and place to be decided with the user; not `../osm-graz`, which stays read only), started from `7cddf81` (which already has the city settings and the S-Bahn map on A4 from `f800edb`, and builds Vienna's approved maps), in which the Graz commits are applied again: `bde2e58` (S-Bahn and trams on A2, badge rows, names split after "/"), `ca0e277` (buses on A1, `extract_osm_routes.py`, the `bus_routes` layer and the general rules from the Graz maps); then its own copy of the Graz maps, data (`assets/osm/graz-2026-12-19`, `work/lines-graz`) and the site's Graz downloads. Check that the fork builds the three approved Graz maps exactly (their fingerprints are in `tests/data/steps-s-*graz*.json`).
3. **Tests in both:** each project's slow maps become a test that has to pass before code is committed (a full build, only when the user allows), and the quick test maps should cover line numbers, buses and badges.
4. Not worth it (user): switching to another language for speed.

**Uncommitted state (git status on 2026-12-20)**
- `scripts/transit/settings.py`, `labels.py`, `steps/metro.py`, `steps/names.py`, `steps/trams.py`, `tests/test_helpers.py`: **the city-settings attempt**, not tested, not built. New settings in `CITY_SETTINGS`, off for Vienna, on for Graz: `BADGE_ROWS`, `SPLIT_SLASH_FIRST`, `EXITS_BY_KIND`, `HINT_ON_NAMES`, `BUSES_OVER_TUNNELS`, `HINT_TOGETHER` (Vienna 1.5, Graz 2.5); `HINT_SHARED_ENDS` off in both (so that both cities' approved maps stay). To be discarded, as Vienna goes back to `7cddf81` (`git checkout` those files).
- `output/s-tram-bus-graz-a1.svg`: rebuilt with the shared-ends rule on; **not checked by the user**. The approved one is in git (`git checkout output/s-tram-bus-graz-a1.svg` puts it back).
- Committed on 2026-12-20 (with this handover): `CLAUDE.md`, `backlog.md` and `docs/media/schottentor-nummern.png` (the picture for the site section "Der Teufel steckt im Detail", from a rebuilt A0 poster that was discarded).
- `output/` for Vienna: the approved maps from git (put back on 2026-12-20); their PDFs and the site's downloads match them.

**Decided with the user on 2026-12-20 (keep)**
- **The shared-ends rule is right** (commit `19c9c41`, `shared_end()` in `names.py`): where lines end together but leave on several tracks, each track gets its line numbers near that end (user: "lines from Schottentor take either of several tracks"; checked at Schottentor and at the bus hubs Liesing, Kagran, Heiligenstadt, Reumannplatz: "yes, the rule is right"). Tiny loops keep their numbers (Praterstern's two "5"s stay). Not yet on any approved map.
- At Hütteldorf the badge row on tram 49 "stays" (user) – but that was with the Graz rules; with Vienna's old way the badges are split as on the approved map.
- Line numbers may lie on stop dots (user, for "37 38" before Alserbachstr.) – only relevant where `HINT_ON_NAMES` is on. The questions on "1 71 D" at Schottentor and "◀1" at Karlsplatz (numbers on a name or a station marker) were never answered.
- When checking a rebuild, show only changes of 10 px or more (user).

**maps.mittenin.at (saved as versions, publishing is the user's)**
- New on 2026-12-20: site title "Öffi-Karten" / "Transit maps" (was "… Wien"), descriptions name Vienna and Graz; page `graz.md` with the three Graz PDFs (menu and a call-to-action on the start page); page `stadt.md` ("Was macht eine Stadt besonders?"); a section "Der Teufel steckt im Detail" on "Was schwierig war".
- **Wrong now:** that section ends with "Jetzt stehen sie mit Grund dort" and shows `schottentor-nummern.png`, but the downloadable A0 poster doesn't have the shared-ends rule yet. Change the last sentence (the numbers come with the next rebuild) or hold the section back until Vienna is rebuilt; ask the user.
- `stadt.md` says Graz's tram map has "line numbers along the lines" and lists the Graz rules under "Was Graz Wien gelehrt hat" (level crossings, badges together, buses over tram tunnels, numbers not on names): **after this session that section is wrong** – those rules made Vienna worse. Rewrite it with the user.

## Graz maps (user, 2026-12-19)

Built with this code and Graz's settings (`CITIES` in `settings.py`, see CLAUDE.md, Graz). The sibling project `../osm-graz` (trams only, OSM only, own tracks and stripes, last worked on 2026-12-05) is read, never written.
- **Done:** S-Bahn alone on A4 (`s-graz-a4`, user: "done from my visual checks", 2026-12-19).
- **Done:** S-Bahn + trams on A2 portrait (`s-tram-graz-a2`, 2026-12-19): green, with line numbers, from OSM (see CLAUDE.md, Graz).
- **Done:** S-Bahn + trams + buses on A1 portrait (`s-tram-bus-graz-a1`, 2026-12-20): 39 city bus lines from OSM, blue.
- **Done (2026-12-20):** Graz on maps.mittenin.at (page `graz.md` with the three PDFs, linked from the menu and the start page) and the page "Was macht eine Stadt besonders?" (`stadt.md`). The site is now called "Öffi-Karten". "Was schwierig war" has a new section "Der Teufel steckt im Detail" (Schottentor's line numbers).
- **Vienna's maps after the Graz rules** (2026-12-20, rejected for now): all four were rebuilt with the Graz rules and checked with the user place by place. The new rule for lines that end together but leave on several tracks was right (Schottentor's "37 38 40 41 42", the bus hubs), but most other changes made the maps worse (user: "basically any change was a change for the worse so far"): Hütteldorf's badge row on tram 49 (row never split), "37 38" before Alserbachstr., "1 71 D" at Schottentor and "◀1" at Karlsplatz gone (numbers may only touch names and station markers), names touching numbers. **The approved maps from git were put back into `output/`**; their PDFs and the site are unchanged. See "Start here" above for the state of the code and what to decide first.

- **Line E1 in Graz** (user, 2026-12-20: Hilmteich – Mariatrost, where line 1 ends now; see CLAUDE.md, `SHORTENED`): not drawn. Overpass found no bus route relation with a ref starting with "E" in Graz (several tries, 2026-12-20); either OSM has none or the server kept failing. Check on openstreetmap.org whether it exists; if it does, add it to the `buses` pattern in `fetch_osm.py` and to `BUS_NAME`, fetch `bus_routes` again (4.3 MB) and rebuild `s-tram-bus-graz-a1`.

## Builds slow again (user, 2026-12-20)

Rebuilding is as slow as before the speed-up of 2026-12-16, the user says: up to 15 minutes. Cause unknown. Measured by the build itself on 2026-12-20: A3 43 s, red A1 77 s, colour A1 107 s (1.5 min after the speed-up), A0 241 s (3.5 min after the speed-up), Graz bus A1 43 s, tests 37 s. The four Vienna maps in a row took about 8 minutes. Find out where the time goes: profile as on 2026-12-16 (CLAUDE.md, Speed), compare with the step times then, and check what the Graz rules added (badge rows, `buses_over()`, line numbers with stop dots, `shared_end()`), and whether several builds or the qed site ran at the same time.

## Future

- **When the Stammstrecke reopens** (in about a year, says the user on 2026-12-13), remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.
