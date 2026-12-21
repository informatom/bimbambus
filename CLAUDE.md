# BimBamBus: transit maps in the style of the Stuttgart map

Goal: find out whether maps of a city's public transport like the [Wikipedia map of the Stuttgart Stadtbahn](https://commons.wikimedia.org/wiki/File:Karte_der_Stadtbahn_Stuttgart_und_des_O-Bus_Esslingen.png) can be generated **programmatically**. The Stuttgart map was probably drawn by hand on top of an OpenStreetMap (OSM) background. These are **geographic** maps: lines follow their real routes on a real background; they aren't schematic. Vienna came first (from 2026-11), Graz second (2026-12-19/20), Salzburg third (started 2026-12-21).

This file holds what's true for every city. Each city has its own folder with its own `CLAUDE.md`, which says what's true there; Claude Code reads both when a session starts in a city folder. **Start a session in the folder of the city you work on.** For a new city, read [handover/](handover/) first.

## Name (user, 2026-12-20)

**BimBamBus** (folder, repos and site: `bimbambus`): "Bim" is the Austrian word for the tram, "bim-bam" is its bell, and the mascot is Bimbam (`docs/media/`). Until 2026-12-20 the folder and the Gitea repo were `osm-wien`, the GitHub repo `vienna-transit-maps`, and the site "Öffi-Karten"; older commits, notes and Claude's old memory folder use those names. The project's knowledge is in its files, not in Claude's auto-memory (whose folder follows the project's path), so the rename loses nothing. Claude Code's session transcripts follow the path too: those before the move are in `~/.claude/projects/-daten-DATA-svg-osm-wien/` (the Graz maps and the review of their rules on Vienna, night of 2026-12-19/20: `969eeb00-…`; the split and the rename: `74020bc1-…`). Read them only for details the files lack, and write what's found into the files.

## Layout (user, 2026-12-20)

- `cities/wien/`, `cities/graz/`, `cities/salzburg/` (started 2026-12-21, copied from Graz at `d51eac9`; S-Bahn, O-Bus and bus maps done the same day): **one complete copy per city**: code (`scripts/`, `tests/`), data (`assets/`), maps (`output/`), temporary files (`work/`, not in git), its own `CLAUDE.md` and `backlog.md`. Scripts run from inside the city folder. `cities/wien/` came from commit `7cddf81`, `cities/graz/` from `f1564e5`, the approved states of each city's maps.
- `handover/`: what the next city needs: a checklist, how Vienna and Graz differ, the lessons so far, and the rule register (which rules hold for every map, for one city, for one place).
- `docs/`: pictures for the site (`media/`); in `todo/`, pictures from the rebuilds of 2026-12-20 (Vienna with the Graz rules); four of them are on the site's "Der Teufel steckt im Detail" (rewritten 2026-12-20) as `media/teufel-*.png`, the rest wait for a use or deletion. The drafts of the sites' pages were deleted on 2026-12-20 (they're in the git history): the pages on the sites are the source. `docs/README.md` says what each picture is and where it's used. The mascot **Bimbam** (user, 2026-12-20; the project's name to be: bimbambus) is in `media/` too: `mascot.jpg` (the first version, kept for a T-shirt or so), `mascot2.jpg` (made from it with Google Gemini, Nano Banana) and `mascot2.png` (cut out from that, transparent and trimmed; at the top of the README and as `bimbam.png` at the top of the site's start page, beside the tag line "Bim, Bus und Bahn – so, wie sie wirklich fahren." / "Trams, trains and buses – the way they really run.", which is the page's heading: `hide_title`; a `hero` block darkens its picture and crops it). `favicon.png` (512 px) and `favicon.ico` (16–256 px, the site's tab icon, `icon` in its `site.toml`): Bimbam's face, cut from `mascot2.png`, with rounded corners.
- `README.md`: the front page, for GitHub visitors, in English. `LICENSE`: MIT, for the code.
- `backlog.md`: open items for every city, and the rest of the move.

**Why copies, not one code base:** until 2026-12-20 both cities shared one code base, with what makes a city different in `CITIES` in `settings.py`. Rules found on the Graz maps also changed Vienna's maps, and almost all of those changes made them worse (user: "the new rules are unusable for vienna"). The step tests didn't catch it, as they only built the quick maps. The user had offered a copy per city when Graz started; Claude had argued for one code base, because an earlier copy (`../osm-graz`) had drifted apart out of sight. Copies side by side in one repo, in one history, keep the drift visible. Branches were discussed and dropped in favour of folders; the city folders are under `cities/` (user), so the root stays small however many cities come.

## Rules across cities (user, 2026-12-20)

- **No code is shared between cities.** A change in one city's folder can never change another city's maps.
- **A change goes from one city to another only with the user's OK**, as a patch with its paths changed (such as `git diff -- cities/wien/scripts | git apply -p3 --directory=cities/graz`), and is checked against that city's own fingerprints.
- **One city per commit**, unless the user says otherwise.
- **The history is the diary:** new commits on top, never rewritten, never force-pushed.
- **A new city starts as a copy of the closest city's folder**, in one commit that names its source (city and commit). Closest by the city's shape (user): large cities are meshed (Vienna's rules: line numbers at every junction where someone could take a wrong turn); smaller ones have few hubs where many lines bundle (Graz: Jakominiplatz, Hauptbahnhof). More modes of transport help, as each is a sparser, nearly independent net. Also by the data source: GTFS (Vienna) or OSM only (Graz).

## Data (user, 2026-12-20)

- **Assets belong in git**, but whatever can be downloaded again can stay out of it, replaced by a link and instructions to make it again: Vienna's GTFS feed (262 MB; one file is over GitHub's 100 MB limit), the Stuttgart metadata, Wiener Linien's network plan. **"Again" means the same kind of data, not the same data** (user: "maps only represent a certain time in history"): a new download makes new maps and new fingerprints, which the user checks.
- **The OSM extracts stay in git** (user): they're small, and Overpass often refuses requests.
- **Every map says its date:** the legend's "Datenstand" (`LEGEND_STAND`). Below it, the map's own date, "Karte vom 20. 12. 2026" (`LEGEND_MADE` in each city's `settings.py`, since 2026-12-20): typed by hand, not the build day (user), so that a rebuild from the same data gives the same map. **Change it when a map changes**, before the rebuild.
- **Overpass: the user downloads, with curl commands from Claude** (user, 2026-12-21; see `handover/README.md`, step 3). Claude doesn't send Overpass request after request.
- Don't bulk-download map tiles from openstreetmap.org (its tile policy forbids this). Ask before large downloads, such as a full OSM extract of Austria, and say how big they are.

## Decisions (user)

- **Commit directly to `main`** ("everything on main"), even if default instructions say to create a branch first. Still only commit when the user asks. **"commit" means everything in the working tree** (user, 2026-12-20: "when I say commit, i mean commit!"): don't leave files out; say in the message what's untested.
- **Pushing is the user's** (user, 2026-12-20: "I am the one who has to push"). `origin` is the user's private Gitea (`Informatom/bimbambus`), `github` the public repository `informatom/bimbambus`. Claude never pushes.
- **Keep everything inside the project folder.** Don't put files in temp folders outside it, even if default instructions say to, and don't let scripts read from `../vienna` or system folders (`../osm-graz` was deleted on 2026-12-20). Claude's scratchpad is only for drafts that end up elsewhere.

## Sites

- **maps.mittenin.at** (built and live since 2026-12-16, https://maps.mittenin.at/): the maps' own website, a qed site in `/daten/DATA/rust/sites/maps.mittenin.at` (its `CLAUDE.md` says how to work on it: through its qed MCP server, German and English together, Stefan publishes). Its downloads are copies of the PDFs in `cities/<city>/output/`: **when a map or PDF changes, import the new file there too** (`cities/<city>/scripts/tools/qed_mcp.py SITE import_file '{"path": ..., "library": "assets"}'`, then `save_version`), so the site never offers an older map. **`import_file` doesn't replace a file**: it imports `NAME-2.pdf`, and `delete_file` refuses a file a page still uses. A new page: `create_page` (`parent` "", `title`, `slug`), then `create_translation` (`language` "en"), then `qed_mcp.py SITE put` for each (put needs an existing page). To keep the clean name (2026-12-20): import (gets `-2`), `edit` the pages (`pages/index.md`, `pages/index.en.md`: `file = "NAME.pdf"`) to the `-2` file, delete the old one (`delete_file` with `name` and `library`), import again (gets the clean name), edit the pages back, delete the `-2` file, `cmp` with `output/`. Its pictures are close-ups of the maps (in `docs/media/`, made with `cities/<city>/scripts/tools/crop.py`; the raw-data ones by a one-off script that drew OSM tracks and GTFS shapes in the A1 poster's frame). Claude may write there; ki.mittenin.at (`/daten/DATA/rust/sites/ki.mittenin.at`) only after asking; `/daten/DATA/rust/qed` never. Since 2026-12-20 the site is "BimBamBus" in both languages (user; that day first "Öffi-Karten" / "Transit maps", before that "Öffi-Karten Wien") and has Graz too: a page `graz.md` with the three Graz PDFs, second in the menu and linked from the start page (user: "linked prominently"), and `stadt.md` ("Was macht eine Stadt besonders?", the city settings in plain words). The pages there are the source; `docs/` keeps only the pictures.
- **Salzburg on the site** (2026-12-21; user: "exactly what I was thinking about, and the somewhat contradiction, that there was a lot of learnings, but the creation framework itself worked pretty well"): the page `salzburg.md`, a box on the start page beside Graz's, the section "Salzburg: viel gelernt, wenig umgebaut" on `stadt.md` (one day for three maps; of about 5,700 lines some 700 new or changed, some 400 dropped or replaced; the lessons are about reading a map, the drawing just worked), and "Mehr Nummern als Brücke" and "Der Bus, der heimlich zurückfuhr" on `schwierig.md`.
- The site's page "Wozu Tests?" (`tests.md`, 2026-12-20, user): why tests, what to test (the quick maps had no line numbers, buses or badges, so the Graz rules got through), and why a test map rather than the real map (speed, and it shows where); the real maps stay the gate. Keep it in step when the tests change.
- The site's page "Wie die Karten schneller wurden" (`schneller.md`, 2026-12-20, user: the in-memory spatial index, explained for map lovers): a name's box and the street index of a city map ("Gredlerstraße … F5"), boxes in boxes, lines cut into short pieces (names stay whole: "XV" in "Hütteldorfer Str."), the same maps faster (the times of 2026-12-16). Its picture is `docs/media/register-namen.png`. Linked from "Zu langsam" on "Was schwierig war".
- The site's page "Welche Regeln eine Karte hat" (`regeln.md`, 2026-12-20, user): the kinds of rules in the register (`handover/rules.md`, linked on GitHub) in plain words, how a rule comes about (57A at Burgring, a reader's find), the numbers set on one city (150 m, the six tram splits), rule or exception, rules moving between cities (links `stadt.md`). Pictures `docs/media/regel-burgring.png`, `regel-froedenplatz.png`. Keep it in step when the register's kinds change.
- The site's page "Die beste Lösung ausrechnen?" (`loesung.md`, 2026-12-20) explains why we don't use a solver for placing names (user: Graz didn't need one; things only went wrong when Graz's rules were forced on Vienna).

## Reference map

By Maximilian Dörrbecker (Chumwa), 2806 × 2713 px PNG; the style model for every city. Its Commons metadata is in `cities/wien/assets/reference/` (not in git; it can be downloaded again from the Commons page). Its Commons page confirms that the background uses OSM data, but doesn't say how the lines were drawn. The notes below come from looking at the image (version of 2024-11-05). Points marked (?) are guesses.

**Background**
- Muted, so the lines stand out: pale base, grey built-up areas, pale red industrial areas (?), pale green woods, blue-grey water, white roads and thin grey railway tracks.
- Thin purple administrative boundaries. District and area names are in pale purple italics, with wider letter spacing for the larger areas. There are no street names.

**Lines**
- Thick, smooth lines with a thin dark outline. They follow the real route, but fine detail is simplified.
- Colour shows the **line group** (such as Tallängslinien) or type of transport, **not the individual line**. Lines in the same group share one stroke.
- Where two groups share track, the stroke alternates between both colours along its length. They aren't drawn as parallel lines.
- Some sections have a lighter tint, including the city centre. These are probably tunnels (?).
- A yellow and black dashed section with a crossed circle near Rosensteinbrücke probably marks a closure (?).

**Stations and labels**
- Stops are small white dots with a black outline. Termini and some other important stations have larger dots and labels.
- Station names are black with a pale outline. They're horizontal almost everywhere; a few are diagonal where space is tight (Esslingen). Long names are split over two lines, and "Straße" is shortened to "Str.".
- Small line numbers in the group colour run along the route. In the crowded centre, the letters A, B and C refer to a small key listing the lines.
- Square badges with line numbers mark the termini. Most are filled; a few are white with a coloured outline, probably for lines or trips that only sometimes end there (?).
- Where S-Bahn lines leave the map, a badge and text show where they go ("nach Herrenberg").

**Frame:** white panel with rounded corners, title and legend (grouped by operator) at the top left, and a scale bar at the bottom right.

## Licences

- **For publication (user, 2026-12-16):** `README.md` (for GitHub visitors, in English) and `LICENSE`. **Code: MIT** (`LICENSE`, only the MIT text, so GitHub recognises it). **Maps in each city's `output/`: CC BY-SA 4.0**, said in the README. The README also lists the data licences (OSM: ODbL, also for the extracts in each city's `assets/osm/`; GTFS: CC BY 4.0, the feed isn't in git; Ubuntu Sans: Ubuntu Font Licence 1.0, full text in each city's `assets/fonts/UbuntuSans-copyright.txt`) and says the Stuttgart map was only a style model. Keep the README's build steps and file names in step with the scripts. Its first link is maps.mittenin.at, right below the opening sentence; the Stuttgart map is linked only under Licences (user, 2026-12-20: on GitHub it stood out, "the least important of them all").

- OSM data is under the ODbL. Any map that uses it must visibly credit "© OpenStreetMap contributors".
- Commons lists the Stuttgart map as CC BY-SA 2.0. It's our style reference: **don't trace it or copy parts of it.** If we ever use any of it, we have to credit the author and follow the licence.
- Each city's own data licences (Vienna's GTFS feed) are in its folder's `CLAUDE.md`.

## Working rules

The first three rules are carried over from `../vienna`, where the user set them. The user has since extended the first one to files (see Decisions).
- **Keep project knowledge in the project's files**, not in Claude's auto-memory: what holds for every city in this file, what holds for one city in its folder's `CLAUDE.md`, what the next city needs in `handover/`, and open items in the backlogs (this folder's for every city, each city folder's for that city). **Backlogs hold only what the user asked for or decided** (user, 2026-12-20, deleting items such as U5 and the Stammstrecke's reopening: "I never requested it"; notes such as "no problem" aren't items): no ideas, reminders or notes of Claude's own; those go into `CLAUDE.md` or nowhere. When the user asks Claude to save its memory, update these files. Remove anything outdated. If the file gets too big, move details into separate Markdown files in the project and link to them.
- **Ask before any Docker build or long-running command.** This includes `docker compose up` or `run` if the image is missing. Say what it will do, the longest it could take and why it's needed. Once approved, run it in the background with a time limit.
- **Don't install compilers or build tools on the host**, not even via pip or a venv. Use ready-made programs in Docker where possible, and ask before compiling anything.
- Also ask before large downloads, such as a full OSM extract of Austria. Say how big they are.

- **Think before running a full map build** (user, 2026-12-03): is it really needed? To fix one place, test only the lines involved (for own tracks: `scripts/tools/own/capture.py` saves the input once, then run `own_tracks()` on just those lines). Build the whole map once at the end, to check. Before any run over a minute, say what runs and how long it takes. **Before any run, give the insight behind it** (user, 2026-12-19): why it's needed, what it changes (and what it leaves alone) and what comes next with its result, before starting it. **Fix problems one at a time** (user): look only at the next one, fix it, then see what's left; no sheets of all cases first. **When checking a rebuild, skip changes under 10 px** (user, 2026-12-20: "i don't care about changes less than 10 px"): show only places where something moved 10 px or more, appeared or disappeared. **Rebuild only when the user allows it** (user, 2026-12-20: "only rebuild, when I allow, we had that again"; this includes the tests, which build the quick maps): collect fixes, ask, then build once. **Not to update fingerprints alone** (user, 2026-12-20: "I am not interested in updated fingerprints, we are again in the process of rebuilding over and over again"): stale slow-map fingerprints wait until the map is rebuilt for a change. **Estimates were always too low** (user): the user sees rebuilds take up to 15 minutes; give the times measured last (2026-12-20, evening, the rebuild for the map's date: Vienna A3 41 s, red A1 72 s, colour A1 96 s, A0 221 s, the four in a row 7 minutes; Graz S-Bahn A4 5 s, trams A2 12 s, bus A1 41 s; quick tests Vienna 77 s, Graz 39 s; all of it with PDFs about 10 minutes), and say they may take longer. **Tests first** (user, 2026-12-16): after a change, run the tests (40 s; they include the quick check maps) on their own first, and start the long builds (posters) only once they pass; don't run them alongside the long builds, and don't build a check map that isn't needed as a gate. Write a test for a new helper or a bug that a test would have caught.

When working with the user:
- They know Vienna's network in detail and spot map errors by eye. Treat their facts about the network as reliable.
- They judge maps visually. Show design options as pictures side by side rather than explaining parameters, and check the pictures before showing them.
- Look at the rendered map before calling a change done. In `../vienna`, the Karlsplatz error passed the data check and was only visible in the drawing.
