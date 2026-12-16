# Backlog

Open items for the Vienna transit maps, as of 2026-12-16. Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Map details

- **Bus poster, line numbers along the lines:** 335 stretches still have no room (21 too curved, the rest too short; the build lists them). Check whether any of them matter. The red A1 poster has them too (2026-12-14); the colour poster doesn't.

## Housekeeping

- **Tests** (user, 2026-12-16: building whole maps to check every change is "development like in the 80ies"): there are none; the only check is building maps and comparing them byte for byte, which takes up to 9 minutes. Write unit tests with Python's `unittest` (built in, nothing to install), in `tests/`: first for the helpers in `scripts/transit/` (`roman()`, `abbreviate()`, `smooth()`, `crop_page()`, colours, name placement on small cases), then step-level checks: the results of each step in `scripts/transit/steps/` for one map, saved once and compared, so that a change shows which step it touched within seconds. Full builds only once at the end. Do this before "Faster builds", which needs the same saved results.
- **Faster builds** (user, 2026-12-16): the bus poster takes about 6 minutes, the colour poster 3.5, the red poster 2 and A3 1, which slows down every check. Measure where the time goes (for example with `python3 -m cProfile`) before changing anything; likely candidates are name placement (`place_together()`), own tracks, the line numbers along the lines and the many shapely unions. The district numbers once took 8 minutes on their own, until they used a spatial index on short pieces (`short_pieces()`), so look for the same pattern elsewhere.
  - **Don't repeat unchanged steps** (user): every build recomputes everything from `work/lines/` and the OSM layers: routes, turning loops, shared track (`follow()`), own tracks, crossings, line numbers and name placement, even when only the legend or the frame changed. Save each step's result in `work/cache/`, keyed by a hash of its inputs and of its own code, and reuse it when neither changed. Since 2026-12-16 the steps are functions in `scripts/transit/steps/` with clear inputs and results (see CLAUDE.md, Files), so each step's result could be saved; but some results hold functions (`px`, `stroke`), which can't be pickled as they are. Name placement (`metro_labels`, `tram_names`) depends on almost everything before it. The longest steps are `tram_names` (about 480 lines) and `draw_rapid` (about 220); they could be split further.
- **If the repository is ever made public:** add licence notices for the OSM data and the font in `assets/`.

## Printing and sharing

- **Print-ready PDFs** of both A1 posters (`oeffis-wien.svg` and `oeffis-wien-farben.svg`): exactly 841 × 594 mm, with the text converted to shapes, so the print shop doesn't need Ubuntu Sans.
- **A4 test print:** the two Schwedenplatz excerpts (`work/schwedenplatz-a4.pdf`, `work/schwedenplatz-bus-a4.pdf`; `scripts/excerpt.py`) were printed on 2026-12-15 and showed the text was too small, which led to the cropped pages. They're from before the crop: make them again from the current posters and print them to check the new sizes (tram names 5.6 pt on A1, 3.8 pt on A0).

## Documentation

- **How the maps came about** (user, 2026-12-16): a short page in `docs/` that tells the story of the design, with a few chosen before/after views rendered from the maps in git, for example mixtures (`72bbbaa`), stripes (`45d1d12`) and own tracks at Währinger Straße, or the Schottentor loops. Not a dump of old previews.

## Future

- **When the Stammstrecke reopens** (in about a year, says the user on 2026-12-13), remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.
