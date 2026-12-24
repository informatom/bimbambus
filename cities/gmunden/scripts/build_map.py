#!/usr/bin/env python3
"""Draw Innsbruck's S-Bahn, and more, on an OSM background clipped to the city limits.

From the city folder, one of the names in MAPS:
  python3 -I scripts/build_map.py s-innsbruck-a4 assets/osm/innsbruck-<YYYY-MM-DD>   # output/s-innsbruck-a4.svg

The code is a copy of Linz's (from Salzburg's, Graz's and Vienna's), so it can still draw a U-Bahn, the
Badner Bahn, trolleybuses and lines on their own tracks, which Innsbruck doesn't have.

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
    city: str = "innsbruck"           # a city in CITIES (settings.py)
    metro: tuple = ()        # U-Bahn lines, in drawing order (Innsbruck has none)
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
    legend_drop: float = 0   # px the low legend goes further down, at most 65 (just above the credits); the page stays the same
    paper_down: bool = False  # a taller page grows down, not up, beyond what the legend needs (see crop_page)
    window: tuple = None     # only a part of the city, to put into another map: (lon, lat of its middle, width and
                             # height in px, how many times larger than on that map); no legend, scale bar or credits
    inset_title: str = ""    # its title there
    insets: tuple = ()       # maps in MAPS with a window, shown in panels side by side above the legend (inset_panel)
    names_below: tuple = ()  # stops whose names only go south of them, to leave room north of them
    names_far: tuple = ()    # stops whose names may go further away, on any side, to be clear of the lines
    badges_below: tuple = ()  # stations whose end badges go below the name, free or not (Linz's bus map, user 2026-12-22)
    beyond: tuple = ()       # (tram line in TRAM_EXIT, latitude): it runs on past the city limits, down to there, over the
                             # empty page, whose size and scale stay the same (Stubaitalbahn, user 2026-12-24)
    out: str = None         # None for a test map in work/


MAPS = {
    # The S-Bahn alone, on A4 landscape, cropped to the lines, the legend at the
    # bottom left (user, 2026-12-24): the city reaches far up the mountains, and the lines leave that corner empty.
    "s-innsbruck-a4": Spec(sbahn=True, full_legend=True, paper=(297, 210), crop=True, legend_low=True, legend_scale=0.65,
                            legend_drop=65,  # to hide less of the map (user, 2026-12-24)
                            out="output/s-innsbruck-a4.svg"),
    # S-Bahn, trams in red and the Hungerburgbahn in its own colour, on A2 landscape (user, 2026-12-24).
    "s-tram-innsbruck-a2": Spec(sbahn=True, trams=("1", "2", "3", "5", "6", "STB", "HBB"), poster="A2-quer",
                                hints=True, full_legend=True, crop=True, legend_low=True, legend_scale=0.65,  # like the S-Bahn map (user, 2026-12-24)
                                beyond=(("STB", 47.2107),),  # just above the bottom edge
                                names_below=("Bergisel",),  # clear of the 6 beside it (user, 2026-12-25)
                                out="output/s-tram-innsbruck-a2.svg"),
    # With the IVB buses, on A1 landscape (2026-12-25).
    "s-tram-bus-innsbruck-a1": Spec(sbahn=True, trams=("1", "2", "3", "5", "6", "STB", "HBB"), buses=("all",), poster="A1-quer",
                                    hints=True, full_legend=True, crop=True, legend_low=True, legend_scale=0.65,
                                    beyond=(("STB", 47.2120),), names_below=("Bergisel",), names_far=("Mühlauer Brücke",),
                                    out="output/s-tram-bus-innsbruck-a1.svg"),
}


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
