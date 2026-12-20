# Backlog

Open items for every city, and the rest of the move, as of 2026-12-20. Each city's own items are in its folder: [cities/wien/backlog.md](cities/wien/backlog.md), [cities/graz/backlog.md](cities/graz/backlog.md). Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Start here: the move into one folder per city

Decided with the user on 2026-12-20 (see CLAUDE.md, Layout); one step at a time, each only when the user says so.
- **Done:** step 1, `cities/wien/` from `7cddf81` and `cities/graz/` from `f1564e5`, checked identical (commit `cade714`; then moved under `cities/` at the user's request); step 2, the files git doesn't track moved into the city folders (`446e09e`); step 3, each folder holds only its own city's maps, data and fingerprints (`5ff93ed`); step 4, CLAUDE.md and the backlog split, `handover/` started, README rewritten.
- **Done: step 4b**, the rule register: [handover/rules.md](handover/rules.md) (2026-12-20). Its last section lists each copy's leftovers of the other city, which can go once the user agrees.
- **Done: step 5**, the gate run (2026-12-20, allowed by the user): in both city folders the quick tests pass and every slow map is "same in all steps" (Vienna: A3 and the three posters; Graz: the bus map), with the fingerprints unchanged. Both approved states came across the move. Times: Vienna's four maps 8 minutes (46, 77, 104, 252 s), Graz's bus map 48 s, quick tests 20 and 18 s.
- **Done: step 6**, maps.mittenin.at (2026-12-20): its `CLAUDE.md` names the new paths (`cities/<city>/output/`, `cities/<city>/scripts/tools/crop.py` and `qed_mcp.py`, `docs/media/`), and so does this folder's `CLAUDE.md` where it speaks of the site. Its nine downloads are byte-identical to the PDFs in `cities/wien/output/` and `cities/graz/output/`. Its pages link only the GitHub repo's front page, so they change only with the rename.
- **Done: `docs/`** (2026-12-20): the drafts `docs/ki.mittenin.at/` and `docs/maps.mittenin.at/` are deleted (git keeps them); `docs/README.md` is rewritten and says what each picture is and where it's used. Every map picture in `docs/media/` is identical to its copy on maps.mittenin.at.
- **Rename to bimbambus** (user, 2026-12-20; the name and why are in `CLAUDE.md`, Name). Done: the site's title (BimBamBus), the README's and `CLAUDE.md`'s titles, the repo names in `CLAUDE.md`, the site's `CLAUDE.md` (paths to `/daten/DATA/svg/bimbambus`), the site's GitHub links (as a version; **publish only after the GitHub rename**, or they lead nowhere), `qed_mcp.py`'s client name. Still to do, in this order:
  1. Done (2026-12-20): the user renamed both repos; the remotes point to `Informatom/bimbambus` (Gitea) and `informatom/bimbambus` (GitHub).
  2. The user publishes both sites: maps.mittenin.at (GitHub links) and ki.mittenin.at (the project page's GitHub link, changed with the user's OK); both are saved as versions.
  3. The user moves the folder, with no session or editor open in it: `mv /daten/DATA/svg/osm-wien /daten/DATA/svg/bimbambus`. Claude's memory folder for the old path is empty, so nothing is lost; the new folder needs its trust confirmed once. Then delete this item.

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
