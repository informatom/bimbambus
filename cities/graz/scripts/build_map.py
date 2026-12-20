#!/usr/bin/env python3
"""Draw Vienna's U-Bahn, and more, on an OSM background clipped to the city limits.

Finished maps (from the project folder), one of the names in MAPS:
  python3 -I scripts/build_map.py ubahn assets/osm/<YYYY-MM-DD>                    # work/ubahn-wien.svg
  python3 -I scripts/build_map.py u-s-wien-a3 assets/osm/<YYYY-MM-DD>              # output/u-s-wien-a3.svg
  python3 -I scripts/build_map.py u-s-tram-wien-a1 assets/osm/<YYYY-MM-DD>         # output/u-s-tram-wien-a1.svg
  python3 -I scripts/build_map.py u-s-tram-wien-a1-farben assets/osm/<YYYY-MM-DD>  # output/u-s-tram-wien-a1-farben.svg
  python3 -I scripts/build_map.py u-s-tram-bus-wien-a0 assets/osm/<YYYY-MM-DD>     # output/u-s-tram-bus-wien-a0.svg
  python3 -I scripts/build_map.py s-graz-a4 assets/osm/graz-<YYYY-MM-DD>            # output/s-graz-a4.svg (Graz)

ubahn is the five U-Bahn lines alone, to check that the U-Bahn doesn't change.
The names say what's on the map (U-Bahn, S-Bahn, trams, buses; the Badner Bahn
is on all of them) and the paper size. u-s-wien-a3 is the A3 map with the S-Bahn
(from extract_sbahn.py) and the Badner Bahn. u-s-tram-wien-a1 is an A1 page with
all tram lines and all names, and u-s-tram-wien-a1-farben the same in colour, with
every tram line on its own track. u-s-tram-bus-wien-a0 adds all bus lines on A0.
On posters, the names of U-Bahn stations also avoid the tram lines.

Test maps go to work/, named after their lines:
  python3 -I scripts/build_map.py U4 assets/osm/<YYYY-MM-DD>
  python3 -I scripts/build_map.py U4,U6 assets/osm/<YYYY-MM-DD> stripes|parallel
  python3 -I scripts/build_map.py U1,U3,U2,U4,U6 assets/osm/<YYYY-MM-DD> parallel 1,2,D [A1 [farben]]
  python3 -I scripts/build_map.py U1,U3,U2,U4,U6 assets/osm/<YYYY-MM-DD> parallel schnell

The fourth argument is a list of tram lines (all for FINAL_TRAMS), or schnell.
Trams never change how the U-Bahn is drawn, except that it's drawn above them
where it's on a bridge. Then a page from POSTERS (a1 works too), and farben, bus
(all bus lines) or bus=13A,14A (only these), and hints (line numbers along the
lines, next to junctions; see HINT_NEAR).

This file has the map types (MAPS), the arguments and main(), which runs the steps in
transit/steps/ (setup, draw_metro, draw_rapid, ..., finish) in drawing order. Their
helpers and the settings are in transit/ (settings.py, osm.py, metro.py, trams.py ...).

Needs work/lines/<line>.json from extract_line.py. The third argument says how
to draw stretches where two lines run together.
Use parallel for the U-Bahn, whose lines run on separate tracks there. Stretches
with three or more lines are not supported. Later lines are drawn on top,
except at the stations in ON_TOP.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # transit/ (python3 -I leaves the script's folder out)

from transit.steps.base import setup, finish
from transit.steps.buses import draw_buses
from transit.steps.metro import draw_metro, station_places, metro_labels
from transit.steps.names import tram_names
from transit.steps.page import legend_rows, crop
from transit.steps.rapid import draw_rapid
from transit.steps.trams import tram_routes, draw_trams
from transit.settings import *  # noqa: E402,F403


@dataclass
class Spec:
    """What a map shows, on which page, and where it goes."""
    city: str = "wien"       # a city in CITIES (settings.py)
    metro: tuple = ("U1", "U3", "U2", "U4", "U6")  # in drawing order
    mode: str = "parallel"   # how U-Bahn lines that run together are drawn
    trams: tuple = ()        # tram lines, and BB for the Badner Bahn drawn with them
    rapid: bool = False      # schnell: S-Bahn and Badner Bahn, no trams; the Badner Bahn is drawn like a tram, but wider
    sbahn: bool = False      # the S-Bahn
    poster: str = None       # a page in POSTERS; None for a page that fits the city (A3)
    colored: bool = False    # every tram line in its own colour, on its own track
    buses: tuple = ()        # bus lines; ("all",) for all in work/lines (see all_buses)
    hints: bool = False      # line numbers along the lines, next to junctions (see HINT_NEAR; posters only)
    full_legend: bool = False  # the legend with pieces of map as samples (full_legend), with only what the map shows
    crop: bool = False       # the page cropped to the lines and stops, not the city (crop_page)
    districts: bool = False  # district boundaries and numbers (district_numbers)
    legend_scale: float = 1  # the legend only, on top of frame_scale (Graz on A4: smaller, user 2026-12-19)
    paper_down: bool = False  # a taller page grows down, not up, beyond what the legend needs (see crop_page)
    out: str = None         # None for a test map in work/


MAPS = {
    "ubahn": Spec(out="work/ubahn-wien.svg"),  # U-Bahn only, to check that it doesn't change
    "u-s-wien-a3": Spec(rapid=True, sbahn=True, full_legend=True, crop=True, districts=True, out="output/u-s-wien-a3.svg"),
    "u-s-tram-wien-a1": Spec(trams=tuple(FINAL_TRAMS), sbahn=True, poster="A1", hints=True, full_legend=True, crop=True,
                             districts=True, out="output/u-s-tram-wien-a1.svg"),
    "u-s-tram-wien-a1-farben": Spec(trams=tuple(FINAL_TRAMS), sbahn=True, poster="A1", colored=True, full_legend=True,
                                    crop=True, districts=True, out="output/u-s-tram-wien-a1-farben.svg"),
    # Graz (2026-12-19, user: one code base; the city's rules are in CITIES in settings.py): the S-Bahn
    # alone, on A4 (fit_pdf.py); the legend at 80 %, so that its text is as large as the names (user).
    "s-graz-a4": Spec(city="graz", metro=(), sbahn=True, full_legend=True, crop=True, districts=True,
                      legend_scale=0.8, out="output/s-graz-a4.svg"),
    # S-Bahn and trams, all trams in Styria's green with line numbers along the lines, like the red
    # poster (user, 2026-12-19). In work/ until the user has seen it.
    "s-tram-graz-a2": Spec(city="graz", metro=(), trams=tuple("1 3 4 5 6 7 16 17 23".split()), sbahn=True,
                           poster="A2", hints=True, full_legend=True, crop=True, districts=True,
                           out="output/s-tram-graz-a2.svg"),
    "s-tram-bus-graz-a1": Spec(city="graz", metro=(), trams=tuple("1 3 4 5 6 7 16 17 23".split()), sbahn=True,
                               poster="A1-hoch", buses=("all",), hints=True, full_legend=True, crop=True,
                               districts=True, paper_down=True, out="output/s-tram-bus-graz-a1.svg"),
    "u-s-tram-bus-wien-a0": Spec(trams=tuple(FINAL_TRAMS), sbahn=True, poster="A0", buses=("all",), hints=True,
                                 full_legend=True, crop=True, districts=True, out="output/u-s-tram-bus-wien-a0.svg"),
}


def parse_args(args):
    """A map from MAPS, or a test map (see the top of this file). Returns the Spec and the OSM folder."""
    if args[0] in MAPS:
        return MAPS[args[0]], Path(args[1])
    extra = args[5:]
    buses = next((tuple(v.removeprefix("bus=").split(",")) for v in extra if v.startswith("bus=")),
                 ("all",) if "bus" in extra else ())
    trams = args[3].split(",") if len(args) > 3 else []
    if trams == ["all"]:
        trams = FINAL_TRAMS
    rapid = trams == ["schnell"]
    poster = args[4].upper() if len(args) > 4 else None
    if poster and poster not in POSTERS:
        sys.exit(f"No page called {args[4]}: {', '.join(POSTERS)}")
    return Spec(metro=tuple(args[0].split(",")), mode=args[2] if len(args) > 2 else None,
                trams=() if rapid else tuple(trams), rapid=rapid, sbahn=rapid or bool(poster), poster=poster,
                colored="farben" in extra, buses=buses, hints="hints" in extra), Path(args[1])


def build(spec, osm, after=lambda step, result, ctx: None):
    """Build one map: the steps below, in drawing order (each adds to ctx.svg). Each step takes
    the shared context and the results of the earlier steps it needs, and returns its own result
    (a SimpleNamespace of what later steps use). A step only sets what its map has: on maps without
    trams, for example, tram_routes() gives empty lines. after(step, result, ctx) is called after
    each step (tests/steps.py uses it to check every step)."""
    ctx = setup(spec, osm)
    after("setup", None, ctx)
    metro = draw_metro(ctx)
    after("draw_metro", metro, ctx)
    rail_net = draw_rapid(ctx, metro)
    after("draw_rapid", rail_net, ctx)
    routes = tram_routes(ctx, metro, rail_net)
    after("tram_routes", routes, ctx)
    bus_net = draw_buses(ctx, metro, rail_net, routes)
    after("draw_buses", bus_net, ctx)
    tram_drawn = draw_trams(ctx, routes, metro, rail_net, bus_net)
    after("draw_trams", tram_drawn, ctx)
    station_set = station_places(ctx, metro, rail_net)
    after("station_places", station_set, ctx)
    legend = legend_rows(ctx, metro, tram_drawn, rail_net)
    after("legend_rows", legend, ctx)
    page = crop(ctx, station_set, routes, bus_net, legend, tram_drawn)
    after("crop", page, ctx)
    metro_names = metro_labels(ctx, page, station_set, rail_net)
    after("metro_labels", metro_names, ctx)
    tram_text = tram_names(ctx, station_set, metro_names, routes, bus_net, page, tram_drawn, metro, rail_net)
    after("tram_names", tram_text, ctx)
    finish(ctx, page, tram_text, station_set, legend, metro, metro_names)
    after("finish", None, ctx)


def main():
    build(*parse_args(sys.argv[1:]))


if __name__ == "__main__":
    main()
