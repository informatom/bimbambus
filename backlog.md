# Backlog

Open items for the Vienna transit maps, as of 2026-12-02. Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

## Waiting for the user

- **Push to Gitea.** `origin` is the user's private Gitea. The user pushes there themselves; Claude only pushes when asked. Run `git status` to see what's waiting.

## Printing and sharing

- **Print-ready PDFs** of both A1 posters (`oeffis-wien.svg` and `oeffis-wien-farben.svg`): exactly 841 × 594 mm, with the text converted to shapes, so the print shop doesn't need Ubuntu Sans.
- **A4 test print:** a section of a poster at 100%, to check the text size before printing at A1. Tram names are only 4.7 pt.
- **PNG of the posters, for Mastodon:** at full size they're 8552 × 6040 px (51.7 megapixels), but on 2026-12-01 Fosstodon allowed at most 33.2. Scale them down, to 6800 × 4800 px for example, and check that the names are still readable.

## Data

- **New GTFS feed.** The current one (files dated 2026-09-28) is valid until **2026-12-12**, and the new timetable year starts on 2026-12-13. On 2026-12-12, Wiener Linien's published feed was newer than ours but also ended on 2026-12-12; the user decided to **wait for the new timetable's feed** (`https://www.wienerlinien.at/ogd_realtime/doku/ogd/gtfs/gtfs.zip`, about 830 MB unpacked; a HEAD request gives no size). Then rebuild all maps.
  - **Tram 26 is too short on both A1 posters:** on `REF_DATE` (2026-11-10) it only ran Kagran–Hausfeldstraße, while bus 26E replaced it from Floridsdorf (until 2026-12-11; the user says the network is joined again from 2026-12-12). With the new feed, 26 should run in full; check its loops at both ends.
  - Replacement services (`Ersatzverkehr` in `route_long_name`, such as 26E, 41E, E3, U2E, SEV BB) are left out of the bus extraction.

  After downloading it:
  - set `REF_DATE` in `scripts/extract_line.py` to a weekday the new feed covers
  - check whether U1's most common shape is still the full line to Oberlaa (it only just was)
  - check that the stops, turning loops, `CUT` (Badner Bahn) and `STOP_ALIAS` still match
  - check the GTFS licence and credit text again
- **Missing OSM layer `districts`** (the server returned error 502). It's needed for district names.
- **Future network changes**, such as U5: add the new line's colour, outline (`CASING`) and drawing order, and ask the user which line is on top at its crossings.

## Map details

- **Schnellverbindungen, names that aren't perfect yet:** "Südtiroler Pl. - Hbf." crosses the blue line, "Kettenbrückeng." crosses U1 and the Badner Bahn, "Tscherttegasse" crosses a line.
- **Tram/S-Bahn crossings on the A1 posters** follow OSM's levels and are listed by the script (`crossing: ... and S...`). The user has only confirmed 41 and S45 at Gersthof.
- **When the Stammstrecke reopens,** remove the closure. OSM's relations will then have no gap, and `extract_sbahn.py` won't mark anything as closed; check the stops at Wien Mitte, Rennweg and Quartier Belvedere.

- **Colour poster, Währinger Straße:** five lines share four colours, so 37 and 42 are both gold. A fifth colour would be the only way to avoid this; the user hasn't asked for it.

- **Names that aren't perfect yet** on the A1 posters: "Mariahilfer Str./Kaiserstr." overlaps something slightly (12 px²). "Schöffelg." is slightly closer to Alsegger Str. than its own stop. "KARLSPLATZ" crosses U4.
- **Tram tunnels not confirmed by the user:** Erzherzog-Karl-Straße (25, about 130 m), and 6, 18 and 62 near Matzleinsdorfer Platz.
- **More background detail:** built-up areas, industry, railways and district names, as on the Stuttgart map.

## Possible later phases

- **Bus poster (A0):** in progress, see "Bus poster" in CLAUDE.md. State on 2026-12-12: the first full version is `work/oeffis-bus-wien.svg` (built with the code as it is now). The user has only seen a test with 3 bus lines, not the full poster. Next:
  - show the full poster (whole, and crops at print scale) and ask about the bus blue `#2a52be`
  - 42 bus/S-Bahn crossings where OSM gives the S-Bahn level 0 (`bus crossings, S-Bahn same level` in the build's output): the bus is drawn on top; check with the user
  - more U-Bahn names now overlap something, because they also avoid bus lines; check them on the map
  - when the user is happy: `out` of `MAPS["bus"]` to `output/`, then commit

## Housekeeping

- **Move the helper tools into `scripts/`.** Also `work/own/capture.py`, `pair.py` and `twice.py` (own tracks, one place at a time). `work/crop.py` (previews), `work/sheet.py` (close-ups of every terminus; for the own-track poster it must also find the end bars, as in the version used on 2026-12-02), `work/palette.py` and `work/palette4.py` (colour distances), `work/conflicts.py` and `work/colouring2.py` (which lines meet and split) and `work/own/probe.py` (slots in each bundle, from the arguments `work/own/capture.py` saves) are described in CLAUDE.md, but `work/` isn't in git.
- **Split `scripts/build_map.py`.** It's grown to about 2,500 lines (U-Bahn, S-Bahn, trams, labels, colours), and `main()` alone is about 1,100. The map types (`MAPS`, 2026-12-12) only replaced the argument flags; the steps inside `main()` still share state in one function.
- **A3 tram test maps** (for example `parallel 1,2,71,D`) aren't kept up to date. Remove that option, or check it still works.
- **If the repository is ever made public:** add licence notices for the OSM data and the font in `assets/`.
