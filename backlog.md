# Backlog

Open items for every city, as of 2026-12-20. Each city's own items are in its folder: [cities/wien/backlog.md](cities/wien/backlog.md), [cities/graz/backlog.md](cities/graz/backlog.md). Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Tests in each city folder (user, 2026-12-20)

Quick tests after every change, extended with small test maps that have line numbers, buses and badges (until now the quick maps had none of these, which is why the Graz rules got through); the slow maps (Vienna: A3 and the three posters; Graz: mainly the bus map on A1) as a gate before every commit that touches code, each run only when the user allows it. Commits of docs only need neither.

- **Done for Vienna** (2026-12-20): the quick test map `places-a1` (see `cities/wien/CLAUDE.md`, Tests), 57 s.
- **Graz:** the same in `cities/graz/`, in its own commit: a quick map with the bus map's rules at Hauptbahnhof (four S-Bahn badges in a row), Jakominiplatz (bundled tram numbers, bus ends at the tram hub), Köflacher Gasse ("1 6 16", `HINT_TOGETHER` 2.5) and "Smart City/".

## Every city

- **The map's own date on the legend** (user): besides "Datenstand", the date the map was made. In each city's copy separately.

## maps.mittenin.at (Claude writes, saves versions; publishing is the user's)

- **The in-memory spatial index** (user): explain it for map lovers (the speed-up of 2026-12-16: asking shapely once with an index instead of hundreds of thousands of single questions; the same maps, about twice as fast).
- **A page about rules** (user), from the rule register: what kinds of rules a map like this has (for every map, for one city, for one place), with examples from Vienna and Graz. After the register; `stadt.md` already explains the Graz-only rules (2026-12-20), so link it rather than repeat it.
