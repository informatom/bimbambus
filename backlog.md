# Backlog

Open items for the Vienna transit maps, as of 2026-12-16. Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Housekeeping

- **If the repository is ever made public:** add licence notices for the OSM data and the font in `assets/`.

## Documentation

- **How the maps came about** (user, 2026-12-16): a short page in `docs/` that tells the story of the design, with a few chosen before/after views rendered from the maps in git, for example mixtures (`72bbbaa`), stripes (`45d1d12`) and own tracks at Währinger Straße, or the Schottentor loops. Not a dump of old previews. The user (2026-12-16): close-ups like the before/after sheets of the line numbers show off how the maps look, and they like it a lot. Worth saying on that page: a few years ago, programmatic map-making was thought almost impossible, especially in a way that looks good; that's one reason why iconic hand-drawn maps, such as New York's or Harry Beck's London Tube map, are still famous: their makers' skill hasn't been beaten.

## Future

- **When the Stammstrecke reopens** (in about a year, says the user on 2026-12-13), remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.
