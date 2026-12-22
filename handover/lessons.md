# Lessons so far

What went wrong, and what was learnt, while making the maps of Vienna (from 2026-11), Graz (2026-12-19/20), Salzburg (2026-12-21) and Linz (2026-12-22). For the next city; see also [README.md](README.md).

## The Graz rules broke Vienna's maps (2026-12-20)

- **One code base for both cities:** rules found while building the Graz maps (badge rows never split, names split after "/", exits grouped by kind, `HINT_TOGETHER` 2.5, line numbers may only touch names and markers, buses drawn over tram tunnels) also changed Vienna's maps. Rebuilt and checked with the user place by place, Vienna's maps got worse (user: "basically any change was a change for the worse", "the new rules are unusable for vienna"). A rule that's right for a city of few big hubs can be wrong for a meshed one.
- **The user had offered a copy of the code per city** when Graz started; Claude argued for one code base, because an older copy (`../osm-graz`, deleted on 2026-12-20) had drifted apart, and the user agreed. A copy would have prevented all of this. Now each city has its own copy, side by side in one repo, so drift stays visible (see ../CLAUDE.md, Layout).
- **The tests didn't catch it:** the step tests only built the quick maps, which had no line numbers, buses or poster badges, and Claude had updated their fingerprints to the new output after the Graz maps. Passing tests said nothing about Vienna's posters (user: the unit tests "are useless"). Now: quick test maps should cover every kind of thing on the finished maps, and the slow maps are a gate before code commits (see ../backlog.md, Tests).
- **Rebuilding without asking, with times too low:** Claude rebuilt more than once without asking and gave estimates far below what the user saw (up to 15 minutes). Now: rebuild, also the tests, only when the user allows it, and give the times measured last.
- **One rule was right and still couldn't stay:** the shared-ends rule (Schottentor's "37 38 40 41 42") was right (user), but it was only needed because a Graz rule had made the numbers disappear. In Vienna's copy, without the Graz rule, it was parked, then taken over on its own (2026-12-20): alone, it adds numbers where they're meant to be (the bus hubs) and nothing broke.
- **What each Graz rule did to Vienna** (the review of 2026-12-20, place by place, stopped by the user after the red A1 poster): badge rows never split put the S45 badge on tram 49 at Hütteldorf; numbers that may only touch names lost "1 71 D" at Schottentor, "◀1" by the Oper and (with stop dots counted as names) "37 38" at Alserbachstr.; `HINT_TOGETHER` 2.5 lost "37 38 40 41 42" before Schottentor; the rest moved things a few px. The reason, in plain words for the site, is on maps.mittenin.at's `stadt.md` ("Was Graz Wien nicht lehren konnte"): rules for a city of few big hubs don't suit a dense mesh with stations close together.
- **Pictures of what went wrong** are in `../docs/todo/`; `../docs/README.md` says what each shows.

## Look at the map

- **No overlaps doesn't mean the names are right.** The first U3 map had "Schweglerstr." under the Johnstraße dot; it touched nothing, so the program was content. Later "Blechturmgasse" landed next to Laurenzgasse. Only looking at the map showed both. Every such find became a rule (a name must be clearly closer to its own stop).
- **A data check isn't a look.** In `../vienna`, the Karlsplatz error passed the data check and was only visible in the drawing.
- **The user spots errors by eye** and knows the network: show pictures, side by side, and ask about crossing levels right away.
- **Fix one problem at a time**, then see what's left; when checking a rebuild, only changes of 10 px or more matter (user).

## Linz (2026-12-22)

- **The closest city by shape and data** (Salzburg: OSM only, portrait, a Lokalbahn) was the right start: three maps in a day, as in Salzburg. The new things were about the city, not the drawing: a second town (Leonding), trams and trolleybuses side by side, an operator map to check the lines against.
- **Two tram-like kinds:** the trolleybuses go through the tram code as a second kind (`OBUS_LINES` in `cities/linz`), the way Vienna's Badner Bahn does: own colour, own routing layers, sharing a path only with their own kind, moved beside the trams. Before choosing colours, list the ones taken (S-Bahn from OSM, trams, buses, boundaries) and avoid red beside green. Light colours need darker text (`on_white`) and black on their boxes (`ink_on`).
- **Cropping depends on the lines' spread:** in Linz the S-Bahn leaves at the city's western and eastern edges, so cropping gained only 7-11%; on A4 it even cut off the north. Compare the print size (pt, mm, scale) with the other cities' maps before choosing paper.
- **Print a piece at real size before choosing the paper:** the screen doesn't show how large text will be on paper. Linz's tram map on A2 and bus map on A1 (names 4.2 pt) looked fine on screen; an A4 piece of each at the posters' real size (the SVG's viewBox cut to 210 × 297 mm at the page's px per mm, then Inkscape) showed the names were too small (user). Going up one paper size with the same px makes everything √2 larger and moves no label (`A1-linz`, `A0-linz` in `POSTERS`): about 6 pt, as on Graz's maps, reads well.
- **Look for the copied city's names:** the legend's examples of names came from Salzburg (Mirabellplatz, Josefiau) and survived two maps; search the code for the source city's place names when starting a new one.
- **OSM's relations are uneven:** S2's members out of order far outside the city (only member ways near it count), 108 with unnamed stop positions (take stops or platforms, whichever names more), express buses whose relation breaks off on the motorway (route the gap along the line's other relations), a stale mirror. The extraction lists each case; look at the list before the map.

## Placing names

- The search (many candidate positions, penalty points, simulated annealing: a lot of chance first, then less and less) is the standard method, and good enough for both cities. A solver would find the best placement for the given rules, and prove it, but the mistakes were in the rules, not in the search (see the site's page "Die beste Lösung ausrechnen?").
- Corrections for single places go into settings (such as `LABEL_LEFT`, `POSTER_LABEL_AT`), never into the generated map, so they survive every build.

## Speed (2026-12-16)

- Nearly all the time was inside shapely (the C library GEOS), not in Python: the same question asked hundreds of thousands of times, one point at a time. Asked in one go with a spatial index, the maps came out byte-identical and about twice as fast. Profile first (`cProfile`, with a timer as the build's step hook); see `cities/wien/CLAUDE.md`, Speed.
- **Not worth it** (user, 2026-12-20): another language (Rust) for speed; most of the time already runs in compiled code. A geo database or a cache of step results wouldn't help either: the time goes into computing, the data is small, and name placement depends on almost everything before it.

## What is likely to be hard

The background and the line routes come from data. The difficult parts are the choices a mapmaker makes by hand:

1. **One clean stroke per route:** merge both directions, parallel tracks, route variants and lines that share track, without changing the route or making false connections.
2. **Shared sections:** work out which lines use each section, for the two-colour strokes and line numbers.
3. **Label placement:** place station names, line numbers and badges without overlaps, especially in the centre. Expect to need a way to correct positions by hand. Keep corrections in a file, so they survive regeneration; never edit the generated map.
4. **Simplifying:** smooth the lines and reduce background detail to suit the map's scale.
5. **Grouping lines into colours:** Stuttgart's line groups have no obvious equivalent in Vienna or Graz; Vienna uses the U-Bahn's colours and one colour per mode, Graz the S-Bahn's own colours.

## From `../vienna` (the schematic maps)

`../vienna/CLAUDE.md` has the details. Don't change anything in that project from here. Its LOOM layout steps make schematic maps, so they don't automatically suit these. These points may still help:
- **False merges:** processing U-Bahn and tram track together created a false U3 detour at Schweglerstraße. Processing each type separately fixed it.
- **Trips:** depot runs and short turns clutter the map. `loom/filter_gtfs.py` keeps one weekday and only trips between a line's two most frequent endpoints. Check that this suits each line, including any branches.
- **Duplicate track:** sidings and one-way tracks show up as double lines (see `loom/debubble.py`).
- **Labels:** text widths measured from the real font file work better than estimates. A grid index keeps the overlap checks fast (`loom/geom.py`).

Its design choices (colours, abbreviations, label position order, ending the Badner Bahn after Schönbrunner Allee) were made for those maps. Don't assume they apply here.
