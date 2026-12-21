#!/usr/bin/env python3
"""Draw Salzburg's S-Bahn, and more, on an OSM background clipped to the city limits.

From the city folder, one of the names in MAPS:
  python3 -I scripts/build_map.py s-salzburg-a4 assets/osm/salzburg-<YYYY-MM-DD>   # output/s-salzburg-a4.svg

The code is a copy of Graz's (and that one of Vienna's), so it can still draw a U-Bahn, the
Badner Bahn and lines on their own tracks, which Salzburg doesn't have.

This file has the map types (MAPS), the arguments and main(), which runs the steps in
transit/steps/ (setup, draw_metro, draw_rapid, ..., finish) in drawing order. Their
helpers and the settings are in transit/ (settings.py, osm.py, metro.py, trams.py ...).

Needs work/lines/<line>.json from extract_sbahn.py.
"""
import subprocess
import sys
from dataclasses import dataclass, replace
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
    city: str = "salzburg"       # a city in CITIES (settings.py)
    metro: tuple = ()        # U-Bahn lines, in drawing order (Salzburg has none)
    mode: str = "parallel"   # how U-Bahn lines that run together are drawn
    trams: tuple = ()        # tram lines, and BB for the Badner Bahn drawn with them
    rapid: bool = False      # schnell: S-Bahn and Badner Bahn, no trams; the Badner Bahn is drawn like a tram, but wider
    sbahn: bool = False      # the S-Bahn
    poster: str = None       # a page in POSTERS; None for a page that fits the city (A3)
    paper: tuple = None      # the page in mm without a poster's rules and zoom (S-Bahn on A4)
    colored: bool = False    # every tram line in its own colour, on its own track
    buses: tuple = ()        # bus lines; ("all",) for all in work/lines (see all_buses)
    hints: bool = False      # line numbers along the lines, next to junctions (see HINT_NEAR; posters only)
    full_legend: bool = False  # the legend with pieces of map as samples (full_legend), with only what the map shows
    crop: bool = False       # the page cropped to the lines and stops, not the city (crop_page)
    districts: bool = False  # district boundaries and numbers (district_numbers)
    legend_scale: float = 1  # the legend only, on top of frame_scale (Graz on A4: smaller, user 2026-12-19)
    legend_low: bool = False  # the legend at the bottom left instead of the top left
    paper_down: bool = False  # a taller page grows down, not up, beyond what the legend needs (see crop_page)
    window: tuple = None     # only a part of the city, to put into another map: (lon, lat of its middle, width and
                             # height in px, how many times larger than on that map); no legend, scale bar or credits
    inset_title: str = ""    # its title there
    insets: tuple = ()       # maps in MAPS with a window, shown in panels side by side above the legend (inset_panel)
    names_below: tuple = ()  # stops whose names only go south of them, to leave room north of them
    out: str = None         # None for a test map in work/


MAPS = {
    # S-Bahn and Lokalbahn alone, on A4 portrait (user, 2026-12-21: "better for sure"), as the city is
    # taller than wide (approved by the user, 2026-12-21).
    "s-salzburg-a4": Spec(sbahn=True, full_legend=True, crop=True, paper=(210, 297),
                          legend_low=True, legend_scale=0.8, out="output/s-salzburg-a4.svg"),
    # S-Bahn and O-Bus, with line numbers along the lines, on A2 portrait as Graz's trams
    # (approved by the user, 2026-12-21).
    "s-obus-salzburg-a2": Spec(sbahn=True, trams=tuple("1 2 3 4 5 6 7 8 9 10 12 14".split()), poster="A2", hints=True,
                               full_legend=True, crop=True, legend_low=True,
                               insets=("s-obus-salzburg-zentrum", "s-obus-salzburg-bruecke"), out="output/s-obus-salzburg-a2.svg"),
    # With the city buses, on A1 portrait as Graz's (approved by the user, 2026-12-21). Without 35 and 37,
    # which are almost only outside the city (540 m and 91 m inside).
    "s-obus-bus-salzburg-a1": Spec(sbahn=True, trams=tuple("1 2 3 4 5 6 7 8 9 10 12 14".split()), poster="A1-salzburg",
                                   buses=tuple("11 17 21 22 23 24 25 27 28 32 34 36".split()), hints=True, full_legend=True,
                                   crop=True, legend_low=True, names_below=("Ferdinand-Hanusch-Platz",),
                                   insets=("s-obus-bus-salzburg-zentrum",), out="output/s-obus-bus-salzburg-a1.svg"),
}


# The two places on the O-Bus map with the most line numbers and the least room, as square cut-outs side by
# side above the legend, as wide as it is (user's ideas, 2026-12-21). Names and lines are as large as there.
# Ferdinand-Hanusch-Platz goes south of its stop (user), so that the numbers of the bridge have room.
for name, window, title, below in (("zentrum", (13.0421, 47.8025, 715, 715, 3), "Zentrum", ("Ferdinand-Hanusch-Platz",)),
                                   ("bruecke", (13.0542, 47.7976, 715, 715, 4.8), "Karolinenbrücke", ())):
    MAPS[f"s-obus-salzburg-{name}"] = replace(MAPS["s-obus-salzburg-a2"], insets=(), window=window, inset_title=title,
                                              names_below=below, out=f"work/s-obus-salzburg-{name}.svg")

# On the bus map one is enough (2026-12-21): the same part, as wide as the legend. The labels over the
# river, up to six in a stack on the big map, are only on it.
MAPS["s-obus-bus-salzburg-zentrum"] = replace(MAPS["s-obus-bus-salzburg-a1"], insets=(), window=(13.0421, 47.8025, 1076, 1076, 2.4),
                                              inset_title="Zentrum", out="work/s-obus-bus-salzburg-zentrum.svg")


def parse_args(args):
    """A map from MAPS. Returns the Spec and the OSM folder."""
    if len(args) != 2 or args[0] not in MAPS:
        sys.exit(f"Usage: python3 -I scripts/build_map.py MAP assets/osm/<folder>; MAP is one of: {', '.join(MAPS)}")
    return MAPS[args[0]], Path(args[1])


def build(spec, osm, after=lambda step, result, ctx: None):
    """Build one map: the steps below, in drawing order (each adds to ctx.svg). Each step takes
    the shared context and the results of the earlier steps it needs, and returns its own result
    (a SimpleNamespace of what later steps use). A step only sets what its map has: on maps without
    trams, for example, tram_routes() gives empty lines. after(step, result, ctx) is called after
    each step (tests/steps.py uses it to check every step)."""
    # The cut-outs are maps of their own: built at the same time, each in its own process.
    insets = [(MAPS[n], subprocess.Popen([sys.executable, "-I", str(Path(__file__).resolve()), n, str(osm)],
                                         stdout=subprocess.DEVNULL)) for n in spec.insets]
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
    page = crop(ctx, station_set, routes, bus_net, legend, tram_drawn, [s for s, _ in insets])
    after("crop", page, ctx)
    metro_names = metro_labels(ctx, page, station_set, rail_net)
    after("metro_labels", metro_names, ctx)
    tram_text = tram_names(ctx, station_set, metro_names, routes, bus_net, page, tram_drawn, metro, rail_net)
    after("tram_names", tram_text, ctx)
    for s, p in insets:
        if p.wait():
            sys.exit(f"The cut-out {s.inset_title} failed")
    finish(ctx, page, tram_text, station_set, legend, metro, metro_names, [s for s, _ in insets])
    after("finish", None, ctx)


def main():
    build(*parse_args(sys.argv[1:]))


if __name__ == "__main__":
    main()
