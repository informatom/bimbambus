# Backlog

Open items for the transit maps of Vienna and Graz, as of 2026-12-19. Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Graz maps (user, 2026-12-19)

Built with this code and Graz's settings (`CITIES` in `settings.py`, see CLAUDE.md, Graz). The sibling project `../osm-graz` (trams only, OSM only, own tracks and stripes, last worked on 2026-12-05) is read, never written.
- **Done:** S-Bahn alone on A4 (`s-graz-a4`, user: "done from my visual checks", 2026-12-19).
- **Done:** S-Bahn + trams on A2 portrait (`s-tram-graz-a2`, 2026-12-19): green, with line numbers, from OSM (see CLAUDE.md, Graz).
- **Done:** S-Bahn + trams + buses on A1 portrait (`s-tram-bus-graz-a1`, 2026-12-20): 39 city bus lines from OSM, blue.
- **Vienna's maps after the Graz rules:** check A3 and the three posters (`tests/steps.py check MAP`, about 7 minutes), look at what changed and rebuild them with their PDFs (and on maps.mittenin.at). See CLAUDE.md, "Vienna after the Graz maps".
- **Maybe later:** Graz on maps.mittenin.at, with its PDF (ask first).
- **Documentation page "What makes a city specific?"** (user): the list of city settings is the answer; collect material while building the Graz maps (Vienna: U-Bahn, Schottentor's two levels, the closed Stammstrecke, stations with two names, crossing levels; Graz: S-Bahn lines all from one station with their own colours, district numbers missing in OSM, the seven-line bundle). Graz also showed that a city's shape decides the paper's orientation (portrait for Graz). Also worth a page: another city as a test (`../osm-graz`'s `follow()` fix, negligible here), the network decides which problem is hard (names in Vienna, one bundle in Graz), OSM alone is enough for trams. Pictures for both are in `work/graz/`.

## Future

- **When the Stammstrecke reopens** (in about a year, says the user on 2026-12-13), remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.
