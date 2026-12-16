#!/usr/bin/env python3
"""Draw Vienna's U-Bahn, and more, on an OSM background clipped to the city limits.

Finished maps (from the project folder), one of the names in MAPS:
  python3 -I scripts/build_map.py ubahn assets/osm/<YYYY-MM-DD>          # work/ubahn-wien.svg
  python3 -I scripts/build_map.py schnell assets/osm/<YYYY-MM-DD>        # output/schnellverbindungen-wien.svg
  python3 -I scripts/build_map.py oeffis assets/osm/<YYYY-MM-DD>         # output/oeffis-wien.svg
  python3 -I scripts/build_map.py oeffis-farben assets/osm/<YYYY-MM-DD>  # output/oeffis-wien-farben.svg

ubahn is the five U-Bahn lines alone, to check that the U-Bahn doesn't change.
schnell is the A3 map with the S-Bahn (from extract_sbahn.py) and the Badner
Bahn. oeffis is an A1 page with all tram lines and all names, and oeffis-farben
the same in colour, with every tram line on its own track. On posters, the names
of U-Bahn stations also avoid the tram lines.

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
  python3 -I scripts/build_map.py bus assets/osm/<YYYY-MM-DD>            # output/oeffis-bus-wien.svg (A0)

The steps and settings are in transit/ (settings.py, osm.py, metro.py, trams.py, own.py,
labels.py, page.py ...); this file has the map types and main().

Needs work/lines/<line>.json from extract_line.py. The third argument says how
to draw stretches where two lines run together.
Use parallel for the U-Bahn, whose lines run on separate tracks there. Stretches
with three or more lines are not supported. Later lines are drawn on top,
except at the stations in ON_TOP.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # transit/ (python3 -I leaves the script's folder out)

import json
import math
import re
from dataclasses import dataclass
from html import escape
from itertools import combinations

import numpy as np
from pyproj import Transformer
import shapely
import shapely.affinity
from shapely.geometry import LineString, MultiLineString, Point, box
from shapely.ops import linemerge, substring, unary_union

from transit import settings as S  # the settings that differ between maps (S.PER_MAP)
from transit.colours import darker, lighter, oklab
from transit.geometry import cumulative, flag_runs, heading, moved_point, turn
from transit.labels import abbreviate, font, place_label, place_together, split_name
from transit.metro import centreline, join_shared, stations, tunnel_runs
from transit.osm import (Ways, all_buses, area, background_area, bus_order, cut_at_city, line_order, load,
                         load_sbahn, load_tram, metres, track_level, way)
from transit.own import own_tracks, spread_colours
from transit.page import crop_page, district_numbers, full_legend
from transit.settings import *  # noqa: F403
from transit.trams import (Tracks, around_line, attach, bus_s_top, crossing_stops, ease_join, follow, in_parts,
                           move_beside, tram_stops, tram_route)


@dataclass
class Spec:
    """What a map shows, on which page, and where it goes."""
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
    out: str = None         # None for a test map in work/


MAPS = {
    "ubahn": Spec(out="work/ubahn-wien.svg"),  # U-Bahn only, to check that it doesn't change
    "schnell": Spec(rapid=True, sbahn=True, full_legend=True, crop=True, districts=True, out="output/schnellverbindungen-wien.svg"),
    "oeffis": Spec(trams=tuple(FINAL_TRAMS), sbahn=True, poster="A1", hints=True, full_legend=True, crop=True,
                     districts=True, out="output/oeffis-wien.svg"),
    "oeffis-farben": Spec(trams=tuple(FINAL_TRAMS), sbahn=True, poster="A1", colored=True, full_legend=True, crop=True, districts=True,
                          out="output/oeffis-wien-farben.svg"),
    "bus": Spec(trams=tuple(FINAL_TRAMS), sbahn=True, poster="A0", buses=("all",), hints=True,
                full_legend=True, crop=True, districts=True, out="output/oeffis-bus-wien.svg"),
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


def main():
    spec, osm = parse_args(sys.argv[1:])
    names, mode, trams = list(spec.metro), spec.mode, list(spec.trams)
    buses = all_buses() if spec.buses == ("all",) else list(spec.buses)
    rapid, sbahn, poster = spec.rapid, spec.sbahn, spec.poster is not None
    if rapid:
        S.TRAM_W, S.TRAM_CASING_W = RAPID_BB_W, RAPID_BB_CASING_W
        S.SHORT_GASSE = S.SHORT_PLATZ = True
    # Colours are chosen once the lines are on their own tracks (spread_colours).
    colored = {n: None for n in FINAL_TRAMS if n != "BB"} if spec.colored else {}
    page_mm, zoom, frame_scale = POSTERS[spec.poster] if poster else (None, 1, 1)
    if colored:  # every line on its own track, so they're thinner
        S.TRAM_W, S.TRAM_CASING_W = OWN_W, OWN_CASING_W
    if poster:
        S.TRAM_END_SIZE, S.TRAM_NAME_SIZE, S.TRAM_NUMBER_SIZE = POSTER_TRAM_SIZES
        S.SHORT_GASSE = True
    # A larger map needs less smoothing, and lines have to be closer to overlap.
    S.PX_PER_M, S.SMOOTH, S.BESIDE_DIST = S.PX_PER_M * zoom, S.SMOOTH / zoom, S.BESIDE_DIST / zoom
    if len(names) > 1 and mode not in ("stripes", "parallel"):
        sys.exit("Several lines need a last argument: stripes or parallel")
    data = {n: json.loads(Path(f"work/lines/{n}.json").read_text()) for n in names}
    color = {n: data[n]["color"] for n in names}
    tint = {n: "#" + "".join(f"{round(int(c[i:i + 2], 16) * .5 + 255 * .5):02x}" for i in (1, 3, 5))
            for n, c in color.items()}

    city = area(load(osm, "boundary")[0])
    if city.is_empty:
        sys.exit("The city boundary is not closed")
    x0, y0, x1, y1 = city.bounds
    width, height = (round((b - a) * S.PX_PER_M + 2 * MARGIN) for a, b in ((x0, x1), (y0, y1)))

    left, upper_edge, paper = MARGIN, MARGIN, f'width="{width}" height="{height}"'
    if poster:  # centre the city on the page
        page = max(width / page_mm[0], height / page_mm[1])  # px per mm
        page_w, page_h = (round(page * mm) for mm in page_mm)
        left, upper_edge = left + (page_w - width) / 2, upper_edge + (page_h - height) / 2
        width, height, paper = page_w, page_h, f'width="{page_mm[0]}mm" height="{page_mm[1]}mm"'

    def px(p):
        return (p[0] - x0) * S.PX_PER_M + left, (y1 - p[1]) * S.PX_PER_M + upper_edge

    def path(geom):
        out = []
        for g in getattr(geom, "geoms", [geom]):
            if g.is_empty:
                continue
            rings = [g.exterior, *g.interiors] if g.geom_type == "Polygon" else [g]
            for r in rings:
                pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in map(px, r.coords))
                out.append("M" + pts + ("Z" if g.geom_type == "Polygon" else ""))
        return "".join(out)

    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" {paper} '
           f'viewBox="0 0 {width} {height}" font-family="\'{FONT}\', Ubuntu, sans-serif">',
           f'<rect width="100%" height="100%" fill="{OUTSIDE}"/>',
           '<g id="background" fill-rule="evenodd" stroke-linejoin="round" stroke-linecap="round">',
           f'<path d="{path(city.simplify(5 / zoom))}" fill="{BASE}"/>']
    svg.append(f'<path d="{path(background_area(osm, "green", city, 20000 / zoom**2, 8 / zoom))}" fill="{GREEN}"/>')
    svg.append(f'<path d="{path(background_area(osm, "water", city, 5000 / zoom**2, 5 / zoom))}" fill="{WATER}"/>')
    by_class = {}
    for e in load(osm, "roads"):
        if len(way(e)) >= 2 and e["tags"].get("tunnel") != "yes":
            by_class.setdefault(e["tags"]["highway"], []).append(LineString(way(e)))
    drawn = []
    for cls, w in ROADS:
        merged = unary_union(by_class.get(cls, [])).intersection(city)
        parts = [g for g in getattr(merged, "geoms", [merged]) if g.geom_type == "LineString"]
        drawn.append((path(linemerge(MultiLineString(parts)).simplify(5 / zoom)), w))
    for d, w in drawn:
        svg.append(f'<path d="{d}" fill="none" stroke="#d9d4cc" stroke-width="{w + 1:.1f}"/>')
    for d, w in drawn:
        svg.append(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="{w}"/>')
    districts = []
    if spec.districts:  # the lines between districts, thinner than the city's (user, 2026-12-16)
        districts = [(int(e["tags"]["ref"]), area(e).intersection(city)) for e in load(osm, "districts")]
        inner = unary_union([d.boundary for _, d in districts]).difference(city.boundary.buffer(1))
        svg.append(f'<path d="{path(inner.simplify(5 / zoom))}" fill="none" stroke="{DISTRICT_COLOR}" '
                   f'stroke-width="{DISTRICT_W}" stroke-linejoin="round"/>')
    svg.append(f'<path d="{path(city.simplify(5 / zoom))}" fill="none" stroke="#b48ad0" stroke-width="2.5"/></g>')
    numbers_at = len(svg)  # district numbers go here, under the lines, once these are drawn

    # Tunnels and stations are matched to the real routes, then moved along
    # with the lines where those are shifted.
    real, report = {}, []
    for n in names:
        real[n], shift = centreline(data[n])
        report.append(f"{n}: {real[n].length:.0f} m, smoothing moved it by up to {shift:.1f} m")
    beside = []
    for na, nb, stop in BESIDE if mode == "parallel" else []:
        if na in real and nb in real:
            pos = next(pos for pos, s, _ in stations(data[na], real[na]) if s == stop)
            beside.append(({na, nb}, real[na].interpolate(pos)))
    lines, convert, shared = join_shared(real, mode, beside)
    tunnels, stops = {}, {}
    for n in names:
        runs, unmatched = tunnel_runs(osm, n, real[n])
        tunnels[n] = [(convert(n, a), convert(n, b)) for a, b, tunnel in runs if tunnel]
        found = stations(data[n], real[n])
        stops[n] = [(convert(n, pos), stop) for pos, stop, _ in found]
        report += [f"{n}: {len(found)} stations, up to {max(s[2] for s in found):.1f} m from the line; "
                   f"{unmatched:.0f} m without an OSM track",
                   "  " + " – ".join(s[1] for s in found),
                   f"  tunnels: {[(round(a), round(b)) for a, b in tunnels[n]]}"]

    def stroke(n, a, b, cap, inset=0):
        # inset (m) makes the outline shorter than the colour, which hides the seam
        # where a piece is drawn again on top of its own line.
        line = lines[n]
        part = path(substring(line, a, b))
        outline = path(substring(line, a + inset, b - inset))
        svg.append(f'<path d="{outline}" stroke="{CASING[n]}" stroke-width="{CASING_W}" stroke-linecap="{cap}"/>')
        svg.append(f'<path d="{part}" stroke="{color[n]}" stroke-width="{LINE_W}" stroke-linecap="{cap}"/>')
        for c, d in tunnels[n]:
            if min(b, d) > max(a, c):
                svg.append(f'<path d="{path(substring(line, max(a, c), min(b, d)))}" '
                           f'stroke="{tint[n]}" stroke-width="{LINE_W}"/>')

    def on_top(upper, lower, stop):
        """The piece of upper to draw again, around its crossing with lower near the station."""
        line, other = lines[upper], lines[lower]
        station = line.interpolate(next(pos for pos, s in stops[upper] if s == stop))
        crossings = line.intersection(other)
        points = [g.centroid for g in getattr(crossings, "geoms", [crossings]) if not g.is_empty]
        crossing = min(points, key=station.distance, default=None)
        if crossing is None or crossing.distance(station) > 300:
            sys.exit(f"{upper} and {lower} don't cross near {stop}")
        a = b = line.project(crossing)
        clear = (CASING_W + 1) / S.PX_PER_M
        while a > 0 and line.interpolate(a).distance(other) < clear:
            a -= STEP
        while b < line.length and line.interpolate(b).distance(other) < clear:
            b += STEP
        return max(a, 0), min(b, line.length)

    redrawn = []
    for n in names:
        line = lines[n]
        # With stripes, later lines appear as dashes on top of the earlier line.
        gaps = sorted(r[n] for r in shared if n in r and n != next(iter(r))) if mode == "stripes" else []
        edges = [0, *(v for g in gaps for v in g), line.length]
        svg.append(f'<g id="{n}" fill="none" stroke-linejoin="round">')
        for a, b in zip(edges[::2], edges[1::2]):
            stroke(n, a, b, "butt" if gaps else "round")
        for a, b in gaps:
            count = 2 * max(1, round((b - a) * S.PX_PER_M / DASH / 2)) + 1
            dash = (b - a) / count
            for j in range(1, count, 2):
                s, e = a + j * dash, a + (j + 1) * dash
                shade = tint[n] if any(c <= (s + e) / 2 <= d for c, d in tunnels[n]) else color[n]
                svg.append(f'<path d="{path(substring(line, s, e))}" stroke="{shade}" stroke-width="{LINE_W}"/>')
        svg.append("</g>")
        for upper, lower, stop in ON_TOP:
            if lower == n and upper in names[:names.index(n)]:
                a, b = on_top(upper, lower, stop)
                redrawn.append(f"{upper} over {lower} at {stop}: {round(a)}-{round(b)} m")
                svg.append(f'<g id="{upper}-{stop}" fill="none" stroke-linejoin="round">')
                stroke(upper, a, b, "butt", inset=2 / S.PX_PER_M)
                svg.append("</g>")

    # S-Bahn and Badner Bahn (`schnell`), above the U-Bahn. Where OSM says a line
    # that's drawn below is higher at a crossing, a piece of it is drawn again on top.
    s_lines, bb_pieces, bb_parts, rapid_stops, rapid_exits, closure, closure_at = {}, [], [], [], [], None, None
    if sbahn:
        earlier = []
        for n in S_LINES:
            v = load_sbahn(n, city)
            drawn, moved = move_beside(v["line"], lines, CASING_W)
            v["real"], v["drawn"] = follow((v["line"], drawn), [(q, S_SHARED) for q in earlier], S_SHARED_MIN)
            if n in S_FOLLOW:  # the user's corridors, on tracks further apart
                m, limit, between = S_FOLLOW[n]
                at = sorted(pos for pos, name, _ in v["stops"] if name in between)
                v["drawn"] = follow((v["real"], v["drawn"]), [((s_lines[m]["real"], s_lines[m]["drawn"]), limit)],
                                    S_SHARED_MIN, S_BLUE_BRIDGE, S_BLUE_FADE, (at[0], at[-1]))[1]
                if n in S_EASE:  # curve into the other line where it joins it
                    stop, length = S_EASE[n]
                    pos = next(pos for pos, name, _ in v["stops"] if name == stop)
                    cum_r, cum_d = cumulative(v["real"]), cumulative(v["drawn"])
                    j = float(np.interp(pos, cum_r, cum_d))
                    own = 1 if at[-1] <= pos + 1 else -1  # which side of the station has its own track
                    v["drawn"] = ease_join(v["drawn"], *sorted((j, j + own * length)))
            if n not in S_COLOR:  # blue lines on tracks side by side: one blue line (user)
                blue_before = [(q, S_SHARED_BLUE) for m, q in zip(s_lines, earlier) if m not in S_COLOR]
                v["drawn"] = follow((v["real"], v["drawn"]), blue_before, S_SHARED_MIN, S_BLUE_BRIDGE, S_BLUE_FADE)[1]
            if n in STAMM_LINES:  # also short stretches, where the relations end differently (Praterstern)
                v["drawn"] = follow((v["real"], v["drawn"]), [(earlier[0], S_SHARED)], STAMM_MIN)[1]
            earlier.append((v["real"], v["drawn"]))
            v["color"] = color[n] = S_COLOR.get(n, S_BLUE)
            s_lines[n] = v
            report.append(f"{n}: {v['drawn'].length:.0f} m, stops up to {max(s[2] for s in v['stops']):.1f} m "
                          f"from the line, leaves the city towards {[x for x in v['exits'] if x] or 'none'}, "
                          f"moved: {moved or 'none'}, pieces in the city: {v['pieces']}")
            report.append("  " + " – ".join(s[1] for s in v["stops"]))
        # Only closed where no line runs as usual: where the routes end before the
        # gap, the relations differ a little (some end on a siding).
        open_parts = unary_union([substring(v["real"], a, b) for v in s_lines.values()
                                  for a, b in flag_runs(cumulative(v["real"]), [not f[2] for f in v["flags"]])])
        for n, v in s_lines.items():
            cum_d = cumulative(v["drawn"])
            shut = [f[2] and Point(q).distance(open_parts) > S_APART for q, f in zip(v["real"].coords, v["flags"])]
            v["tunnels"] = flag_runs(cum_d, [f[0] for f in v["flags"]], MIN_RUN)
            v["closed"] = flag_runs(cum_d, shut)
            report.append(f"  {n} tunnels: {[(round(a), round(b)) for a, b in v['tunnels']]}, "
                          f"closed: {[(round(a), round(b)) for a, b in v['closed']] or 'none'}")
            for k, (pos, name, _) in enumerate(v["stops"]):
                end = n != "S" and ((k == 0 and not v["exits"][0]) or (k == len(v["stops"]) - 1 and not v["exits"][1]))
                rapid_stops.append((name, moved_point((v["real"], v["drawn"]), pos), n, end))
            for at, dest in zip((0, -1), v["exits"]):
                if dest and n != "S":
                    rapid_exits.append((Point(v["drawn"].coords[at]), n, dest))

        rails = Tracks(osm)
    if rapid:  # on A1, the Badner Bahn is drawn with the trams
        bb = load_tram("BB")
        bb_line, branches, loops = tram_route(bb, rails, "BB")
        drawn, moved = move_beside(bb_line, {**lines, **{n: v["drawn"] for n, v in s_lines.items()}})
        bb_pieces, bb_flags = [(bb_line, drawn)], [None]
        for b in branches:
            bb_pieces.append((b, attach(b, drawn)))
            bb_flags.append(None)
        for loop, tunnel, _, stop in loops:
            bb_pieces.append((loop, attach(loop, drawn, True)))
            bb_flags.append(tunnel)
        bb_parts = [in_parts(q, rails, f) for q, f in zip(bb_pieces, bb_flags)]
        color["BB"] = BB_COLOR
        report.append(f"BB: {drawn.length:.0f} m, separate direction: {[round(b.length) for b in branches]} m, "
                      f"loops: {[f'{stop} {g.length:.0f} m' for g, _, _, stop in loops]}, moved: {moved or 'none'}, "
                      f"tunnels: {[round(g.length) for v in bb_parts for g, t in v if t] or 'none'} m")
        bb_ends = {d["stops"][k]["name"] for d in bb["directions"].values() for k in (0, -1)}
        for name, q in tram_stops(bb, bb_pieces):
            if name == CUT["BB"]:
                rapid_exits.append((q, "BB", CUT_LABEL["BB"].split(" nach ")[-1]))
            rapid_stops.append((name, q, "BB", name in bb_ends and name != CUT["BB"]))
    if sbahn:

        def s_stroke(n, a, b, cap, inset=0, skip=()):
            """Draw S-Bahn line n from a to b: outline, colour (not in skip), tunnels, closure."""
            v = s_lines[n]
            g, c = v["drawn"], v["color"]
            svg.append(f'<path d="{path(substring(g, a + inset, b - inset))}" stroke="{darker(c)}" '
                       f'stroke-width="{CASING_W}" stroke-linecap="{cap}"/>')
            edges = [a, *(x for s, e in skip for x in (max(s, a), min(e, b)) if min(e, b) > max(s, a)), b]
            for s, e in zip(edges[::2], edges[1::2]):
                svg.append(f'<path d="{path(substring(g, s, e))}" stroke="{c}" stroke-width="{LINE_W}" '
                           f'stroke-linecap="{cap if (s, e) == (a, b) else "butt"}"/>')
            for s, e in v["tunnels"]:
                if min(b, e) > max(a, s):
                    svg.append(f'<path d="{path(substring(g, max(a, s), min(b, e)))}" stroke="{lighter(c)}" '
                               f'stroke-width="{LINE_W}"/>')

        def closed_part(g):
            d = path(g)
            return (f'<path d="{d}" stroke="#000" stroke-width="{CASING_W}"/>'
                    f'<path d="{d}" stroke="{CLOSED_FILL}" stroke-width="{LINE_W}"/>'
                    f'<path d="{d}" stroke="#000" stroke-width="{LINE_W}" stroke-dasharray="{CLOSED_DASH}"/>')

        # Blue lines first, then the green and the pink one on top. Where S45 shares
        # track with a blue line, it's striped.
        order_s = sorted(s_lines, key=lambda n: (n in S_COLOR, n == "S"))
        blue = unary_union([v["drawn"] for n, v in s_lines.items() if n not in S_COLOR])
        stripes = {}
        for n in S_COLOR:
            g, runs = s_lines[n]["drawn"], []
            k = max(round(g.length / 5), 1)
            for i in range(k):
                same = g.interpolate((i + 0.5) / k, normalized=True).distance(blue) < 2.5
                if runs and runs[-1][2] == same:
                    runs[-1][1] = (i + 1) / k * g.length
                else:
                    runs.append([i / k * g.length, (i + 1) / k * g.length, same])
            stripes[n] = [(a, b) for a, b, same in runs if same and b - a >= 100] if n == "S45" else []
            report.append(f"{n} on the same path as a blue line: {[(round(a), round(b)) for a, b, s in runs if s and b - a >= 20] or 'none'}"
                          + (" (striped)" if stripes[n] else ""))
        svg.append('<g id="s-bahn" fill="none" stroke-linejoin="round">')
        for n in order_s:
            g = s_lines[n]["drawn"]
            svg.append(f'<path d="{path(g)}" stroke="{darker(s_lines[n]["color"])}" stroke-width="{CASING_W}" '
                       'stroke-linecap="round"/>')
        for n in order_s:
            v = s_lines[n]
            before = len(svg)
            s_stroke(n, 0, v["drawn"].length, "round", skip=stripes.get(n, ()))
            del svg[before]  # the outline is already there
            for a, b in stripes.get(n, ()):
                count = 2 * max(1, round((b - a) * S.PX_PER_M / DASH / 2)) + 1
                dash = (b - a) / count
                for j in range(1, count, 2):
                    svg.append(f'<path d="{path(substring(v["drawn"], a + j * dash, a + (j + 1) * dash))}" '
                               f'stroke="{v["color"]}" stroke-width="{LINE_W}"/>')
        # Lines on the same track are on almost the same path: draw each closed stretch
        # once, or the dashes of several lines would run into each other.
        closure = []
        for n in S_LINES:
            for a, b in s_lines[n]["closed"]:
                g = substring(s_lines[n]["drawn"], a, b)
                if closure:
                    g = g.difference(unary_union(closure).buffer(3))
                closure += [q for q in getattr(g, "geoms", [g]) if q.length > CLOSED_MIN]
        closure = linemerge(unary_union(closure)) if closure else LineString()
        if not closure.is_empty:
            svg.append(closed_part(closure))
        report.append(f"closed: {[round(g.length) for g in getattr(closure, 'geoms', [closure])]} m")
        svg.append('</g><g id="badner-bahn" fill="none" stroke-linejoin="round">')
        for layer in (True, False):  # tunnels first
            outlines, fills = [], []
            for v in bb_parts:
                cap = "round" if len(v) == 1 else "butt"
                for g, tunnel in v:
                    if tunnel == layer:
                        outlines.append(f'<path d="{path(g)}" stroke="{BB_CASING}" stroke-width="{S.TRAM_CASING_W}" '
                                        f'stroke-linecap="{cap}"/>')
                        fills.append(f'<path d="{path(g)}" stroke="{lighter(BB_COLOR) if tunnel else BB_COLOR}" '
                                     f'stroke-width="{S.TRAM_W}" stroke-linecap="{cap}"/>')
            svg += outlines + fills
        svg.append("</g>")

        # Crossings: U-Bahn below S-Bahn below Badner Bahn, unless OSM's tracks say otherwise.
        u_tracks = [(LineString(way(e)), e["tags"]) for e in load(osm, "subway") if len(way(e)) >= 2]

        def u_level(m, q):
            return track_level(min((t for t in u_tracks if m in (t[1].get("ref"), t[1].get("name"))),
                                   key=lambda t: t[0].distance(q))[1])

        def s_level(n, q):
            xy = np.array(s_lines[n]["drawn"].coords)
            return s_lines[n]["flags"][int(np.argmin(np.hypot(*(xy - [q.x, q.y]).T)))][1]

        def bb_level(q):
            return track_level(rails.edges[int(rails.tree.nearest(q))][2])

        def around(g, q, other, clear):
            pos = g.project(q)
            a = b = pos
            while pos - a < 300 and a > 0 and g.interpolate(a).distance(other) < clear:
                a -= STEP
            while b - pos < 300 and b < g.length and g.interpolate(b).distance(other) < clear:
                b += STEP
            return max(a, 0), min(b, g.length)

        def meets(g1, g2):
            x = g1.intersection(g2)
            return [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]

        raise_u, raise_s, seen_x = [], [], set()
        bb_drawn = [g for _, g in bb_pieces]
        pairs = ([(("U", m), ("S", n), v["drawn"]) for m in names for n, v in s_lines.items()]
                 + [(("U", m), ("BB", "BB"), g) for m in names for g in bb_drawn]
                 + [(("S", n), ("BB", "BB"), g) for n in s_lines for g in bb_drawn])
        for (kind, low), (_, high), g_high in pairs:
            g_low = lines[low] if kind == "U" else s_lines[low]["drawn"]
            for q in meets(g_low, g_high):
                key = (kind, round(q.x / 30), round(q.y / 30))
                if key in seen_x:
                    continue
                seen_x.add(key)
                lo = u_level(low, q) if kind == "U" else s_level(low, q)
                hi = s_level(high, q) if high != "BB" else bb_level(q)
                clear = ((CASING_W + (CASING_W if high != "BB" else S.TRAM_CASING_W)) / 2 + 1) / S.PX_PER_M
                if lo > hi:
                    (raise_u if kind == "U" else raise_s).append((low, *around(g_low, q, g_high, clear)))
                near = min(stops[low], key=lambda s: abs(s[0] - lines[low].project(q)))[1] if kind == "U" else \
                    min(s_lines[low]["stops"], key=lambda s: abs(s[0] - s_lines[low]["real"].project(q)), default=(0, "?"))[1]
                report.append(f"  crossing: {low} ({lo}) and {high} ({hi}) near {near}: "
                              + (f"{low} drawn above" if lo > hi else f"{high} above" if lo < hi else f"SAME LEVEL, {high} above"))
        svg.append('<g id="raised-rapid" fill="none" stroke-linejoin="round">')
        for m, a, b in raise_u:
            stroke(m, a, b, "butt", inset=2 / S.PX_PER_M)
        for n, a, b in raise_s:
            s_stroke(n, a, b, "butt", inset=2 / S.PX_PER_M)
            for s, e in s_lines[n]["closed"]:
                if min(b, e) > max(a, s):
                    svg.append(closed_part(substring(s_lines[n]["drawn"], max(a, s), min(b, e))))
        svg.append("</g>")
        closure_at = len(svg)

    # Trams go above the U-Bahn lines, except where those are on a bridge, and
    # always below the U-Bahn's stations and labels.
    tram_data = {n: load_tram(n) for n in trams}
    tram_lines, tram_flags, tram_points, tram_ends, raised, raised_s, seen = {}, {}, [], {}, [], [], set()
    def crossings(n, pieces):
        """Where tram n crosses the U-Bahn: above it, or below where the U-Bahn is on a bridge."""
        for m in names:
            for _, g in pieces:
                x = g.intersection(lines[m])
                for q in [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]:
                    pos = lines[m].project(q)
                    near = min(stops[m], key=lambda s: abs(s[0] - pos))[1]
                    tags = min((v for v in tracks if m in (v[1].get("ref"), v[1].get("name"))),
                               key=lambda v: v[0].distance(q))[1]
                    if "bridge" in tags:
                        a = b = pos
                        clear = ((CASING_W + S.TRAM_CASING_W) / 2 + 1) / S.PX_PER_M
                        while pos - a < 200 and lines[m].interpolate(a).distance(g) < clear:
                            a -= STEP
                        while b - pos < 200 and lines[m].interpolate(b).distance(g) < clear:
                            b += STEP
                        raised.append((m, max(a, 0), min(b, lines[m].length)))
                    where = ("U-Bahn on bridge, drawn above" if "bridge" in tags else
                             "U-Bahn in tunnel, tram above" if tags.get("tunnel") == "yes" else
                             "U-Bahn NEITHER on bridge NOR in tunnel, tram above")
                    if (n, m, near, where) not in seen:
                        seen.add((n, m, near, where))
                        report.append(f"  crossing: {n} and {m} near {near}: {where}")
        # The S-Bahn: trams are above it, unless OSM says it's higher. Lines on one
        # path are checked once.
        for m, v in s_lines.items():
            for _, g in pieces:
                x = g.intersection(v["drawn"])
                for q in [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]:
                    key = (n, round(q.x / 30), round(q.y / 30))
                    if key in seen:
                        continue
                    seen.add(key)
                    xy = np.array(v["drawn"].coords)
                    high = v["flags"][int(np.argmin(np.hypot(*(xy - [q.x, q.y]).T)))][1]
                    low = track_level(rails.edges[int(rails.tree.nearest(q))][2])
                    near = min(v["stops"], key=lambda s: abs(s[0] - v["real"].project(q)), default=(0, "?"))[1]
                    user = TRAM_CROSSING.get((n, m, near))
                    if user == "S" if user else high > low:
                        pos = v["drawn"].project(q)
                        a = b = pos
                        clear = ((CASING_W + S.TRAM_CASING_W) / 2 + 1) / S.PX_PER_M
                        while pos - a < 200 and a > 0 and v["drawn"].interpolate(a).distance(g) < clear:
                            a -= STEP
                        while b - pos < 200 and b < v["drawn"].length and v["drawn"].interpolate(b).distance(g) < clear:
                            b += STEP
                        raised_s.append((m, max(a, 0), min(b, v["drawn"].length)))
                    where = (f"{'tram' if user == 'tram' else m} above (user; OSM: {m} {high}, tram {low}; at %.0f, %.0f px)" % px((q.x, q.y)) if user else
                             f"{m} higher ({high} over {low}), drawn above" if high > low else
                             f"tram higher ({low} over {high}), tram above" if low > high else
                             f"SAME LEVEL ({low}), tram above")
                    report.append(f"  crossing: {n} and {m} near {near}: {where}")

    loops_drawn, loops_open = 0, []
    if trams:
        tracks = [(LineString(way(e)), e["tags"]) for e in load(osm, "subway") if len(way(e)) >= 2]
        rails = Tracks(osm)
    for n in trams:
        before = [(piece, flags is None) for m in tram_lines for piece, flags in zip(tram_lines[m], tram_flags[m])]
        line, branches, loops = tram_route(tram_data[n], rails, n)
        drawn, moved = move_beside(line, {**lines, **{m: v["drawn"] for m, v in s_lines.items()}})
        # Loops follow single tracks, so they have to be closer to count as the same track.
        main_piece = follow((line, drawn), [(q, TRAM_APART if is_line else 8) for q, is_line in before])
        pieces, flags = [main_piece], [None]
        for b in branches:
            real_b, drawn_b = follow((b, b), [(q, TRAM_APART if is_line else 8) for q, is_line in before])
            pieces.append((real_b, attach(drawn_b, main_piece[1])))
            flags.append(None)
        for loop, tunnel, on_tracks, stop in loops:
            real_l, drawn_l = follow((loop, loop), [(q, 8) for q, is_line in before if is_line])
            pieces.append((real_l, attach(drawn_l, main_piece[1], True)))
            flags.append(tunnel)
            loops_drawn += 1
            if not on_tracks:
                loops_open.append(f"{n} {stop}")
        tram_lines[n], tram_flags[n] = pieces, flags
        for d in ("0", "1"):
            names_d = [s["name"] for s in tram_data[n]["directions"][d]["stops"]]
            for s in (names_d[0], names_d[-1]):
                if n not in tram_ends.setdefault(s, []):
                    tram_ends[s].append(n)
        # Stops on track shared with an earlier line use its marker.
        for s, q in tram_stops(tram_data[n], pieces):
            if not any(s == s2 and q.distance(q2) < 60 and min(g.distance(q2) for _, g in pieces) < 5
                       for s2, q2, _ in tram_points):
                tram_points.append((s, q, n))
        report.append(f"tram {n}: {main_piece[1].length:.0f} m, separate direction: {[round(b.length) for b in branches]} m, "
                      f"loops: {[f'{stop} {g.length:.0f}' for g, _, _, stop in loops]} m, moved: {moved or 'none'}")
        if not colored:
            crossings(n, pieces)
    tram_marks = [[q] for _, q, _ in tram_points]  # the points that each stop marker joins
    if colored and trams:
        tram_lines, tram_flags, beside, together, stop_points, twice = own_tracks(tram_lines, tram_flags, trams,
                                                                              {**lines, **{m: v["drawn"] for m, v in s_lines.items()}})
        stop_names = {n: {s["name"] for d in tram_data[n]["directions"].values() for s in d["stops"]} for n in trams}
        tram_marks = [stop_points(n, q, {m for m in trams if s in stop_names[m]}) or [q] for s, q, n in tram_points]
        ends_of = [max(combinations(v, 2), key=lambda pq: pq[0].distance(pq[1])) if len(v) > 1 else (v[0], v[0])
                   for v in tram_marks]
        tram_marks = [[a, b] if a.distance(b) > 0.5 else [a] for a, b in ends_of]
        tram_points = [(s, Point((a.x + b.x) / 2, (a.y + b.y) / 2), n) for (s, _, n), (a, b) in zip(tram_points, ends_of)]
        colored, pairs, same = spread_colours(beside, together, [n for n in trams if n != "BB"], OWN_PALETTE,
                                              {"BB": BB_COLOR})
        counts = {c: sorted((n for n in colored if colored[n] == c), key=line_order) for c in OWN_PALETTE}
        report.append(f"own tracks: {len(pairs)} pairs side by side, colours: {counts}, "
                      f"same colour on shared track: {same or 'none'}")
        report.append(f"lines that cross twice within {OWN_TWICE} m: {twice or 'none'}")
        report.append(f"  longest side by side: {sorted(((round(m), '/'.join(sorted(p))) for p, m in beside.items()), reverse=True)[:12]}")
        for n in trams:
            crossings(n, tram_lines[n])

    # Buses: above the U-Bahn and S-Bahn, unless those are on a bridge, and below the
    # trams. Like trams, but without turning loops. Lines on the same street share one path.
    bus_lines, bus_points, bus_ends, bus_at, bus_data, bus_end_at = {}, [], {}, {}, {}, {}
    if buses:
        u_tracks = [(LineString(way(e)), e["tags"]) for e in load(osm, "subway") if len(way(e)) >= 2]
        below, under = {**lines, **{m: v["drawn"] for m, v in s_lines.items()}}, {}
        for m in trams:
            for k, (_, g) in enumerate(tram_lines[m]):
                below[f"{m}/{k}"], under[f"{m}/{k}"] = g, S.TRAM_CASING_W
        earlier, bus_moved, bus_x = [], {}, {"U-Bahn bridge": [], "S-Bahn on top": [], "bus on top": [],
                                             "decided by the user": [], "unclear, bus on top": []}
        rail_ways, road_ways = Ways(osm, "rail"), Ways(osm, "roads")
        bus_seen = set()  # each crossing once; lines on one path come in the order of S_LINES, the Stammstrecke first
        far_out = []
        for n in buses:
            data_n = bus_data[n] = load_tram(n)
            color[n] = BUS_COLOR
            if n in BUS_EXIT:
                cut = cut_at_city(data_n, city)
            else:
                cut = {d: (False, False) for d in data_n["directions"]}
                far = [s["name"] for v in data_n["directions"].values() for s in v["stops"]
                       if Point(metres([(s["lon"], s["lat"])])[0]).distance(city) > BUS_OUTSIDE]
                if far:
                    far_out.append(f"{n}: {sorted(set(far))}")
            line, branches, _ = tram_route(data_n, None, n)
            drawn, moved = move_beside(line, below, BUS_CASING_W, under, BUS_BESIDE_MIN)
            pieces = [follow((line, drawn), [(q, TRAM_APART) for q in earlier])]
            for b in branches:
                real_b, drawn_b = follow((b, b), [(q, TRAM_APART) for q in earlier])
                pieces.append((real_b, attach(drawn_b, pieces[0][1])))
            bus_lines[n] = pieces
            earlier += pieces
            if moved:
                bus_moved[n] = moved
            for d, v in data_n["directions"].items():
                for k, s in ((0, v["stops"][0]["name"]), (1, v["stops"][-1]["name"])):
                    if not cut[d][k] and n not in bus_ends.setdefault(s, []):
                        bus_ends[s].append(n)
                    if cut[d][k] and d == "0":  # where it leaves the city
                        tip = Point(v["line"].coords[-k])
                        main = pieces[0][1]
                        rapid_exits.append((main.interpolate(main.project(tip)), n, BUS_EXIT[n]))
            # Stops on a path shared with an earlier line use its dot.
            for s, q in tram_stops(data_n, pieces, BUS_STOP_MERGE):
                if not any(q.distance(q2) < 60 and min(g.distance(q2) for _, g in pieces) < 5
                           for q2 in bus_at.get(s, ())):
                    bus_points.append((s, q, n))
                    bus_at.setdefault(s, []).append(q)
            # Each end's own dot: the one with its name closest to where the line really ends there.
            for d, v in data_n["directions"].items():
                for k, stop in ((0, v["stops"][0]), (1, v["stops"][-1])):
                    if not cut[d][k] and stop["name"] in bus_at:
                        real = Point(metres([(stop["lon"], stop["lat"])])[0])
                        bus_end_at.setdefault((n, stop["name"]), min(bus_at[stop["name"]], key=real.distance))
            # Crossings: the U-Bahn is drawn again on top where it's on a bridge, and the
            # S-Bahn where OSM says it's higher than the street (bridge or layer).
            for real_g, g in pieces:
                for m in names:
                    x = g.intersection(lines[m])
                    for q in [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]:
                        tags = min((v for v in u_tracks if m in (v[1].get("ref"), v[1].get("name"))),
                                   key=lambda v: v[0].distance(q))[1]
                        if "bridge" in tags:
                            raised.append((m, *around_line(lines[m], q, g, BUS_CASING_W)))
                            bus_x["U-Bahn bridge"].append(f"{n}/{m}")
                for m, v in s_lines.items():
                    x = g.intersection(v["drawn"])
                    for q in [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]:
                        key = (round(q.x / 30), round(q.y / 30))
                        if key in bus_seen:
                            continue
                        bus_seen.add(key)
                        # Decide on the real routes, at their crossing closest to this one. It can be
                        # with another S-Bahn line on the same drawn path, and where the S-Bahn's path
                        # is moved, some way off: 15A's drawn crossing near Simmering is 200 m from
                        # the real one at Grillgasse (S60), and 300 m from the one with S80.
                        real_x = []
                        for v2 in s_lines.values():
                            xr = real_g.intersection(v2["real"])
                            real_x += [] if xr.is_empty else [(c.centroid, v2) for c in getattr(xr, "geoms", [xr])]
                        qr, vr = min(real_x, key=lambda c: q.distance(c[0]), default=(q, v))
                        qr, vr = (qr, vr) if qr.distance(q) < 250 else (q, v)
                        xy = np.array(vr["real"].coords)
                        high = vr["flags"][int(np.argmin(np.hypot(*(xy - [qr.x, qr.y]).T)))][1]
                        near = min(vr["stops"], key=lambda s: abs(s[0] - vr["real"].project(qr)), default=(0, "?"))[1]
                        top, why = bus_s_top(qr, vr["real"], real_g, high, rail_ways, road_ways)
                        if top is None and (n, near) in BUS_CROSSING:
                            top, why = BUS_CROSSING[n, near], "user"
                        if top == "S":
                            raised_s.append((m, *around_line(v["drawn"], q, g, BUS_CASING_W)))
                        group = ("decided by the user" if why == "user" else "unclear, bus on top" if top is None
                                 else "S-Bahn on top" if top == "S" else "bus on top")
                        at = "" if top else " at {1:.5f},{0:.5f}".format(*Transformer.from_crs(31256, 4326, always_xy=True).transform(qr.x, qr.y))
                        bus_x[group].append(f"{n}/{m} near {near}" + (f" ({why})" if top else at))
        report.append(f"buses: {len(buses)} lines, {len(bus_points)} stops, {len(bus_ends)} end names")
        report.append(f"  separate directions: { {n: [round(g.length) for _, g in v[1:]] for n, v in bus_lines.items() if len(v) > 1} }")
        report.append(f"  moved beside other lines: {bus_moved or 'none'}")
        report.append(f"  stops more than {BUS_OUTSIDE} m outside the city, not in BUS_EXIT: {far_out or 'none'}")
        for k, v in bus_x.items():
            report.append(f"  bus crossings, {k} ({len(v)}): {v if k in ('decided by the user', 'unclear, bus on top') else len(v)}")
        svg.append('<g id="buses" fill="none" stroke-linejoin="round" stroke-linecap="round">')
        bus_paths = [path(g) for pieces in bus_lines.values() for _, g in pieces]
        svg += [f'<path d="{d}" stroke="{BUS_CASING}" stroke-width="{BUS_CASING_W}"/>' for d in bus_paths]
        svg += [f'<path d="{d}" stroke="{BUS_COLOR}" stroke-width="{BUS_W}"/>' for d in bus_paths]
        svg.append(f'</g><g id="bus-stops" fill="#fff" stroke="{BUS_CASING}" stroke-width="1">')
        end_dots = {(q.x, q.y) for q in bus_end_at.values()}  # only where a line really ends, not every stop of that name
        svg += ['<circle cx="{:.1f}" cy="{:.1f}" r="{}"/>'.format(*px((q.x, q.y)), BUS_END_R if (q.x, q.y) in end_dots else BUS_STOP_R)
                for s, q, _ in bus_points]
        svg.append("</g>")
    if trams:
        tram_tint, bb_tint = lighter(TRAM_COLOR), lighter(BB_COLOR)
        all_pieces = [piece for pieces in tram_lines.values() for piece in pieces]
        parts = {n: [in_parts(q, rails, f) for q, f in zip(tram_lines[n], tram_flags[n])] for n in trams}
        for n in trams:
            found = [round(g.length) for v in parts[n] for g, tunnel in v if tunnel]
            if found:
                report.append(f"tram tunnels, {n}: {found} m")
        report.append(f"turning loops: {loops_drawn} drawn, not along OSM's tracks: {loops_open or 'none'}")

        # Stretches where the Badner Bahn and a tram are drawn on the same path.
        red = unary_union([g for n in trams if n != "BB" for _, g in tram_lines[n]])

        def together(g):
            runs, n_ = [], max(round(g.length / 5), 1)
            for i in range(n_):
                same = not red.is_empty and g.interpolate((i + 0.5) / n_, normalized=True).distance(red) < 2.5
                if runs and runs[-1][2] == same:
                    runs[-1][1] = (i + 1) / n_ * g.length
                else:
                    runs.append([i / n_ * g.length, (i + 1) / n_ * g.length, same])
            for run in runs:  # gaps of a few metres come from rounding
                run[2] = run[2] or (run[1] - run[0] < 30 and len(runs) > 1)
            return runs

        # In the colour experiment, every line has its own colour and track (own_tracks).
        line_color = dict(colored, **({"BB": BB_COLOR} if colored and "BB" in trams else {}))

        def dashes(g, a, b, fill):
            count = 2 * max(1, round((b - a) * S.PX_PER_M / BB_DASH / 2)) + 1
            dash = (b - a) / count
            return [f'<path d="{path(substring(g, a + j * dash, a + (j + 1) * dash))}" '
                    f'stroke="{fill}" stroke-width="{S.TRAM_W}"/>' for j in range(1, count, 2)]

        # Tunnels first, so that they never cover tracks above them. In each layer,
        # all outlines come first, so that lines join up. Coloured lines go above red ones.
        svg.append('<g id="trams" fill="none" stroke-linejoin="round">')
        striped = 0
        for layer in (True, False):
            outlines, fills, colour_fills, stripes = [], [], [], []
            for n in trams:
                main_color, casing, light = ((BB_COLOR, BB_CASING, bb_tint) if n == "BB"
                                             else (TRAM_COLOR, TRAM_CASING, tram_tint))
                fill = light if layer else main_color
                for v in parts[n]:
                    cap = "round" if len(v) == 1 else "butt"
                    for g, tunnel in v:
                        if tunnel != layer:
                            continue
                        if n in line_color:
                            c, d = line_color[n], path(g)
                            outlines.append(f'<path d="{d}" stroke="{BB_CASING if n == "BB" else darker(c)}" '
                                            f'stroke-width="{S.TRAM_CASING_W}" stroke-linecap="{cap}"/>')
                            colour_fills.append(f'<path d="{d}" stroke="{lighter(c) if layer else c}" '
                                                f'stroke-width="{S.TRAM_W}" stroke-linecap="{cap}"/>')
                            continue
                        for a, b, same in together(g) if n == "BB" else [(0, g.length, False)]:
                            if same:
                                striped += b - a
                                stripes += dashes(g, a, b, fill)
                            else:
                                d = path(substring(g, a, b))
                                outlines.append(f'<path d="{d}" stroke="{casing}" stroke-width="{S.TRAM_CASING_W}" '
                                                f'stroke-linecap="{cap}"/>')
                                fills.append(f'<path d="{d}" stroke="{fill}" stroke-width="{S.TRAM_W}" '
                                             f'stroke-linecap="{cap}"/>')
            svg += outlines + fills + colour_fills + stripes
        if "BB" in trams and not colored:
            report.append(f"Badner Bahn striped: {striped:.0f} m")
        svg.append('</g><g id="raised" fill="none" stroke-linejoin="round">')
        for m, a, b in raised:
            stroke(m, a, b, "butt", inset=2 / S.PX_PER_M)
        for m, a, b in raised_s:
            s_stroke(m, a, b, "butt", inset=2 / S.PX_PER_M)
            for c, d in s_lines[m]["closed"]:
                if min(b, d) > max(a, c):
                    svg.append(closed_part(substring(s_lines[m]["drawn"], max(a, c), min(b, d))))
        svg.append('</g><g id="tram-stops" fill="#fff" stroke-width="1.2">')
        for (s, q, n), mark in zip(tram_points, tram_marks):
            r = TRAM_END_R if s in tram_ends else TRAM_STOP_R
            if len(mark) == 1:
                svg.append('<circle cx="{:.1f}" cy="{:.1f}" r="{}" stroke="{}"/>'.format(
                    *px((q.x, q.y)), r,
                    BB_CASING if n == "BB" else darker(colored[n]) if n in colored else TRAM_CASING))
            else:  # one bar across all the lines that stop here
                d = "M{:.1f},{:.1f}L{:.1f},{:.1f}".format(*px((mark[0].x, mark[0].y)), *px((mark[1].x, mark[1].y)))
                svg.append(f'<path d="{d}" stroke="#333" stroke-width="{2 * r + 1.2}" stroke-linecap="round"/>'
                           f'<path d="{d}" stroke="#fff" stroke-width="{2 * r - 1.2}" stroke-linecap="round"/>')
        svg.append("</g>")

    # One marker per station name. Lines that stop at different points there
    # share a long marker.
    places = {}
    for n in names:
        for i, (pos, stop) in enumerate(stops[n]):
            place = places.setdefault(stop, {"points": [], "lines": [], "ends": []})
            place["points"].append(px(lines[n].interpolate(pos).coords[0]))
            place["lines"].append(n)
            if i in (0, len(stops[n]) - 1):
                place["ends"].append(n)
    # S-Bahn and Badner Bahn stations use the U-Bahn's marker and name where there is
    # one: with the same name (without "Wien"), or close by with another one.
    merged, bb_dots = [], []
    if sbahn:
        def name_set(s):
            s = abbreviate(s).removeprefix("Wien ").removeprefix("Bahnhof ")
            return {v.strip() for v in (s, *s.split("/"))}

        metro_places, place_names_seen = set(places), set()
        for place in places.values():
            place["names"] = set()
        for name, q, n, end in rapid_stops:
            p = px((q.x, q.y))

            def dist(s):
                return min(math.dist(p, r) for r in places[s]["points"]) / S.PX_PER_M

            same = [s for s in places if (name_set(s) & name_set(name) or name in places[s]["names"]
                                          or RAPID_SAME.get(name) == s) and dist(s) < S_SAME]
            target = min(same, key=dist, default=None)
            if n == "BB":  # its stops are like tram stops: dots, which only share the name
                bb_dots.append((name, q))
                if target is None:
                    continue
            if target is None:
                target = name.removeprefix("Wien ")
                if target in places:
                    sys.exit(f"Two stations called {target}, {dist(target):.0f} m apart")
                places[target] = {"points": [], "lines": [], "ends": [], "names": set()}
            elif target in metro_places and not name_set(target) & name_set(name) and name not in place_names_seen:
                place_names_seen.add(name)
                merged.append(f"{name} -> {target}, {dist(target):.0f} m")
            place = places[target]
            place["names"].add(name)
            if n != "BB":
                place["points"].append(p)
            if n not in place["lines"]:
                place["lines"].append(n)
            if end and n not in place["ends"]:
                place["ends"].append(n)
    for place in places.values():
        # Large markers and names where U-Bahn lines end. S-Bahn and Badner Bahn ends only get a badge.
        place["big"] = any(n in CASING for n in place["ends"]) if sbahn else bool(place["ends"])
        place["r"] = r = 8.5 if place["big"] else 4.8
        pts = place["points"]
        if sbahn:  # many lines stop at the same point
            pts = place["points"] = [q for k, q in enumerate(pts) if all(math.dist(q, o) >= 3 for o in pts[:k])]
        if len(pts) > 1 and max(math.dist(p, q) for p, q in combinations(pts, 2)) < 3:
            pts = place["points"] = [tuple(np.mean(pts, axis=0))]
        if len(pts) > 2:
            ends = max(combinations(pts, 2), key=lambda pair: math.dist(*pair))
            if all(LineString(ends).distance(Point(q)) < r for q in pts):
                pts = place["points"] = list(ends)
            elif sbahn:  # in order along the station
                axis = LineString(ends)
                pts = place["points"] = sorted(pts, key=lambda q: axis.project(Point(q)))
        place["marker"] = (LineString(pts) if len(pts) > 1 else Point(pts[0])).buffer(r)

    route = unary_union([LineString([px(q) for q in g.coords]).buffer(CASING_W / 2 + 1) for g in lines.values()])
    if sbahn:
        route = unary_union([route] + [LineString([px(q) for q in v["drawn"].coords]).buffer(CASING_W / 2 + 1)
                                       for v in s_lines.values()]
                            + [LineString([px(q) for q in g.coords]).buffer(S.TRAM_CASING_W / 2 + 1) for _, g in bb_pieces])
    taken = [place["marker"].buffer(2) for place in places.values()]
    bb_marks = [Point(px((q.x, q.y))).buffer(BB_STOP_R) for _, q in bb_dots]
    taken += [m.buffer(1.5) for m in bb_marks]

    listed = sorted(names)  # names itself is in drawing order
    # The legend, here because the page is cropped around it and names keep clear of it.
    title = f"U-Bahn-Linie {names[0]}" if len(names) == 1 else \
        "U-Bahn-Linien " + ", ".join(listed[:-1]) + " und " + listed[-1]
    if rapid:
        title = "U-Bahn, S-Bahn und Badner Bahn"
    if trams:
        title = "U-Bahn, Straßenbahn und Badner Bahn" if "BB" in trams else "U-Bahn und Straßenbahn"
    if trams and sbahn:
        title = "U-Bahn, S-Bahn, Straßenbahn und Badner Bahn"
    if trams and sbahn and buses:
        title = "U-Bahn, S-Bahn, Straßenbahn, Bus und Badner Bahn"
    title_size = min(36, 36 * 560 / (font(36, False).getlength(title) / 10))
    rows = [([color[n]], [CASING[n]], f"{n}  {stops[n][0][1]} – {stops[n][-1][1]}") for n in listed]
    if trams:
        red_lines = sorted(set(trams) - {"BB"} - set(colored), key=line_order)
        few = " " + ", ".join(red_lines) if len(red_lines) <= 8 else f" ({len(red_lines)} Linien)"
        if red_lines:
            rows.append(([TRAM_COLOR], [TRAM_CASING], "Straßenbahn" + few))
        groups_ = []
        for group in [{n: c for n, c in colored.items() if c == col} for col in OWN_PALETTE] if colored else []:
            order = sorted(set(group) & set(trams), key=line_order)
            if order:
                groups_.append(([group[n] for n in order], [darker(group[n]) for n in order], ", ".join(order)))
        if groups_:  # many colours: in two columns, under one heading
            rows.append(([], [], "Straßenbahn"))
            rows += [(*a, b) if b else a for a, b in zip(groups_[::2], groups_[1::2] + [None])]
        if "BB" in trams:
            rows.append(([BB_COLOR], [BB_CASING], "Badner Bahn (BB)"))
    if buses:
        rows.append(([BUS_COLOR], [BUS_CASING], f"Bus ({len(buses)} Linien)" if len(buses) > 8 else "Bus " + ", ".join(buses)))
    rapid_rows = [(S_PINK, "S-Bahn-Stammstrecke"), (S_GREEN, "S45  Handelskai – Hütteldorf"), (S_BLUE, "S-Bahn")]
    if sbahn:
        rows[len(listed):len(listed)] = [([c], [darker(c)], text) for c, text in rapid_rows]
    if rapid:
        rows.append(([BB_COLOR], [BB_CASING], "Badner Bahn (BB)"))
    rows.append(([tint[n] for n in listed] + ([lighter(c) for c, _ in rapid_rows] if sbahn else [])
                 + ([tram_tint] if trams else []) + ([bb_tint] if "BB" in trams else [])
                 + ([lighter(BB_COLOR)] if rapid else []),
                 [CASING[n] for n in listed] + ([darker(c) for c, _ in rapid_rows] if sbahn else [])
                 + ([TRAM_CASING] if trams else []) + ([BB_CASING] if "BB" in trams else [])
                 + ([BB_CASING] if rapid else []), "im Tunnel"))
    legend_w, legend_h = 640, 230 + 50 * (len(rows) + sbahn)  # the last row is the closure
    if spec.full_legend:  # each map with only what it shows (user, 2026-12-15)
        legend_svg, legend_w, legend_h = full_legend(
            title, [(n, color[n], CASING[n], f"{n}  {stops[n][0][1]} – {stops[n][-1][1]}") for n in listed],
            LEGEND_STAND, sbahn=sbahn, rapid=rapid, trams=len(red_lines) if trams else 0,
            colored=groups_ if trams and colored else (), buses=len(buses), hints=spec.hints, caps=bool(trams),
            short="g. = gasse, pl. = platz,\nbf. = bahnhof, str. = straße" if S.SHORT_PLATZ else "g. = gasse, str. = straße")
        legend_h -= 50  # like the old panel's height, which starts at 50

    # The page, cropped to the lines and stops instead of the city (user, 2026-12-16: printed,
    # the text was too small), so that everything is larger on the same paper. The legend
    # (top left) and the scale bar (bottom right) need a corner clear of lines and stops: the
    # page grows to the left and up, or to the right and down, as little as it can for them.
    ox, oy, name_boxes = 0, 0, []
    reach = ([route] + [LineString([px(q) for q in g.coords]) for pieces in list(tram_lines.values()) + list(bus_lines.values())
                        for _, g in pieces]
             + [v["marker"] for v in places.values()] + bb_marks
             + [Point(px((q.x, q.y))) for _, q, _ in tram_points + bus_points])
    if spec.crop:
        ox, oy, width, height = crop_page(reach, frame_scale, page_mm, legend_w, legend_h, 1000 * S.PX_PER_M,
                                          report, width, height)
    legend_box = box(ox, oy, ox + (legend_w + 80) * frame_scale, oy + (legend_h + 70) * frame_scale)
    frame = box(ox, oy, ox + width, oy + height)
    if spec.crop:  # names keep clear of the legend too
        frame = frame.difference(legend_box)
    if sbahn:  # to check: other stations close to a U-Bahn station
        for s, v in places.items():
            if s not in metro_places:
                for m in metro_places:
                    d = min(math.dist(a, b) for a in v["points"] for b in places[m]["points"]) / S.PX_PER_M
                    if d < RAPID_CHECK:
                        merged.append(f"NOT merged: {s} is {d:.0f} m from {m}")
        for s, q in bb_dots:
            if any(s in v["names"] for v in places.values()):
                continue
            for m in metro_places:
                d = min(math.dist(px((q.x, q.y)), b) for b in places[m]["points"]) / S.PX_PER_M
                if d < RAPID_CHECK:
                    merged.append(f"NOT merged: {s} (BB) is {d:.0f} m from {m}")
    if poster and trams:
        route = unary_union([route] + [LineString([px(q) for q in g.coords]).buffer(S.TRAM_CASING_W / 2 + 1)
                                       for _, g in all_pieces])
    bus_route = unary_union([LineString([px(q) for q in g.coords]).buffer(BUS_CASING_W / 2 + 1)
                             for pieces in bus_lines.values() for _, g in pieces])
    if buses:  # names of U-Bahn stations avoid them too
        route = unary_union([route, bus_route])
    dots, labels, problems, close = [], [], [], []

    def free(b):
        return b.intersection(route).area + sum(b.intersection(o).area for o in taken) <= 0.01

    pinned = set() if poster else LABEL_LEFT

    def metro_text(stop):
        """U-Bahn names are in capitals on maps with trams, so that they stand out."""
        lines_ = POSTER_BREAKS[stop] if poster and stop in POSTER_BREAKS else split_name(stop)
        return [s.upper() if trams else s for s in lines_]

    def badge_w(n):
        return 44 if len(n) <= 2 else 58

    def badge_boxes(b, j, ends):
        w, off = badge_w(ends[j]), sum(badge_w(m) + 6 for m in ends[:j])
        bx = b.centroid.x - 22 + off
        boxes = [box(bx, by, bx + w, by + 30) for by in (b.bounds[1] - 34, b.bounds[3] + 4)]
        if poster:
            top = b.centroid.y - 15
            boxes += [box(x, top, x + w, top + 30) for x in (b.bounds[2] + 4 + off, b.bounds[0] - (w + 4) - off)]
        elif rapid:  # right beside the name; a badge that's already there makes it not free
            top = b.centroid.y - 15
            boxes += [box(x, top, x + w, top + 30) for x in (b.bounds[2] + 4, b.bounds[0] - (w + 4))]
        return boxes

    def badge_cost(badge):
        return 3 * (badge.intersection(route).area + badge.difference(frame).area
                    + sum(badge.intersection(o).area for o in taken))

    def spaced(b):
        """On the map with the S-Bahn, names keep some space between them, or two can look like one."""
        return b.buffer(NAME_SPACE, join_style=2) if sbahn else b

    def place_one(stop):
        place = places[stop]
        more = {}
        if poster and place["ends"]:  # place the name and its badges together
            more = {"left_side": stop in POSTER_LEFT_SIDE, "gaps": (*LABEL_GAPS, 24, 32),
                    "extra": lambda b: sum(min(map(badge_cost, badge_boxes(b, j, place["ends"])))
                                           for j in range(len(place["ends"])))}
        if rapid and stop in RAPID_LABEL_AT:
            more["only"] = RAPID_LABEL_AT[stop]
        if poster and stop in POSTER_LABEL_AT:
            more["only"] = POSTER_LABEL_AT[stop]
        others = [v["marker"] for s, v in places.items() if s != stop] + bb_marks
        placed = [spaced(v["label"][-1]) for s, v in places.items() if s != stop and "label" in v]
        return place_label(place["marker"], metro_text(stop), 25 if place["big"] else 17, place["big"],
                           route, taken + placed, frame, others, stop in pinned, **more)

    # Termini and their badges first, then LABEL_LEFT, then stations with several lines.
    order = sorted(places, key=lambda s: (not places[s]["ends"], s not in pinned, -len(places[s]["lines"])))
    for stop in order:
        place = places[stop]
        place["label"] = place_one(stop)
        b = place["label"][-1]
        for j, n in enumerate(place["ends"]):
            options = badge_boxes(b, j, place["ends"])
            fallback = min(options, key=badge_cost) if poster or rapid else options[0]
            badge = next((o for o in options if free(o) and not o.intersects(b)), fallback)
            bx, by = badge.bounds[:2]
            if not free(badge):
                problems.append(f"badge {n} at {stop}")
            taken.append(badge)
            w = badge_w(n)
            ink = "#fff" if n in CASING or oklab(color[n])[0] <= 0.72 else "#000"
            labels.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{w}" height="30" fill="{color[n]}" stroke="none"/>'
                          f'<text x="{bx + w / 2:.1f}" y="{by + 22.5:.1f}" font-size="22" font-weight="700" '
                          f'text-anchor="middle" fill="{ink}" stroke="none">{n}</text>')

    # Then let each label (except at termini, because of the badges) move to a
    # better position now that all the others are known.
    for _ in range(10):
        moved = False
        for stop in order:
            if places[stop]["ends"]:
                continue
            new = place_one(stop)
            old_box = places[stop]["label"][-1]
            others = [v["marker"] for s, v in places.items() if s != stop] + bb_marks
            placed = [spaced(v["label"][-1]) for s, v in places.items() if s != stop]
            old_cost = (old_box.intersection(route).area + old_box.difference(frame).area
                        + sum(old_box.intersection(o).area for o in taken + placed)
                        + OTHER_COST * sum(max(0, OTHER_CLEAR - old_box.distance(o)) for o in others))
            if new[0] < old_cost - 0.01:
                places[stop]["label"] = new
                moved = True
        if not moved:
            break

    # Where S-Bahn lines and the Badner Bahn leave the city: "S2 nach Mödling".
    if sbahn:
        exits = []
        for q, n, dest in rapid_exits:
            p = Point(px((q.x, q.y)))
            group = next((g for g in exits if g[0].distance(p) < 500 * S.PX_PER_M), None)
            if group is None:
                exits.append(group := (p, {}))
            group[1].setdefault(dest, set()).add(n)
        exit_boxes = []
        for at, rows_ in exits:
            refs = sorted(((sorted(v, key=lambda n: (n == "BB", int(n[1:]) if n[1:].isdigit() else 0)), dest)
                           for dest, v in rows_.items()), key=lambda r: r[0][0])
            text = [", ".join(v) + " nach " + dest for v, dest in refs]
            placed = [v["label"][-1] for v in places.values()] + exit_boxes
            _, overlap, anchor, ax, top, b = place_label(at.buffer(4), text, EXIT_SIZE, True, route, taken + placed, frame,
                                                         [v["marker"] for v in places.values()], gaps=(6, 12, 20, 30))
            exit_boxes.append(b)
            if overlap > 0.01:
                problems.append(f"exit {text} ({overlap:.0f} px²)")
            spans = "".join(f'<tspan x="{ax:.1f}" y="{top + EXIT_SIZE * (0.86 + 1.1 * k):.1f}">'
                            + ", ".join(f'<tspan font-weight="700" fill="{darker(color[n], 0.8)}">{n}</tspan>' for n in v)
                            + f" nach {escape(dest)}</tspan>" for k, (v, dest) in enumerate(refs))
            labels.append(f'<text font-size="{EXIT_SIZE}" text-anchor="{anchor}">{spans}</text>')
        taken += exit_boxes
        # The sign for the closure, where it's furthest from the stations.
        if not closure.is_empty:
            markers = unary_union([v["marker"] for v in places.values()])
            best = None
            for g in getattr(closure, "geoms", [closure]):
                for k in range(1, 20):
                    q = Point(px(g.interpolate(k / 20, normalized=True).coords[0]))
                    if best is None or q.distance(markers) > best.distance(markers):
                        best = q
            svg.insert(closure_at, f'<g id="closed" transform="translate({best.x:.1f},{best.y:.1f})">'
                                   '<circle r="11" fill="#fff" stroke="#000" stroke-width="2.5"/>'
                                   '<path d="M-6,-6L6,6M6,-6L-6,6" stroke="#000" stroke-width="2.5"/></g>')

    for stop in order:
        place = places[stop]
        end, r, pts = place["big"], place["r"], place["points"]
        size, outline = (25, 3) if end else (17, 2)
        _, _, anchor, ax, top, b = place["label"]
        placed = [v["label"][-1] for s, v in places.items() if s != stop]
        overlap = (b.intersection(route).area + b.difference(frame).area
                   + sum(b.intersection(o).area for o in taken + placed))
        if overlap > 0.01:
            problems.append(f"{stop} ({overlap:.0f} px²)")
        for s, v in places.items():
            if s != stop and b.distance(v["marker"]) < OTHER_CLEAR:
                close.append(f"{stop}: {b.distance(v['marker']):.1f} px from {s} "
                             f"({b.distance(place['marker']):.1f} px from its own)")
        for (s, _), m in zip(bb_dots, bb_marks):
            if s not in place.get("names", ()) and b.distance(m) < OTHER_CLEAR:
                close.append(f"{stop}: {b.distance(m):.1f} px from BB stop {s}")
        spans = "".join(f'<tspan x="{ax:.1f}" y="{top + size * (0.86 + 1.1 * k):.1f}">{escape(s)}</tspan>'
                        for k, s in enumerate(metro_text(stop)))
        labels.append(f'<text font-size="{size}" font-weight="{700 if end else 400}" '
                      f'text-anchor="{anchor}">{spans}</text>')
        if len(pts) == 1:
            dots.append(f'<circle cx="{pts[0][0]:.1f}" cy="{pts[0][1]:.1f}" r="{r}" stroke-width="{outline}"/>')
        else:
            d = "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
            for stroke, w in (("#000", 2 * r + outline), ("#fff", 2 * r - outline)):
                dots.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{w:.1f}" '
                            'stroke-linecap="round" stroke-linejoin="round"/>')
    dots += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{BB_STOP_R}" stroke="{BB_CASING}" stroke-width="1.2"/>'
             for x, y in (px((q.x, q.y)) for _, q in bb_dots)]
    svg.append('<g id="stations" fill="#fff" stroke="#000">' + "".join(dots) + "</g>")
    svg.append('<g id="labels" fill="#000" stroke="#fff" stroke-width="3.5" stroke-linejoin="round" '
               'paint-order="stroke">' + "".join(labels) + "</g>")

    # Tram names and line numbers are placed last, around everything the U-Bahn needs.
    tram_labels = []
    if trams:
        taken += [v["label"][-1] for v in places.values()]

        def mark_shape(i, r):
            pts = [px((q.x, q.y)) for q in tram_marks[i]]
            return (LineString(pts) if len(pts) > 1 else Point(pts[0])).buffer(r)

        taken += [mark_shape(i, TRAM_STOP_R + 1.5) for i in range(len(tram_points))]
        bus_dots = [(s, Point(px((q.x, q.y)))) for s, q, _ in bus_points]
        end_dots_px = {px((q.x, q.y)) for q in bus_end_at.values()}
        taken += [q.buffer((BUS_END_R if (q.x, q.y) in end_dots_px else BUS_STOP_R) + 1.5) for s, q in bus_dots]
        all_routes = unary_union([route] + [LineString([px(q) for q in g.coords]).buffer(S.TRAM_CASING_W / 2 + 1)
                                            for _, g in all_pieces])
        metro_markers = [v["marker"] for v in places.values()]
        def line_hints():
            """Line numbers along the lines, next to junctions where one could take a wrong turn (see
            HINT_NEAR). Placed before all names, so that the names avoid them. Returns SVG elements."""
            hint_font, hint_h = font(S.TRAM_NUMBER_SIZE, True), S.TRAM_NUMBER_SIZE
            gap = hint_font.getlength(HINT_GAP) / 10
            near_px, end_px = HINT_NEAR * S.PX_PER_M, HINT_END * S.PX_PER_M

            # Everything drawn, in short pieces, to find what numbers would cover.
            pieces_, piece_line = [], []

            def add_pieces(g, w, name):
                g = LineString([px(c) for c in g.coords])
                k = max(1, int(g.length // 100))
                for i in range(k):
                    pieces_.append(substring(g, i * g.length / k, (i + 1) * g.length / k).buffer(w / 2 + 1))
                    piece_line.append(name)

            for n, g in lines.items():
                add_pieces(g, CASING_W, n)
            for n, v in s_lines.items():
                add_pieces(v["drawn"], CASING_W, n)
            for _, g in bb_pieces:
                add_pieces(g, S.TRAM_CASING_W, "BB")
            for n in trams:
                for _, g in tram_lines[n]:
                    add_pieces(g, S.TRAM_CASING_W, n)
            for n, v in bus_lines.items():
                for _, g in v:
                    add_pieces(g, BUS_CASING_W, n)
            piece_tree = shapely.STRtree(pieces_)
            fixed_tree = shapely.STRtree(taken)  # names, dots and badges so far
            grid = {}  # numbers placed here, by 100 px cell

            def cells(b):
                x0, y0, x1, y1 = b.bounds
                return [(i, j) for i in range(int(x0 // 100), int(x1 // 100) + 1) for j in range(int(y0 // 100), int(y1 // 100) + 1)]

            def heading(g, a, b):
                p, q = g.interpolate(max(a, 0)), g.interpolate(min(b, g.length))
                return math.atan2(q.y - p.y, q.x - p.x)

            out, placed_n, no_room, n_junctions = [], 0, [], 0
            for fill, order, width, lines_, data_ in (
                    (TRAM_COLOR, line_order, S.TRAM_CASING_W, {n: tram_lines[n] for n in trams if n != "BB"}, tram_data),
                    (BUS_COLOR, bus_order, BUS_CASING_W, bus_lines, bus_data)):
                names_, parts_ = [], []
                for n, pieces in lines_.items():
                    g = unary_union([LineString([px(c) for c in d.coords]) for _, d in pieces])
                    for part in getattr(g, "geoms", [g]):
                        if part.geom_type == "LineString" and part.length > 0:
                            names_.append(n)
                            parts_.append(part)
                if not parts_:
                    continue
                tree = shapely.STRtree(parts_)
                # Where each line ends: its first and last stops, and the ends of its main line.
                ends = {}
                for n in lines_:
                    pts = [px(metres([(v["stops"][k]["lon"], v["stops"][k]["lat"])])[0])
                           for v in data_[n]["directions"].values() for k in (0, -1)]
                    main = lines_[n][0][1]
                    ends[n] = shapely.MultiPoint(pts + [px(main.coords[0]), px(main.coords[-1])])
                # Where a line's two directions split or meet again (each has its triangle), and, for
                # buses, where one crosses the other: junctions too, though the lines stay the same.
                own = []
                for n, pieces in lines_.items():
                    main = LineString([px(c) for c in pieces[0][1].coords])
                    for _, d in pieces[1:]:
                        b = LineString([px(c) for c in d.coords])
                        meet = [Point(b.coords[0]), Point(b.coords[-1])]
                        if fill == BUS_COLOR and HINT_BUS_CROSSINGS:
                            x = b.intersection(main)
                            meet += [] if x.is_empty else [g if g.geom_type == "Point" else g.centroid
                                                           for g in getattr(x, "geoms", [x])]
                        own += [q for q in meet if ends[n].distance(q) > end_px]
                own_tree = shapely.STRtree(own)
                # Walk along each line and note which lines are on the same path. A short change is
                # where another line crosses; a longer one is where lines join or split.
                junctions, walks = list(own), []
                for n, part in zip(names_, parts_):
                    steps = np.arange(0, part.length, 2.0)
                    pi, gi = tree.query(shapely.line_interpolate_point(part, steps), predicate="dwithin", distance=1.5)
                    sets_ = [set() for _ in steps]
                    for i, j in zip(pi, gi):
                        sets_[i].add(names_[j])
                    runs = []  # [lines, start, end]
                    for t, on in zip(steps, (tuple(sorted(v, key=order)) for v in sets_)):
                        if runs and runs[-1][0] == on:
                            runs[-1][2] = t
                        else:
                            runs.append([on, t, t])
                    runs = [r for r in runs if r[2] - r[1] >= HINT_MIN_RUN]
                    cuts = sorted(part.project(own[k]) for k in own_tree.query(part, predicate="dwithin", distance=2))
                    split_ = []
                    for on, a, b in runs:  # stretches end where the directions split, meet or cross
                        inner = [t for t in cuts if a + 6 < t < b - 6]
                        for x0, x1 in zip([a] + inner, inner + [b]):
                            split_.append([on, x0 if x0 == a else x0 + 3, x1 if x1 == b else x1 - 3])
                    for r1, r2 in zip(runs, runs[1:]):
                        at = part.interpolate((r1[2] + r2[1]) / 2)
                        if r1[0] == r2[0]:  # crossed by another line: for buses always (user), else if this one turns there
                            turn = heading(part, r2[1] + 6, r2[1] + 20) - heading(part, r1[2] - 20, r1[2] - 6)
                            if (fill == BUS_COLOR and HINT_BUS_CROSSINGS) or abs(math.degrees((turn + math.pi) % (2 * math.pi) - math.pi)) > HINT_TURN:
                                junctions.append(at)
                        elif any(ends[m].distance(at) > end_px for m in set(r1[0]) ^ set(r2[0])):
                            junctions.append(at)  # lines join or split, and don't just end there
                    walks.append((n, part, split_))
                n_junctions += len(junctions)
                junction_tree = shapely.STRtree(junctions)

                def at_junction(q):
                    return len(junction_tree.query(q, predicate="dwithin", distance=10)) > 0

                todo = []
                for n, part, runs in walks:
                    for on, a, b in runs:
                        if on[0] != n:  # each stretch once, by the first of its lines
                            continue
                        edge = substring(part, a, min(b + 2, part.length))
                        first, last = at_junction(Point(edge.coords[0])), at_junction(Point(edge.coords[-1]))
                        L = edge.length
                        if first and last and L <= 2 * near_px:
                            todo.append((on, edge, 0, L, L / 2))  # once, in the middle
                        else:
                            if first:
                                todo.append((on, edge, 0, min(L, near_px), min(L / 2, 40)))
                            if last:
                                todo.append((on, edge, max(0, L - near_px), L, max(L / 2, L - 40)))
                for on, edge, lo, hi, target in sorted(todo, key=lambda v: v[3] - v[2]):  # short ones have less choice
                    # A line that runs here in one direction only gets a triangle pointing that way.
                    samples = [edge.interpolate(lo + f * (hi - lo)) for f in (0.2, 0.5, 0.8)]
                    forward = {}
                    for m in on:
                        ways = [LineString([px(c) for c in v["line"].coords]) for v in data_[m]["directions"].values()]
                        ways = [g for g in ways if all(g.distance(q) < HINT_ONE_WAY * S.PX_PER_M for q in samples)]
                        if len(ways) == 1:
                            forward[m] = ways[0].project(samples[0]) < ways[0].project(samples[-1])

                    def hint_tokens(along):
                        """Numbers and triangles in reading order; along: the text reads the way the stretch runs."""
                        if len(forward) == len(on) and len(set(forward.values())) == 1:  # all one way: one triangle
                            return list(on) + ["▶"] if forward[on[0]] == along else ["◀"] + list(on)
                        return [v for m in on for v in ([m] if m not in forward
                                                        else [m, "▶"] if forward[m] == along else ["◀", m])]

                    tokens = hint_tokens(True)
                    sizes = [HINT_ARROW[0] if t in "▶◀" else hint_font.getlength(t) / 10 for t in tokens]
                    w = sum(sizes) + gap * (len(tokens) - 1) + 4
                    label_ = " ".join(on)
                    if hi - lo < w + 8:
                        no_room.append((label_, "short", edge.length, hi - lo, edge.interpolate((lo + hi) / 2)))
                        continue
                    best = None
                    for pos in np.arange(lo + w / 2 + 4, hi - w / 2 - 4, 3):
                        # Each number and triangle sits on its own piece of the line, turned to follow
                        # it, so the numbers can follow a curve. They read left to right.
                        s0, s1 = pos - (w - 4) / 2, pos + (w - 4) / 2
                        a, b = edge.interpolate(s0), edge.interpolate(s1)
                        along = -90 <= math.degrees(math.atan2(b.y - a.y, b.x - a.x)) <= 90  # reads the way the stretch runs
                        laid, k = [], 0.0
                        for t in hint_tokens(along):
                            size_ = HINT_ARROW[0] if t in "▶◀" else hint_font.getlength(t) / 10
                            m0, m1 = (s0 + k, s0 + k + size_) if along else (s1 - k - size_, s1 - k)
                            k += size_ + gap
                            p0, p1 = edge.interpolate(m0), edge.interpolate(m1)
                            if max(LineString([p0, p1]).distance(Point(c)) for c in substring(edge, m0, m1).coords) > HINT_BEND:
                                break
                            angle = (math.degrees(math.atan2(p1.y - p0.y, p1.x - p0.x)) + (0 if along else 180) + 180) % 360 - 180
                            if abs(angle) > 100:  # upside down
                                break
                            laid.append((t, edge.interpolate((m0 + m1) / 2), angle, size_))
                        else:
                            angles = [v[2] for v in laid]
                            if max(angles) - min(angles) > HINT_CURVE:
                                continue
                            shape = unary_union([shapely.affinity.rotate(
                                box(c.x - size_ / 2 - 1, c.y - hint_h / 2, c.x + size_ / 2 + 1, c.y + hint_h / 2), angle, origin=c)
                                for _, c, angle, size_ in laid])
                            cost = sum(shape.intersection(pieces_[k]).area for k in piece_tree.query(shape)
                                       if piece_line[k] not in on)
                            cost += 10 * sum(shape.intersection(taken[k]).area for k in fixed_tree.query(shape))
                            cost += 10 * sum(shape.intersection(o).area for cell in cells(shape) for o in grid.get(cell, ()))
                            cost += 0.01 * abs(pos - target)
                            if best is None or cost < best[0]:
                                best = (cost, laid, shape)
                    if best is None:
                        no_room.append((label_, "curved", edge.length, hi - lo, edge.interpolate((lo + hi) / 2)))
                        continue
                    cost, laid, shape = best
                    taken.append(shape)
                    for cell in cells(shape):
                        grid.setdefault(cell, []).append(shape)
                    placed_n += 1
                    items_ = []
                    tw, th = HINT_ARROW
                    for t, c, angle, size_ in laid:
                        at = f'transform="translate({c.x:.1f},{c.y:.1f}) rotate({angle:.1f})"'
                        if t in "▶◀":
                            x0_ = -tw / 2 if t == "▶" else tw / 2
                            items_.append(f'<path {at} d="M{x0_:.1f} {-th / 2:.1f}L{-x0_:.1f} 0L{x0_:.1f} {th / 2:.1f}Z"/>')
                        else:
                            items_.append(f'<text {at} y="{0.36 * hint_h:.1f}" text-anchor="middle">{escape(t)}</text>')
                    out.append(f'<g font-size="{hint_h}" font-weight="700" fill="{fill}">{"".join(items_)}</g>')
            report.append(f"line numbers along the lines: {placed_n} placed at {n_junctions} junctions; "
                          f"no room for {len(no_room)} "
                          f"({sum(v[1] == 'curved' for v in no_room)} too curved, the others too short; listed below)")
            for label_, why, length, window, q in sorted(no_room, key=lambda v: -v[3]):
                report.append(f"  no room: {label_}: {why}, stretch {length / S.PX_PER_M:.0f} m, "
                              f"window {window / S.PX_PER_M:.0f} m, at {q.x:.0f}, {q.y:.0f} px")
            return out

        hint_labels = []
        if spec.hints and poster:
            hint_labels = line_hints()

        def short(name):
            return name.replace("straße", "str.").replace("Straße", "Str.")

        def name_parts(stop):
            return {v.removesuffix(" U") for v in (short(stop), *short(stop).split("/"))}

        def tram_point(stop):
            return Point(px(next((q.x, q.y) for s, q, _ in tram_points if s == stop)))

        def metro_station(stop, at=None):
            """The U-Bahn station that already shows this name, as in Parlament/Volkstheater.
            at: where the stop is (px), if it isn't a tram stop."""
            parts = name_parts(stop)
            at = at or tram_point(stop)
            return next((s for s, v in places.items() if short(s) in parts
                         and v["marker"].distance(at) < SAME_STATION * S.PX_PER_M), None)

        def add_name(stop, end, marker=None):
            """marker: of the stop, if it isn't a tram stop."""
            size = S.TRAM_END_SIZE if end else S.TRAM_NAME_SIZE
            if marker is None:
                marker = mark_shape(next(i for i, p in enumerate(tram_points) if p[0] == stop), TRAM_END_R if end else TRAM_STOP_R)
            text = split_name(stop)
            _, overlap, anchor, ax, top, b = place_label(marker, text, size, end, all_routes, taken,
                                                         frame, metro_markers)
            taken.append(b)
            if overlap > 0.01:
                problems.append(f"tram stop {stop} ({overlap:.0f} px²)")
            spans = "".join(f'<tspan x="{ax:.1f}" y="{top + size * (0.86 + 1.1 * k):.1f}">{escape(s)}</tspan>'
                            for k, s in enumerate(text))
            tram_labels.append(f'<text font-size="{size}" font-weight="{700 if end else 400}" '
                               f'text-anchor="{anchor}">{spans}</text>')
            return b

        def add_numbers(stop, label, numbers, fill=TRAM_COLOR, gaps=(3,), left=None):
            """Place one label with all line numbers beside a name, in one to three rows.
            gaps: px from the name or dot, tried in this order (further only if better).
            left: "below" or "above": only left of the stop's tram dot (its loop), as close to it as it's
            free (NUMBERS_LEFT); "above" also only above the dot."""
            f, row_h = font(S.TRAM_NUMBER_SIZE, True), S.TRAM_NUMBER_SIZE + 2
            x0_, y0_, x1_, y1_ = label.bounds
            best = None
            splits = [[numbers[k:k + cols] for k in range(0, len(numbers), cols)]
                      for cols in (math.ceil(len(numbers) / r) for r in
                                   range(2 if len(numbers) > ROW_NUMBERS else 1, min(3, len(numbers)) + 1))]
            for gap, split in ((g, sp) for g in gaps for sp in splits):
                # Numbers without "·" between them (user: saves space). The colour poster draws
                # each number on its own colour, so its widths stay as they were.
                text = [" ".join(r) for r in split]
                w = max(f.getlength(" · ".join(r) if colored else s) for r, s in zip(split, text)) / 10 + 10
                h = len(text) * row_h + 3
                mid = (x0_ + x1_ - w) / 2
                spots = ((mid, y0_ - gap - h), (mid, y1_ + gap), (x0_, y0_ - gap - h), (x1_ - w, y0_ - gap - h),
                         (x0_, y1_ + gap), (x1_ - w, y1_ + gap), (x1_ + gap, (y0_ + y1_ - h) / 2),
                         (x0_ - gap - w, (y0_ + y1_ - h) / 2))
                if left:  # nearest to the dot first, all of the label left of it
                    q = tram_point(stop)
                    r_ = NUMBERS_LEFT_R * S.PX_PER_M
                    spots = sorted(((q.x - gap - w - dx, q.y - h / 2 + dy) for dx in np.arange(0, r_, 2)
                                    for dy in np.arange(-r_, r_, 2) if left != "above" or q.y - h / 2 + dy + h <= q.y),
                                   key=lambda v: box(v[0], v[1], v[0] + w, v[1] + h).distance(q))
                near = q.buffer(r_ + 2 * w + h) if left else None
                routes_ = all_routes.intersection(near) if left else all_routes
                taken_ = [o for o in taken if o.intersects(near)] if left else taken
                for x, y in spots:
                    b = box(x, y, x + w, y + h)
                    cost = (b.intersection(routes_).area + 3 * sum(b.intersection(o).area for o in taken_)
                            + 3 * b.difference(frame).area)
                    if best is None or cost < best[0] - 0.01:
                        best = (cost, x, y, w, h, text, b, split)
                    if left and cost <= 0.01:  # the nearest free spot
                        break
            cost, x, y, w, h, text, b, split = best
            taken.append(b)
            if cost > 0.01:
                problems.append(f"line numbers at {stop} ({cost:.0f})")
            if any(n in colored for n in numbers):
                tram_labels.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="3.5" '
                                   f'fill="{TRAM_COLOR}" stroke="none"/>')
                for r_, row in enumerate(split):
                    widths = [f.getlength(n) / 10 + 8 for n in row]
                    cx = x + (w - sum(widths)) / 2
                    for n, cw in zip(row, widths):
                        c = colored.get(n, TRAM_COLOR)
                        ink = "#000" if oklab(c)[0] > 0.72 else "#fff"
                        tram_labels.append(
                            f'<rect x="{cx:.1f}" y="{y + 1.5 + row_h * r_:.1f}" width="{cw:.1f}" height="{row_h}" '
                            f'rx="2.5" fill="{c}" stroke="none"/><text x="{cx + cw / 2:.1f}" '
                            f'y="{y + 1.5 + row_h * r_ + S.TRAM_NUMBER_SIZE * 0.93:.1f}" font-size="{S.TRAM_NUMBER_SIZE}" '
                            f'font-weight="700" text-anchor="middle" fill="{ink}" stroke="none">{n}</text>')
                        cx += cw
                return
            spans = "".join(f'<tspan x="{x + w / 2:.1f}" y="{y + 1.5 + row_h * k + S.TRAM_NUMBER_SIZE * 0.93:.1f}">{s}</tspan>'
                            for k, s in enumerate(text))
            tram_labels.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="3.5" fill="{fill}" '
                f'stroke="none"/><text font-size="{S.TRAM_NUMBER_SIZE}" font-weight="700" text-anchor="middle" '
                f'fill="#fff" stroke="none">{spans}</text>')

        # Where the U-Bahn already has a name, only add the line numbers to it.
        at_metro = {s: metro_station(s) for s in tram_ends}
        groups = {}
        for s, station in at_metro.items():
            if station:
                groups.setdefault(station, set()).update(tram_ends[s])
        def add_all_numbers(stop, label, numbers):
            red_numbers = sorted(set(numbers) - {"BB"}, key=line_order)
            if red_numbers and spec.hints and stop in LOOP_TUNNEL:  # one label for each level (user)
                below_ = LOOP_TUNNEL[stop]
                for level in ([n for n in red_numbers if n not in below_], [n for n in red_numbers if n in below_]):
                    if level:
                        add_numbers(stop, label, level, left=NUMBERS_LEFT.get((spec.poster, stop), {}).get(frozenset(level)))
            elif red_numbers:
                add_numbers(stop, label, red_numbers)
            if "BB" in numbers:
                add_numbers(stop, label, [CUT_LABEL["BB"] if stop == CUT["BB"] else "BB"], BB_COLOR)

        for station, numbers in groups.items():
            add_all_numbers(station, places[station]["label"][-1], numbers)
        end_labels = {}
        for s, station in at_metro.items():
            if not station:
                end_labels[s] = add_name(s, True)
                add_all_numbers(s, end_labels[s], tram_ends[s])
        # Bus ends: the line numbers go beside the end's own dot (user: as on the Stuttgart map,
        # each badge where its line ends); lines that end at the same dot share one. The name only
        # if no U-Bahn station, tram end or other bus end nearby shows it already. Ends right at a
        # U-Bahn station share one label beside its name instead (user: at hubs, badges at every
        # dot crowd the station).
        at_dot, hubs, rest = {}, {}, []
        for (n, s), q in bus_end_at.items():
            at_dot.setdefault((s, round(q.x, 1), round(q.y, 1)), [s, Point(px((q.x, q.y))), set()])[2].add(n)
        for s, q, ns in sorted(at_dot.values(), key=lambda v: (v[0], v[1].x, v[1].y)):
            station = metro_station(s, q)
            if station and places[station]["marker"].distance(q) < BUS_HUB * S.PX_PER_M:
                hubs.setdefault(station, [0, set()])[1].update(ns)
                hubs[station][0] += 1
            else:
                rest.append((s, q, ns, station))
        for station, (_, ns) in sorted(hubs.items()):
            add_numbers(station, places[station]["label"][-1], sorted(ns, key=bus_order), BUS_COLOR)
        bus_named, kinds = [], {"U": 0, "T": 0, "B": 0, "badge": 0}
        for s, q, ns, station in rest:
            dot = q.buffer(BUS_END_R + 1)
            if station:
                kinds["U"] += 1
            elif any(name_parts(e) & name_parts(s) and tram_point(e).distance(q) < SAME_STATION * S.PX_PER_M
                     for e in end_labels):
                kinds["T"] += 1
            elif any(b == s and bq.distance(q) < SAME_STATION * S.PX_PER_M for b, bq in bus_named):
                kinds["badge"] += 1
            else:
                kinds["B"] += 1
                dot = add_name(s, True, dot)
                bus_named.append((s, q))
            add_numbers(s, dot, sorted(ns, key=bus_order), BUS_COLOR, BUS_BADGE_GAPS)
        if buses:
            report.append(f"bus end dots: {sum(v[0] for v in hubs.values())} at {len(hubs)} U-Bahn stations "
                          f"(one label beside the name), {kinds['U']} near a U-Bahn name, {kinds['T']} at tram ends, "
                          f"{kinds['B']} with their own name, {kinds['badge']} sharing another bus end's name")
        if poster:
            # All other names at once. Dots with the same name that are close together share one.
            all_dots = [(s, Point(px((q.x, q.y)))) for s, q, _ in tram_points]
            clusters = []
            for s, q in all_dots:
                group = next((c for n, c in clusters if n == s
                              and min(q.distance(o) for o in c) < NAME_CLUSTER * S.PX_PER_M), None)
                if group is None:
                    clusters.append((s, [q]))
                else:
                    group.append(q)
            items, at_station, at_bus_end = [], set(), set()
            for s, c in clusters:
                parts = name_parts(s)
                if any(short(m) in parts and min(v["marker"].distance(q) for q in c) < SAME_STATION * S.PX_PER_M
                       for m, v in places.items()):
                    at_station.add(s)
                elif any(name_parts(b) & parts and min(bq.distance(q) for q in c) < SAME_STATION * S.PX_PER_M
                         for b, bq in bus_named):
                    at_bus_end.add(s)
                elif not (s in tram_ends and tram_point(s) in c):
                    items.append((s, c))
            # Bus stops whose name isn't on the map yet (user), placed with the tram names: not
            # if a U-Bahn or S-Bahn station, a tram stop or a bus end shows it within SAME_STATION.
            bus_shown, bus_items = 0, []
            if buses:
                bus_clusters = []
                for s, q in bus_dots:
                    group = next((c for n, c in bus_clusters if n == s
                                  and min(q.distance(o) for o in c) < NAME_CLUSTER * S.PX_PER_M), None)
                    if group is None:
                        bus_clusters.append((s, [q]))
                    else:
                        group.append(q)
                shown = ([(short(m), v["marker"]) for m, v in places.items()]
                         + [(s, q) for s, q in all_dots] + bus_named
                         + [(s, Point(px((q.x, q.y)))) for (_, s), q in bus_end_at.items()])
                shown_tree = shapely.STRtree([g for _, g in shown])
                for s, c in bus_clusters:
                    parts = name_parts(s)
                    found = shown_tree.query(shapely.MultiPoint(c).buffer(SAME_STATION * S.PX_PER_M), predicate="intersects")
                    if any(name_parts(shown[i][0]) & parts for i in found):
                        bus_shown += 1
                    else:
                        bus_items.append((s, c))
                items += bus_items
            placed = place_together(items, S.TRAM_NAME_SIZE, all_routes, taken + [legend_box],
                                    all_dots + [(s, v["marker"]) for s, v in places.items()] + bus_dots, frame)
            named, covered, unclear = [s for s, _ in items], [], []
            name_boxes = [b for *_, b, _ in placed]
            for (_, c), (s, *_, b, _) in zip(items, placed):  # in the same order; names can repeat
                own = min(b.distance(q) for q in c)
                other = min(((b.distance(q), n) for n, q in all_dots + bus_dots if n != s), default=(math.inf, ""))
                if other[0] < own + 1:
                    unclear.append(f"{s} ({own:.0f} px, {other[1]} {other[0]:.0f} px)")
            report.append(f"names closer to another stop: {unclear or 'none'}")
            for s, anchor, ax, top, text, b, over in placed:
                if over > 2:
                    covered.append(f"{s} ({over:.0f})")
                spans = "".join(f'<tspan x="{ax:.1f}" y="{top + S.TRAM_NAME_SIZE * (0.86 + 1.1 * k):.1f}">{escape(v)}</tspan>'
                                for k, v in enumerate(text))
                tram_labels.append(f'<text font-size="{S.TRAM_NAME_SIZE}" text-anchor="{anchor}">{spans}</text>')
            report.append(f"tram names: {len(items)} placed together, "
                          f"{len([s for s, m in at_metro.items() if not m])} at ends, "
                          f"{len(at_station)} already shown by the U-Bahn; "
                          f"{sum(b.intersection(all_routes).area > 2 for *_, b, _ in placed)} cross a line")
            report.append(f"names covering names, dots or numbers: {covered or 'none'}")
            if buses:
                report.append(f"tram names shown by a bus end: {sorted(at_bus_end) or 'none'}")
                report.append(f"bus stop names: {len(bus_items)} placed together (included above), "
                              f"{bus_shown} already shown by a station, tram stop or bus end")
        else:
            named = [s for s in crossing_stops(tram_data) if s not in tram_ends and not metro_station(s)]
            for s in named:
                add_name(s, False)
            report.append(f"tram names where lines cross: {named}")
        report.append(f"line numbers at U-Bahn names: { {k: sorted(v, key=line_order) for k, v in groups.items()} }")
        report.append(f"shared ends: { {s: v for s, v in tram_ends.items() if len(v) > 1} }")
        svg.append('<g id="tram-labels" fill="#000" stroke="#fff" stroke-width="3" stroke-linejoin="round" '
                   'paint-order="stroke">' + "".join(hint_labels + tram_labels) + "</g>")

    if districts:  # last, in the room that lines, stops and names leave
        svg.insert(numbers_at, district_numbers([(n, shapely.ops.transform(lambda x, y: px((x, y)), d)) for n, d in districts],
                                                reach, taken + name_boxes + [v["label"][-1] for v in places.values() if "label" in v],
                                                frame, report))
    enlarge = " ".join(([f"translate({ox:.1f},{oy:.1f})"] if spec.crop else []) + ([f"scale({frame_scale})"] if frame_scale > 1 else []))
    enlarge = f' transform="{enlarge}"' if enlarge else ""
    if spec.full_legend:
        svg.append(f'<g id="legend"{enlarge}>{legend_svg}')
        rows, sbahn_row = [], False
    else:
        sbahn_row = sbahn
        svg.append(f'<g id="legend"{enlarge}><rect x="50" y="50" width="640" height="{legend_h}" '
                   'rx="24" fill="#fff"/>'
                   '<text x="370" y="150" font-size="90" font-weight="700" text-anchor="middle">Wien</text>'
                   f'<text x="370" y="205" font-size="{title_size:.3g}" text-anchor="middle">{title}</text>'
                   '<path d="M90 232H650" stroke="#000" stroke-width="1.5"/>')
    for k, row in enumerate(rows):
        yy = 280 + 50 * k
        # A row has a sample and a text, and with many tram colours a second pair beside it.
        for dx, (fills, casings, text) in zip((0, 300), [row[:3]] + list(row[3:])):
            if fills:
                w = 70 / len(fills)
                outer, inner = (S.TRAM_CASING_W, S.TRAM_W) if fills in ([TRAM_COLOR], [BB_COLOR]) or set(fills) <= set(colored.values()) else (CASING_W, LINE_W)
                if fills == [BUS_COLOR]:
                    outer, inner = BUS_CASING_W, BUS_W
                if frame_scale > 1:
                    outer, inner = outer / frame_scale, inner / frame_scale
                for j, (fill, casing) in enumerate(zip(fills, casings)):
                    svg.append(f'<path d="M{95 + dx + j * w:.1f} {yy}h{w:.1f}" stroke="{casing}" stroke-width="{outer}"/>'
                               f'<path d="M{95 + dx + j * w:.1f} {yy}h{w:.1f}" stroke="{fill}" stroke-width="{inner}"/>')
            svg.append(f'<text x="{185 + dx if fills else 95}" y="{yy + 9}" font-size="26">{escape(text)}</text>')
    if sbahn_row:
        yy = 280 + 50 * len(rows)
        d = f"M95 {yy}h70"
        svg.append(f'<path d="{d}" stroke="#000" stroke-width="{CASING_W}"/><path d="{d}" stroke="{CLOSED_FILL}" '
                   f'stroke-width="{LINE_W}"/><path d="{d}" stroke="#000" stroke-width="{LINE_W}" '
                   f'stroke-dasharray="{CLOSED_DASH}"/><text x="185" y="{yy + 9}" font-size="26">gesperrt (Bauarbeiten)</text>')
    svg.append("</g>")
    km = 1000 * S.PX_PER_M
    sx, sy = ox + width - 60 * frame_scale - 5 * km, oy + height - 70 * frame_scale
    svg.append('<g id="scale" font-size="' + str(24 * frame_scale) + '" font-weight="700" text-anchor="middle">')
    for k in range(5):
        svg.append(f'<rect x="{sx + k * km:.1f}" y="{sy}" width="{km:.1f}" height="{12 * frame_scale}" '
                   f'fill="{"#000" if k % 2 == 0 else "#fff"}" stroke="#000"/>')
    svg.append(f'<text x="{sx:.1f}" y="{sy - 10 * frame_scale}">0</text><text x="{sx + 2.5 * km:.1f}" y="{sy - 10 * frame_scale}">Kilometer</text>'
               f'<text x="{sx + 5 * km:.1f}" y="{sy - 10 * frame_scale}">5</text></g>')
    svg.append(f'<text id="credits" x="{ox + 50 * frame_scale:.6g}" y="{oy + height - 25 * frame_scale:.6g}" font-size="{20 * frame_scale}" fill="#333">'
               + ('Hintergrund, Tunnel, Wendeschleifen und S-Bahn' if trams and sbahn else
                  'Hintergrund, Tunnel und Wendeschleifen' if trams else
                  'Hintergrund, Tunnel, S-Bahn und Wendeschleife' if rapid else 'Hintergrund und Tunnel') +
               ': © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright · '
               + ('U-Bahn und Badner Bahn' if rapid else 'Linien und Stationen') +
               ': Datenquelle: Stadt Wien - https://data.wien.gv.at '
               '(Wiener Linien – Fahrplandaten GTFS Wien), bearbeitet, '
               'CC BY 4.0, https://creativecommons.org/licenses/by/4.0/deed.de</text></svg>')

    if spec.out:
        out = Path(spec.out)
    else:  # a test map
        suffix = f"-{mode}" if len(names) > 1 else ""
        suffix += (f"-tram-{'-'.join(trams)}" if len(trams) < 10 else "-tram-many") if trams else ""
        suffix += "-schnell" if rapid else ""
        suffix += f"-{spec.poster.lower()}" if poster else ""
        suffix += "-farben" if spec.colored else ""
        suffix += (f"-bus-{'-'.join(buses)}" if len(buses) < 10 else "-bus-many") if buses else ""
        suffix += "-hints" if spec.hints else ""
        out = Path("work") / ("-".join(listed).lower() + suffix + ".svg")
    if spec.crop:
        paper = f'width="{page_mm[0]}mm" height="{page_mm[1]}mm"' if poster else f'width="{width:.0f}" height="{height:.0f}"'
        svg[0] = re.sub(r'width="[^"]*" height="[^"]*" viewBox="[^"]*"',
                        f'{paper} viewBox="{ox:.1f} {oy:.1f} {width:.1f} {height:.1f}"', svg[0])
        svg[1] = f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{width:.1f}" height="{height:.1f}" fill="{OUTSIDE}"/>'
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(svg))
    print(f"{out}: {width} x {height} px, {out.stat().st_size / 1e6:.1f} MB")
    print("\n".join(report))
    print("shared:", [{k: (round(s), round(e)) for k, (s, e) in r.items()} for r in shared] or "none")
    print("drawn again on top:", redrawn or "none")
    print("several lines:", {s: v["lines"] for s, v in places.items() if len(v["lines"]) > 1} or "none")
    print("overlaps:", problems or "none")
    print("labels close to another station:", close or "none")
    if sbahn:
        print("stations merged with a U-Bahn station of another name:", merged or "none")


if __name__ == "__main__":
    main()
