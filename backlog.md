# Backlog

Open items for every city, as of 2026-12-20. Each city's own items are in its folder: [cities/wien/backlog.md](cities/wien/backlog.md), [cities/graz/backlog.md](cities/graz/backlog.md). Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Every city

- **The map's own date on the legend** (user): besides "Datenstand", the date the map was made. In each city's copy separately.

## maps.mittenin.at (Claude writes, saves versions; publishing is the user's)

- **The in-memory spatial index** (user): explain it for map lovers (the speed-up of 2026-12-16: asking shapely once with an index instead of hundreds of thousands of single questions; the same maps, about twice as fast).
- **A page about testing** (user, 2026-12-20): why tests, what to test, and why a test map rather than the real map. The story: the quick maps had no line numbers, buses or badges, so the Graz rules got through while every test passed; since 2026-12-20 each city has `places-a1` (Vienna 57 s against 8 minutes for its four maps; Graz 19 s against 48 s), and the real maps stay the gate before code commits. Fingerprints only say *that* something changed; looking at the map says whether it's right.
- **A page about rules** (user), from the rule register: what kinds of rules a map like this has (for every map, for one city, for one place), with examples from Vienna and Graz. After the register; `stadt.md` already explains the Graz-only rules (2026-12-20), so link it rather than repeat it.
