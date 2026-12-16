# Backlog

Open items for the Vienna transit maps, as of 2026-12-15. Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Map details

- **Bus poster, line numbers along the lines:** 335 stretches still have no room (21 too curved, the rest too short; the build lists them). Check whether any of them matter. The red A1 poster has them too (2026-12-14); the colour poster doesn't.

## Housekeeping

- **Faster builds** (user, 2026-12-16): the bus poster takes about 6 minutes, the colour poster 3.5, the red poster 2 and A3 1, which slows down every check. Measure where the time goes (for example with `python3 -m cProfile`) before changing anything; likely candidates are name placement (`place_together()`), own tracks, the line numbers along the lines and the many shapely unions. The district numbers once took 8 minutes on their own, until they used a spatial index on short pieces (`short_pieces()`), so look for the same pattern elsewhere.
  - **Don't repeat unchanged steps** (user): every build recomputes everything from `work/lines/` and the OSM layers: routes, turning loops, shared track (`follow()`), own tracks, crossings, line numbers and name placement, even when only the legend or the frame changed. Save each step's result in `work/cache/`, keyed by a hash of its inputs and of its own code, and reuse it when neither changed. Name placement depends on almost everything before it, so the steps need clear inputs first (see "Split `scripts/build_map.py`").
- **Move the helper tools into `scripts/`.** Also `work/own/capture.py`, `pair.py` and `twice.py` (own tracks, one place at a time). `work/crop.py` (previews), `work/sheet.py` (close-ups of every terminus; for the own-track poster it must also find the end bars, as in the version used on 2026-12-02), `work/palette.py` and `work/palette4.py` (colour distances), `work/conflicts.py` and `work/colouring2.py` (which lines meet and split) and `work/own/probe.py` (slots in each bundle, from the arguments `work/own/capture.py` saves) are described in CLAUDE.md, but `work/` isn't in git.
- **Split `scripts/build_map.py`.** It's grown to about 2,500 lines (U-Bahn, S-Bahn, trams, labels, colours), and `main()` alone is about 1,100. The map types (`MAPS`, 2026-12-12) only replaced the argument flags; the steps inside `main()` still share state in one function.
- **A3 tram test maps** (for example `parallel 1,2,71,D`) aren't kept up to date. Remove that option, or check it still works.
- **If the repository is ever made public:** add licence notices for the OSM data and the font in `assets/`.

## Printing and sharing

- **Print-ready PDFs** of both A1 posters (`oeffis-wien.svg` and `oeffis-wien-farben.svg`): exactly 841 × 594 mm, with the text converted to shapes, so the print shop doesn't need Ubuntu Sans.
- **A4 test print:** the two Schwedenplatz excerpts at 100% are ready (`work/schwedenplatz-a4.pdf` for the red A1 poster, `work/schwedenplatz-bus-a4.pdf` for the A0 bus poster; `scripts/excerpt.py`). Print them to check the text size before printing a poster: tram names are 4.7 pt on A1 and 3.3 pt on A0.

## Future

- **When the Stammstrecke reopens** (in about a year, says the user on 2026-12-13), remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.
