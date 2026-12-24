# St. Pölten: a transit map in the style of the Stuttgart map

This folder is **St. Pölten's own copy** of the code, data and map: started on 2026-12-25 (user: "personal bias", they grew up there) as a copy of `../gmunden` at commit `ad06c68`, with `extract_sbahn.py` from `../innsbruck`: all lines from OSM, one map, the railway as a black line. Nothing in it is shared with the other cities. The rules for every city and the working rules are in [../../CLAUDE.md](../../CLAUDE.md); open items for St. Pölten are in [backlog.md](backlog.md). **Run everything from this folder.**

**Inherited:** how lines, stations, labels, line numbers, loops, page and legend are drawn is described in [../wien/CLAUDE.md](../wien/CLAUDE.md), and what later copies changed in [../graz/CLAUDE.md](../graz/CLAUDE.md), [../salzburg/CLAUDE.md](../salzburg/CLAUDE.md), [../linz/CLAUDE.md](../linz/CLAUDE.md), [../innsbruck/CLAUDE.md](../innsbruck/CLAUDE.md) and [../gmunden/CLAUDE.md](../gmunden/CLAUDE.md), each as of its copy. What's written here wins for this folder. Taken out at the start: Gmunden's map, page size, lines, colours and stop names, and Innsbruck's S-Bahn choices. Still here but unused: the code for the U-Bahn, trams, the Badner Bahn, trolleybuses and own tracks, `extract_line.py` (GTFS) and some tools.

**Status (2026-12-25):** cleared, and the download script is ready; no data and no map yet.

## Decisions (user, 2026-12-25)

- **One map: S-Bahn, regional trains to the south and the city buses (LUP).** The S-Bahn doesn't deserve a map of its own. **Portrait**; the paper size is open.
- **The lines**, from OSM's list (`work/overview.json`): the only S-Bahn line, S40; to the south, both railways: the Traisental line (R54, R55) and the Mariazellerbahn (R56); LUP 1 to 13. Left out: the other trains (REX50, REX51, CJX5, R52, R44, long-distance), and the regional, night and long-distance buses.
- **The trains to the south are black**, with their stops within the city limits. The other railway tracks are thin black lines, as in Gmunden.
- **Every branch of a LUP line is drawn** (such as 4 to Unterradlberg and to Pottenbrunn), not the short trips that only cover part of a line.
- **The LUP lines in their own colours, with stripes where they share a street** (to try; not blue for shared streets, as LUP 4 and 8 are blue).

## What's different here

- **Projection:** EPSG:31256 (Austria east), like Vienna, Graz, Salzburg and Linz.

## Data

All from OSM. **The user downloads.** `python3 -I scripts/fetch_osm.py $PWD/assets/osm/st-poelten-2026-12-25 --sh [layer ...]` writes `work/fetch.sh`, which the user runs: up to five rounds over two servers, keeping only usable files. The layer `sbahn` has the regional trains too.

## Tests

`python3 -I -m unittest discover -s tests -t .`: the helpers on made-up inputs. No quick maps and no fingerprints yet (`QUICK` in `tests/steps.py`).
