# Backlog: Vienna

Open items for Vienna's maps, as of 2026-12-20. Items for every city are in [../../backlog.md](../../backlog.md). Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Parked

- **The shared-ends rule** (commit `19c9c41`, `shared_end()` in `names.py`; not in this copy): where lines end together but leave on several tracks, each track gets its line numbers near that end. The user checked it on 2026-12-20 at Schottentor and at the bus hubs Liesing, Kagran, Heiligenstadt and Reumannplatz ("yes, the rule is right"; tiny loops keep their numbers, Praterstern's two "5"s stay). It was only needed because a Graz rule (`HINT_TOGETHER` 2.5) made "37 38 40 41 42" before Schottentor disappear; with 1.5, as here, it's there (by chance: 43/44's crossing counts as a junction). Whether it helps more than it breaks in Vienna is open (user). Taking it over means a patch from the commit, a rebuild the user allows, and a look at every change of 10 px or more.

## Errors

- **57A's loop at Burgring isn't closed** (bus poster, A0; a reader found it, the user confirms it on 2026-12-20: "Burgring should be a loop"). On the map, the line comes up from Getreidemarkt past Museumsquartier and ends in an open hook at the Burgring dot (about 7840 6950 in map units; close-up with `scripts/tools/crop.py output/u-s-tram-bus-wien-a0.svg OUT.png 7600 6800 8100 7150 1200`). In the feed, both shapes meet exactly at the Burgring stop: direction 0 leaves from there via Museumsquartier, direction 1 arrives via Getreidemarkt. So the loop is made of the two directions, and one of its sides is lost on the way to the drawing (averaged with the other, or shorter than the 150 m a second direction needs). Buses have no turning loops of their own: `turning_loop()` is for trams and follows OSM's tracks. Once it's fixed, look for other bus ends with the same open hook. The far end (Rudolfsheim, Anschützgasse) is a closed block loop.

## Dates

- **The data date is typed by hand** (`LEGEND_STAND` in `settings.py`): with a new download, nothing stops a map from showing the old date. It could come from the data: the OSM folder's date or Overpass's timestamp, the GTFS download date (the feed has no `feed_info.txt`).
- **The A4 excerpts have no date:** `scripts/excerpt.py` repeats only the poster's credit line, and the date is in the legend.

## Future

- **When the Stammstrecke reopens** (in about a year, says the user on 2026-12-13), remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.
