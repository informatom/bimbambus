# Backlog

Open items for every city, as of 2026-12-20. Each city's own items are in its folder: [cities/wien/backlog.md](cities/wien/backlog.md), [cities/graz/backlog.md](cities/graz/backlog.md). Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Every city

- **The map's own date on the legend** (user): besides "Datenstand", the date the map was made. In each city's copy separately. **Typed by hand, in the settings like `LEGEND_STAND`** (user, 2026-12-20), not the build day from the clock: a rebuild from the same data would otherwise show a new date, and the step fingerprints would change every day.

## maps.mittenin.at (Claude writes, saves versions; publishing is the user's)

- **The in-memory spatial index** (user): explain it for map lovers (the speed-up of 2026-12-16: asking shapely once with an index instead of hundreds of thousands of single questions; the same maps, about twice as fast).
- **A page about rules** (user), from the rule register: what kinds of rules a map like this has (for every map, for one city, for one place), with examples from Vienna and Graz. After the register; `stadt.md` already explains the Graz-only rules (2026-12-20), so link it rather than repeat it.
