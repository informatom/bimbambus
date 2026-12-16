# Backlog

Open items for the Vienna transit maps, as of 2026-12-16. Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Documentation

- **ki.mittenin.at project page:** drafts in `docs/ki.mittenin.at/` (German, English, and a suggested timeline line); the user is happy with them (2026-12-16). Writing to that site needs the user's go-ahead first (see `docs/README.md`).
- **maps.mittenin.at** (built 2026-12-16, see CLAUDE.md, Files): the user checks the preview in qed and publishes.

## Future

- **When the Stammstrecke reopens** (in about a year, says the user on 2026-12-13), remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.
