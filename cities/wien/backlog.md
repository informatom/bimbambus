# Backlog: Vienna

Open items for Vienna's maps, as of 2026-12-20. Items for every city, and the rest of the move, are in [../../backlog.md](../../backlog.md). Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Parked

- **The shared-ends rule** (commit `19c9c41`, `shared_end()` in `names.py`; not in this copy): where lines end together but leave on several tracks, each track gets its line numbers near that end. The user checked it on 2026-12-20 at Schottentor and at the bus hubs Liesing, Kagran, Heiligenstadt and Reumannplatz ("yes, the rule is right"; tiny loops keep their numbers, Praterstern's two "5"s stay). It was only needed because a Graz rule (`HINT_TOGETHER` 2.5) made "37 38 40 41 42" before Schottentor disappear; with 1.5, as here, it's there (by chance: 43/44's crossing counts as a junction). Whether it helps more than it breaks in Vienna is open (user). Taking it over means a patch from the commit, a rebuild the user allows, and a look at every change of 10 px or more.

## Builds

- **Slow builds** (user, 2026-12-20: up to 15 minutes): no separate work. Time the first gate run of this copy as a whole, as the user experiences it (not only the build's step times), and compare with 2026-12-16 (A0 3.5 min, A1 1.5 min each). Measured by the builds on 2026-12-20, with the Graz rules: A3 43 s, red A1 77 s, colour A1 107 s, A0 241 s, the four in a row about 8 minutes. If this copy, without the Graz rules, is as fast as on 2026-12-16, those rules were the cause and the item closes; if not, profile as on 2026-12-16 (CLAUDE.md, Speed), and check whether several builds or the qed site ran at the same time.

## Dates

- **The data date is typed by hand** (`LEGEND_STAND` in `settings.py`): with a new download, nothing stops a map from showing the old date. It could come from the data: the OSM folder's date or Overpass's timestamp, the GTFS download date (the feed has no `feed_info.txt`).
- **The A4 excerpts have no date:** `scripts/excerpt.py` repeats only the poster's credit line, and the date is in the legend.

## Future

- **When the Stammstrecke reopens** (in about a year, says the user on 2026-12-13), remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.
