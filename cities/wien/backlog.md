# Backlog: Vienna

Open items for Vienna's maps, as of 2026-12-20. Items for every city are in [../../backlog.md](../../backlog.md). Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Parked

- **The shared-ends rule** (commit `19c9c41`, `shared_end()` in `names.py`; not in this copy): where lines end together but leave on several tracks, each track gets its line numbers near that end. The user checked it on 2026-12-20 at Schottentor and at the bus hubs Liesing, Kagran, Heiligenstadt and Reumannplatz ("yes, the rule is right"; tiny loops keep their numbers, Praterstern's two "5"s stay). It was only needed because a Graz rule (`HINT_TOGETHER` 2.5) made "37 38 40 41 42" before Schottentor disappear; with 1.5, as here, it's there (by chance: 43/44's crossing counts as a junction). Whether it helps more than it breaks in Vienna is open (user). Taking it over means a patch from the commit, a rebuild the user allows, and a look at every change of 10 px or more.
