# Backlog

Open items for the transit maps of Vienna and Graz, as of 2026-12-19. Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Graz maps (user, 2026-12-19)

Built with this code and Graz's settings (`CITIES` in `settings.py`, see CLAUDE.md, Graz). The sibling project `../osm-graz` (trams only, OSM only, own tracks and stripes, last worked on 2026-12-05) is read, never written.
- **Done:** S-Bahn alone on A4 (`s-graz-a4`, user: "done from my visual checks", 2026-12-19).
- **Next: S-Bahn + trams on A3**, in the style of the red A1 poster: all trams in one colour, **green** (Styria's), with line numbers along the lines (`hints`). The user's finding: the bundle of up to seven lines between Hauptbahnhof and Jakominiplatz and the big crossing at Jakominiplatz were the hardest part in `../osm-graz`; one colour plus line numbers should read much better than own tracks. The green must stand apart from the pale green parks and woods. To decide first: tram data (OSM route relations, as `../osm-graz/scripts/extract_osm.py` does, or the MVO GTFS, which the user would download), and the turning loops and line 1's shortened end (Hilmteich, see `../osm-graz/CLAUDE.md`).
- **Then: S-Bahn + trams + buses on A2.**
- **Maybe later:** Graz on maps.mittenin.at, with its PDF (ask first).
- **Documentation page "What makes a city specific?"** (user): the list of city settings is the answer; collect material while building the Graz maps (Vienna: U-Bahn, Schottentor's two levels, the closed Stammstrecke, stations with two names, crossing levels; Graz: S-Bahn lines all from one station with their own colours, district numbers missing in OSM, the seven-line bundle). Also worth a page: another city as a test (`../osm-graz`'s `follow()` fix, negligible here), the network decides which problem is hard (names in Vienna, one bundle in Graz), OSM alone is enough for trams. Pictures for both are in `work/graz/`.

## Future

- **When the Stammstrecke reopens** (in about a year, says the user on 2026-12-13), remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.
