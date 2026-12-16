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

Needs work/lines/<line>.json from extract_line.py. The third argument says how
to draw stretches where two lines run together.
Use parallel for the U-Bahn, whose lines run on separate tracks there. Stretches
with three or more lines are not supported. Later lines are drawn on top,
except at the stations in ON_TOP.
"""
import heapq
import json
import math
import re
import sys
from dataclasses import dataclass
from html import escape
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import ImageFont
from pyproj import Transformer
from scipy.spatial import cKDTree
import shapely
import shapely.affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import linemerge, polygonize, substring, unary_union

PX_PER_M = 0.13          # 130 px per km; the Stuttgart map has roughly 125
MARGIN = 60              # px around the city
STEP = 10                # m between samples of the line
SMOOTH = 30              # m, sigma of the smoothing along the line
TUNNEL_MATCH = 40        # m, how close an OSM track must be
MIN_RUN = 100            # m, shorter tunnel or open sections are absorbed
LABEL_GAPS = (5, 10, 16)  # px from the marker, tried in this order
OTHER_CLEAR = 12         # px, a label closer than this to another station is misleading
OTHER_COST = 15          # px² of overlap that each px too close counts as
FONT = "Ubuntu Sans"
FONT_FILE = "assets/fonts/UbuntuSans[wdth,wght].ttf"
LINE_W, CASING_W = 9, 12
CASING = {"U1": "#5a0006", "U2": "#42243f", "U3": "#5c3000", "U4": "#1d3d26", "U6": "#3b2813"}
SHARED_DIST = 25         # m, lines closer than this count as running together ...
SHARED_MIN = 200         # m, ... if it goes on for at least this long
SHARED_FADE = 250        # m, over which lines return to their own route
PARALLEL_GAP = 10.5      # px between the middles of parallel lines
# Exceptions at single stations, decided by the user.
# Lines that run beside each other there, although further apart than SHARED_DIST:
BESIDE = [("U2", "U4", "Karlsplatz")]
BESIDE_DIST, BESIDE_MIN = 90, 100  # m, used there instead of SHARED_DIST and SHARED_MIN
# (upper line, lower line, station), where the order of the lines is the other way round:
ON_TOP = [("U1", "U2", "Praterstern")]
# Labels that always go to the left of their station on A3; the others make room for them:
LABEL_LEFT = {"Museumsquartier", "Burggasse-Stadthalle"}
# On posters, these names can be left, top left or bottom left of their station:
POSTER_LEFT_SIDE = {"Karlsplatz"}
# On posters, these names go only at these positions (numbers in place_label's list):
POSTER_LABEL_AT = {"Gersthof": (5,)}  # bottom left: on the left (A1), Schöffelg. had to go on the line (colour poster)
# On posters, these U-Bahn names are split like this:
POSTER_BREAKS = {"Museumsquartier": ["Museums-", "quartier"]}
# Trams: one colour for all lines, thinner than the U-Bahn.
TRAM_COLOR, TRAM_CASING = "#C00808", "#5e0404"
TRAM_W, TRAM_CASING_W = 4, 5.5
TRAM_STOP_R, TRAM_END_R = 2.3, 3.6
TRAM_END_SIZE, TRAM_NAME_SIZE, TRAM_NUMBER_SIZE = 13, 11, 12  # px
TRAM_APART = 25          # m, directions further apart than this are drawn separately ...
BB_COLOR, BB_CASING = "#0A295D", "#04122b"  # Badner Bahn, colour from the feed
BB_DASH = 8              # px, length of each stripe where it shares track with trams
CUT = {"BB": "Schönbrunner Allee"}         # last stop drawn; the line then leaves the city
CUT_LABEL = {"BB": "BB nach Baden"}
STOP_ALIAS = {("BB", "Oper"): "Oper/Karlsplatz"}  # the same stop, but with another name
# From the user. Loops on two levels are too close together to tell apart by distance:
# at these ends, these lines turn in the tunnel and all others above ground.
LOOP_TUNNEL = {"Schottentor": {"37", "38", "40", "41", "42"}}
# With one end label per level (hints), these lines' label goes to the nearest free spot left of the
# stop's tram dot, "below" or "above" it, instead of beside the name (user: 43 and 44 below U2, beside
# their loop; that leaves room below the name for the tunnel lines' label in two rows). On A0, the
# tunnel lines' label also goes left of the dot, above it, closer to the stop (user: Landesgerichtsstraße
# moves left to make room); on A1 it stays beside the name (user: "perfect"). (page, stop): {lines: where}
_43, _TUNNEL = frozenset({"43", "44"}), frozenset({"37", "38", "40", "41", "42"})
NUMBERS_LEFT = {("A1", "Schottentor"): {_43: "below"}, ("A0", "Schottentor"): {_43: "below", _TUNNEL: "above"}}
NUMBERS_LEFT_R = 250     # m, how far from the dot it may go
LOOP_CLOSE, LOOP_SIDE = 10, 60  # m: directions this close for this long count as side by side
LOOP_MAX = 1500          # m, how far from an end to look for that
LOOP_STEP, LOOP_SMOOTH = 4, 4  # m, finer than for lines, because loops are small
TRAM_BRANCH_MIN = 150    # m, ... if that goes on for at least this long
BUS_BRANCH_GAP = 60      # m, a bus's other direction that comes this close to the main line for a shorter stretch only crosses it
TRAM_BESIDE_MIN = 300    # m, trams covering a U-Bahn line for this long are moved beside it
TRAM_SHARED_MIN = 100    # m, trams this long within TRAM_APART of each other share one path
# Own tracks (`farben`): every line beside the others, none on top of another.
OWN_W, OWN_CASING_W = 2.9, 4.0  # px; with its outline, a line is 0.39 mm wide on A1 (the user asked for about 0.40)
OWN_EPS = 1.5            # m, lines this close and parallel are on the same path ...
OWN_MIN = 40             # m, ... if that goes on for this long (shorter are crossings)
OWN_KEEP = 2             # lines stay side by side until they're this many line widths apart
OWN_LOOK = 120           # m, how far to look for where a line goes when another one ends
OWN_END = 40             # m, the direction of the shared track at its end is taken over this length
OWN_SMOOTH = 25          # m, sigma for the change of position where lines join or leave
OWN_NEXT_MIN = 60        # m, lines side by side for this long have different colours
OWN_TWICE = 1000         # m, lines that share track and cross twice this close are listed, to check
TRAM_TUNNEL_MATCH = 15   # m, how close an OSM tram tunnel must be
# Buses (A0 poster): all day lines in one blue, thinner than trams (user). The feed gives
# them the Badner Bahn's colour; this blue is Claude's choice, about as far from the
# S-Bahn blue as from the Badner Bahn and U2 (0.20 in OKLab).
BUS_COLOR, BUS_CASING = "#2a52be", "#07153d"
BUS_W, BUS_CASING_W = 2.6, 3.6  # px, like TRAM_W and TRAM_CASING_W
BUS_STOP_R, BUS_END_R = 1.8, 2.8  # px; dots without names (user)
BUS_BESIDE_MIN = 150     # m, buses covering a U-Bahn, S-Bahn or tram line for this long are moved beside it
BUS_STOP_MERGE = 100     # m, both directions' stops of a name share one dot only this close along the line
BUS_BADGE_GAPS = (3, 9)  # px, a badge at a bus end's own dot tries these distances from it
# The full legend's data dates (full_legend); update them with a new feed or OSM download.
LEGEND_STAND = ["Datenstand: Fahrplan der Wiener Linien vom 14. 12. 2026, Linien und Haltestellen wie am Dienstag, 12. 1. 2027;",
                "S-Bahn und Hintergrund: OpenStreetMap vom 1. und 2. 12. 2026"]
BUS_HUB = 100            # m, bus ends this close to a U-Bahn station have their numbers beside its name (user)
# Bus lines that leave the city are cut at its limits, like the S-Bahn: "71A nach Schwechat".
BUS_EXIT = {"26A": "Groß-Enzersdorf", "70A": "Kledering", "71A": "Schwechat"}
BUS_OUTSIDE = 150        # m, stops further out than this are listed, if the line isn't in BUS_EXIT
# Tram/S-Bahn crossings where OSM's levels are wrong, from the user (2026-12-13; they confirmed all
# others): (tram line, S-Bahn line, nearest S-Bahn station) -> "S" or "tram".
TRAM_CROSSING = {
    ("1", "S", "Wien Mitte"): "tram",
    ("2", "S45", "Wien Ottakring"): "S",
    # New feed of 2026-12-14: 25, 26 and 27 pass under S1 between Hoßplatz and Floridsdorf (user, 2026-12-15)
    ("25", "S1", "Wien Floridsdorf"): "S",
    ("26", "S1", "Wien Floridsdorf"): "S",
    ("27", "S1", "Wien Floridsdorf"): "S",
}
# Bus/S-Bahn crossings where OSM doesn't say which is on top (see bus_s_top): (bus line,
# nearest S-Bahn station) -> "S" or "bus", from the user. Not listed: the bus is drawn on top.
BUS_CROSSING = {
    ("12A", "Wien Westbahnhof"): "bus",
    ("42A", "Wien Gersthof"): "bus",
    ("47A", "Wien Penzing"): "S",
    ("47A", "Wien Hütteldorf"): "S",
    ("5B", "Wien Heiligenstadt"): "S",    # 5B and 11A pass under S40 and S45 at the bus station
    ("11A", "Wien Heiligenstadt"): "S",
    ("95A", "Wien Aspern Nord"): "bus",
}
TRAM_NAME_LINES = 3      # this many lines must meet at a stop for it to get a name
SAME_STATION = 300       # m, how close a tram stop must be to a U-Bahn station to use its name
# All tram lines that run on REF_DATE (see extract_line.py), and the Badner Bahn; "all" stands for these.
FINAL_TRAMS = ("1 2 5 6 9 10 11 12 18 25 26 27 30 31 37 38 40 41 42 43 44 46 49 52 60 62 71 D O BB").split()
SHORT_GASSE = False      # posters set this: also shorten gasse to g.
SHORT_PLATZ = False      # schnell sets this and SHORT_GASSE: also platz to pl. and bahnhof to bf. (user)
POSTER_TRAM_SIZES = (19, 17, 16)  # like TRAM_END_SIZE, TRAM_NAME_SIZE and TRAM_NUMBER_SIZE; 17 px is 4.7 pt on A1
ROW_NUMBERS = 4          # labels with more line numbers than this have at least two rows

# Posters: the map is larger than on A3 (zoom: on A1 twice as wide and high), but
# text, lines and dots have the same size in px. Every tram stop gets a name.
# The legend, scale bar and credits are enlarged by frame_scale. On A1, text and lines
# have about the same size on paper as on A3, and so have the legend, scale bar and
# credits (user, 2026-12-16: twice as large, they were "huge"; A3 is balanced). On A0,
# the map is twice as large as on A1, and everything else is 71% of its size on A1
# (user, 2026-12-12: less crowded; tram names 3.3 pt); its legend stays at 2x (user).
POSTERS = {"A1": ((841, 594), 2, 1), "A0": ((1189, 841), 4, 2)}  # page in mm, zoom, frame_scale
NAME_GAPS = (3, 5, 8, 12, 17)  # px from the dot, for tram names placed together
NAME_CLEAR = 8           # px, tram names closer than this to another stop are misleading ...
NAME_CLOSER = 5          # px, ... and so are names that aren't this much closer to their own
NAME_WRONG_STOP = 40     # px² of overlap that each px too close to another stop counts as
NAME_SPACE = 3           # px of space around each name, so that two names don't look like one
NAME_CLUSTER = 200       # m, dots with the same name this close together share one name
NAME_KEEP = 130          # the best positions for each name to choose from
# Line numbers along the lines (user, 2026-12-13), trams and buses: next to every junction where
# someone following a line could take a wrong turn: where a line turns while another goes straight on,
# or where lines join or split. Not at plain crossings of trams (but of buses), and not where a line
# only ends (its end label shows it). A stretch gets its numbers once in the middle if it's short, else close to each such end.
HINT_NEAR = 400          # m, numbers go this close to the junction (about 15 mm on A0)
HINT_END = 300           # m, a line that joins or leaves this close to one of its ends only ends there
HINT_BUS_CROSSINGS = True  # plain crossings of buses count as junctions too (user, rule B plus these)
HINT_CURVE = 60          # degrees, the numbers of one stretch may turn this much along a curve
HINT_TURN = 35           # degrees, a line turns at a junction if its direction changes this much
HINT_BEND = 1.5          # px, the line may curve this far from straight under the numbers
HINT_GAP = "\u00a0\u00a0"  # between the numbers, where the line shows (user: "the line is it"); no-break, so SVG keeps both
HINT_ONE_WAY = 25        # m, a direction runs along a stretch if its shape is this close
HINT_ARROW = (8, 9)      # px, width and height of the triangle that shows a one-way line (user: ▶ ◀, the line is its pole)
HINT_MIN_RUN = 12        # px, shorter changes of the lines on a path are where lines cross
NAME_ROUNDS, NAME_SEEDS = 400, (1, 2, 3)  # rounds of looking for the best combination, once per seed
# Schnellverbindungen (`schnell`): U-Bahn, S-Bahn (OSM, see extract_sbahn.py) and Badner Bahn.
# Lines in this order; later ones go on the path of earlier ones where they share track.
S_LINES = "S S1 S2 S3 S4 S7 S40 S45 S50 S60 S80".split()
S_BLUE, S_PINK, S_GREEN = "#159dd9", "#fd8fb4", "#bdd542"  # OSM's colours: most lines, Stammstrecke, S45
S_COLOR = {"S": S_PINK, "S45": S_GREEN}  # the user's two busiest corridors; all others are blue
S_APART = 25             # m, both directions are averaged where they're closer than this
S_OUTSIDE_MIN = 300      # m, shorter pieces in the city, of lines that leave it, are left out
S_SHARED, S_SHARED_MIN = 40, 200  # m, lines this close for this long are drawn on one path
S_SHARED_BLUE = 70       # m, ... and blue lines this close (the user wants one blue line for them),
S_BLUE_BRIDGE, S_BLUE_FADE = 400, 250  # m, where stretches this close together are joined; and the fade
# From the user: S60 runs under the Stammstrecke from Meidling to Südtiroler Platz, and S80
# and S60 are one line from there to Grillgasse. Only between those stations, so that
# lines join smoothly (S60 at Hauptbahnhof). (line: (the line it follows, within m, between))
S_EASE = {"S60": ("Wien Hauptbahnhof", 900)}  # m before the station where it joins, it curves into the line
S_FOLLOW = {"S60": ("S", 300, ("Wien Meidling", "Wien Hauptbahnhof")),
            "S80": ("S60", 250, ("Wien Hauptbahnhof", "Wien Simmering"))}  # S80 ends at Hbf: on S60
STAMM_LINES, STAMM_MIN = {"S1", "S2", "S3", "S4", "S7"}, 50  # these follow the Stammstrecke (S) for this long
S_SAME = 400             # m, a station this close to one with the same name is the same (Leopoldau: 328)
# On this map, these names go only at these positions (numbers in place_label's list):
RAPID_LABEL_AT = {"Südtiroler Pl. - Hbf.": (3, 7)}  # below: above, it's beside Quartier Belvedere
# Stations that are U-Bahn stations under another name; they use its marker and name (user).
RAPID_SAME = {"Wien Mitte": "Mitte-Landstraße", "Wien Hauptbahnhof": "Südtiroler Pl. - Hbf."}
RAPID_CHECK = 250        # m, other stations this close to a U-Bahn station are listed, to check
BB_STOP_R = 2.8          # px, Badner Bahn stops that no other line shares: dots without names
RAPID_BB_W, RAPID_BB_CASING_W = 6, 8.5  # px, the Badner Bahn on this map
CLOSED_FILL, CLOSED_DASH = "#ffd200", 7  # closed for repairs: yellow and black, as on the Stuttgart map
CLOSED_MIN = 200         # m, shorter closed pieces come from differences in the relations where they end
EXIT_SIZE = 16           # px, "S2 nach Mödling" where lines leave the city
DISTRICT_COLOR = "#b48ad0"  # district boundaries and numbers, like the city boundary (user, 2026-12-16)
DISTRICT_W = 1.2         # px; the city boundary is 2.5
DISTRICT_SIZE = 34       # px, the Roman numbers
DISTRICT_SPACING = 0.15  # em between letters, as on the Stuttgart map
DISTRICT_CLEAR = 10      # px from lines and stops
DASH = 9                 # px, length of each stripe
BASE, OUTSIDE, GREEN, WATER = "#f2efe9", "#fafafa", "#d5e5cc", "#a9c8d6"
ROADS = [("secondary", 2.2), ("primary", 3.2), ("trunk", 4.2), ("motorway", 4.2)]

TO_M = Transformer.from_crs(4326, 31256, always_xy=True)


def metres(points):
    return [TO_M.transform(x, y) for x, y in points]


def load(osm, name):
    return json.loads((osm / f"{name}.json").read_text())["elements"]


def way(element):
    # Overpass uses null for points outside the query area.
    return metres((p["lon"], p["lat"]) for p in element.get("geometry") or [] if p)


def area(element):
    if element["type"] == "way":
        pts = way(element)
        return Polygon(pts).buffer(0) if len(pts) >= 4 and pts[0] == pts[-1] else Polygon()
    rings = {"outer": [], "inner": []}
    for m in element.get("members", []):
        if m["type"] == "way":
            pts = way(m)
            if len(pts) >= 2:
                rings["inner" if m.get("role") == "inner" else "outer"].append(LineString(pts))
    outer, inner = (unary_union(list(polygonize(unary_union(rings[k])))) if rings[k] else Polygon()
                    for k in ("outer", "inner"))
    return outer.difference(inner)


def background_area(osm, name, city, min_area, tolerance):
    merged = unary_union([a for a in map(area, load(osm, name)) if not a.is_empty])
    merged = merged.intersection(city)
    parts = [p for p in getattr(merged, "geoms", [merged]) if p.geom_type == "Polygon" and p.area >= min_area]
    return unary_union(parts).simplify(tolerance)


def smooth(pts, sigma=None, step=STEP):
    sigma = sigma or SMOOTH
    r = round(3 * sigma / step)
    out = []
    for i in range(len(pts)):
        k = min(r, i, len(pts) - 1 - i)  # symmetric window, so ends don't move
        w = [math.exp(-0.5 * (j * step / sigma) ** 2) for j in range(-k, k + 1)]
        out.append(tuple(sum(a * pts[i + j][c] for a, j in zip(w, range(-k, k + 1))) / sum(w) for c in (0, 1)))
    return LineString(out)


def cumulative(line):
    xy = np.array(line.coords)
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])


def left_normal(line, s):
    a, b = line.interpolate(max(s - STEP, 0)), line.interpolate(min(s + STEP, line.length))
    d = math.hypot(b.x - a.x, b.y - a.y)
    return np.array([-(b.y - a.y) / d, (b.x - a.x) / d])


def shared_runs(a, b, max_dist=SHARED_DIST, min_length=SHARED_MIN):
    """Stretches (start, end) along a that run close to b."""
    runs, start = [], None
    n = int(a.length // STEP)
    for i in range(n + 2):
        near = i <= n and a.interpolate(i * STEP).distance(b) <= max_dist
        if near and start is None:
            start = i * STEP
        elif not near and start is not None:
            if (i - 1) * STEP - start >= min_length:
                runs.append((start, (i - 1) * STEP))
            start = None
    return runs


def join_shared(lines, mode, beside=()):
    """Move lines that run together onto one path (stripes) or side by side (parallel).

    beside lists extra places as ({line, line}, point), see BESIDE.
    Returns the new lines, a function that converts positions from the old to
    the new lines, and the shared sections as {line: (start, end)} (new positions).
    """
    half = PARALLEL_GAP / 2 / PX_PER_M if mode == "parallel" else 0
    cum = {k: cumulative(g) for k, g in lines.items()}
    move = {k: np.zeros((len(g.coords), 2)) for k, g in lines.items()}
    found = []
    for na, nb in combinations(lines, 2):
        a, b = lines[na], lines[nb]
        runs = shared_runs(a, b)
        for pair, point in beside:
            if pair == {na, nb}:
                runs += [r for r in shared_runs(a, b, BESIDE_DIST, BESIDE_MIN)
                         if substring(a, *r).distance(point) < 100]
        for sa, ea in runs:
            ta, tb = b.project(a.interpolate(sa)), b.project(a.interpolate(ea))
            # Which side of a is b on, just before the shared section? Keep it
            # there; if b leaves on the other side, they cross after the section.
            before = min(max(ta + (150 if ta > tb else -150), 0), b.length)
            s0 = max(sa - 150, 0)
            pa, pb = a.interpolate(s0), b.interpolate(before)
            side = 1 if np.dot([pb.x - pa.x, pb.y - pa.y], left_normal(a, s0)) >= 0 else -1

            def target(point, other, sign):
                q = other.interpolate(other.project(point))
                mid = np.array([(point.x + q.x) / 2, (point.y + q.y) / 2])
                return mid + sign * half * left_normal(a, a.project(point)) - [point.x, point.y]

            ranges = {na: (sa, ea), nb: (min(ta, tb), max(ta, tb))}
            for name, other, sign in ((na, b, -side), (nb, a, side)):
                g, (s, e) = lines[name], ranges[name]
                first, last = (target(g.interpolate(x), other, sign) for x in (s, e))
                for i, pos in enumerate(cum[name]):
                    if s <= pos <= e:
                        move[name][i] += target(Point(g.coords[i]), other, sign)
                    else:
                        gap, edge = (s - pos, first) if pos < s else (pos - e, last)
                        if gap < SHARED_FADE:
                            move[name][i] += edge * (1 + math.cos(math.pi * gap / SHARED_FADE)) / 2
            found.append(ranges)
    new = {k: smooth([tuple(q) for q in np.array(g.coords) + move[k]]) if move[k].any() else g
           for k, g in lines.items()}
    new_cum = {k: cumulative(g) for k, g in new.items()}

    def convert(name, pos):
        return float(np.interp(pos, cum[name], new_cum[name]))

    return new, convert, [{k: (convert(k, s), convert(k, e)) for k, (s, e) in r.items()} for r in found]


def centreline(data):
    """Average both directions, then smooth. Both ends stay where they are."""
    d0, d1 = (LineString(metres(data["directions"][d]["shape"])) for d in ("0", "1"))
    n = round(d0.length / STEP)
    pts = []
    for i in range(n + 1):
        p = d0.interpolate(i / n, normalized=True)
        q = d1.interpolate(d1.project(p))
        pts.append(((p.x + q.x) / 2, (p.y + q.y) / 2))
    line = smooth(pts)
    return line, max(Point(p).distance(line) for p in pts)


def stations(data, line):
    by_name = {}
    for d in data["directions"].values():
        for s in d["stops"]:
            by_name.setdefault(s["name"], []).append(metres([(s["lon"], s["lat"])])[0])
    result = []
    for name, pts in by_name.items():
        p = Point(sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))
        result.append((line.project(p), name, p.distance(line)))
    return sorted(result)


def tunnel_runs(osm, name, line):
    """(start, end, in_tunnel) along the line, from the nearest OSM track of this line."""
    tracks = [(LineString(way(e)), e["tags"].get("tunnel") == "yes")
              for e in load(osm, "subway")
              if name in (e["tags"].get("ref"), e["tags"].get("name")) and len(way(e)) >= 2]
    n, flags, unmatched = round(line.length / STEP), [], 0
    for i in range(n):
        p = line.interpolate((i + 0.5) / n, normalized=True)
        dist, tunnel = min((g.distance(p), t) for g, t in tracks)
        if dist > TUNNEL_MATCH:
            unmatched += 1
            tunnel = flags[-1] if flags else False
        flags.append(tunnel)
    step = line.length / n
    runs = []
    for i, f in enumerate(flags):
        if runs and runs[-1][2] == f:
            runs[-1][1] = (i + 1) * step
        else:
            runs.append([i * step, (i + 1) * step, f])
    while len(runs) > 1 and min(b - a for a, b, _ in runs) < MIN_RUN:
        k = min(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        runs[k][2] = not runs[k][2]
        joined = []
        for run in runs:
            if joined and joined[-1][2] == run[2]:
                joined[-1][1] = run[1]
            else:
                joined.append(run)
        runs = joined
    return runs, unmatched * step


def font(size, bold):
    f = ImageFont.truetype(FONT_FILE, size * 10)  # 10x for accurate widths
    f.set_variation_by_name("Bold" if bold else "Regular")
    return f


def abbreviate(name):
    name = name.replace("straße", "str.").replace("Straße", "Str.")
    if SHORT_GASSE:
        name = re.sub(r"gasse\b", "g.", re.sub(r"Gasse\b", "G.", name))
    if SHORT_PLATZ:  # and bahnhof to bf. (Westbf., Franz-Josefs-Bf.)
        name = re.sub(r"platz\b", "pl.", re.sub(r"Platz\b", "Pl.", name))
        name = re.sub(r"bahnhof\b", "bf.", re.sub(r"Bahnhof\b", "Bf.", name))
    return name


def split_name(name):
    name = abbreviate(name)
    if len(name) <= 13:
        return [name]
    cuts = [i + 1 for i, c in enumerate(name) if c == "-"] or [i + 1 for i, c in enumerate(name) if c == " "]
    if not cuts:
        return [name]
    cut = min(cuts, key=lambda c: abs(c - len(name) / 2))
    return [name[:cut].strip(), name[cut:].strip()]


def place_label(marker, lines, size, bold, route, taken, frame, others, left_only=False,
                gaps=LABEL_GAPS, extra=None, left_side=False, only=None):
    """Try eight positions around the marker, then the same ones further away.

    Besides overlaps, being close to another station's marker (others) counts
    against a position, because the label would seem to belong there.
    extra(box) can add to the cost, such as for a badge beside the label.
    Returns (cost, overlap, anchor, x, top, box).
    """
    f = font(size, bold)
    w = max(f.getlength(s) for s in lines) / 10 + 4
    h = len(lines) * size * 1.1
    mx0, my0, mx1, my1 = marker.bounds
    near = box(mx0 - 500, my0 - 200, mx1 + 500, my1 + 200)
    route = route.intersection(near)
    taken = [o for o in taken if o.intersects(near)]
    x, y, hw, hh = (mx0 + mx1) / 2, (my0 + my1) / 2, (mx1 - mx0) / 2, (my1 - my0) / 2
    best = None
    for gap in gaps:
        g, v, c, d = hw + gap, hh + gap, (hw + gap) * 0.75, (hh + gap) * 0.75
        options = [("start", x + g, y - h / 2), ("end", x - g, y - h / 2),
                   ("start", x + c, y - d - h), ("start", x + c, y + d),
                   ("end", x - c, y - d - h), ("end", x - c, y + d),
                   ("middle", x, y - v - h), ("middle", x, y + v)]
        if left_side:
            options = [o for o in options if o[0] == "end"]
        if only is not None:  # numbers in the list above
            options = [options[k] for k in only]
        for anchor, ax, top in options[1:2] if left_only else options:
            left = {"start": ax, "end": ax - w, "middle": ax - w / 2}[anchor]
            b = box(left, top, left + w, top + h)
            overlap = b.intersection(route).area + sum(b.intersection(o).area for o in taken) + b.difference(frame).area
            cost = overlap + OTHER_COST * sum(max(0, OTHER_CLEAR - b.distance(o)) for o in others)
            if extra and (best is None or cost < best[0]):
                cost += extra(b)
            if best is None or cost < best[0] - 0.01:
                best = (cost, overlap, anchor, ax, top, b)
        if best[0] <= 0.01:
            break
    return best


def oklab(hex_color):
    """sRGB to OKLab, a colour space where averages look like real mixtures."""
    lin = [((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92
           for c in (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))]
    m = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                  [0.0883024619, 0.2817188376, 0.6299787005]]) @ lin
    return np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                     [0.0259040371, 0.7827717662, -0.8086757660]]) @ np.cbrt(m)


def from_oklab(lab):
    lms = (np.array([[1, 0.3963377774, 0.2158037573], [1, -0.1055613458, -0.0638541728],
                     [1, -0.0894841775, -1.2914855480]]) @ lab) ** 3
    lin = np.array([[4.0767416621, -3.3077115913, 0.2309699292], [-1.2684380046, 2.6097574011, -0.3413193965],
                    [-0.0041960863, -0.7034186147, 1.7076147010]]) @ lms
    srgb = [1.055 * c ** (1 / 2.4) - 0.055 if c > 0.0031308 else 12.92 * c for c in np.clip(lin, 0, 1)]
    return "#" + "".join(f"{round(min(max(c, 0), 1) * 255):02x}" for c in srgb)


def lighter(c):
    """Halfway to white, the colour of tunnels."""
    return "#" + "".join(f"{round(int(c[i:i + 2], 16) * .5 + 255 * .5):02x}" for i in (1, 3, 5))


def darker(color, by=0.45):
    lab = oklab(color)
    return from_oklab(np.array([lab[0] * by, lab[1] * by, lab[2] * by]))


# Colour poster (`farben`): Tableau 10 (Tableau's default since 2016), chosen by the
# user over Paul Tol's "muted" set (2026-12-03). It replaced four colours, which only
# had to differ between lines side by side (commit b4c58e1). spread_colours() assigns them.
OWN_PALETTE = ["#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f", "#edc948", "#b07aa1", "#ff9da7",
               "#9c755f", "#bab0ac"]
SPREAD_ROUNDS, SPREAD_SEEDS = 60, range(1, 21)  # local search for spread_colours(), once per seed


def turn(a, b):
    """Angle between two directions (0 to pi)."""
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


def heading(line, s):
    a, b = line.interpolate(max(s - 6, 0)), line.interpolate(min(s + 6, line.length))
    return math.atan2(b.y - a.y, b.x - a.x)


class Tracks:
    """OSM's tram tracks as a network that can only be used in the direction of travel."""

    def __init__(self, osm):
        self.edges, points, self.out = [], {}, {}
        for w in load(osm, "tram_tracks"):
            tags, ids = w["tags"], w["nodes"]
            points.update(zip(ids, metres((q["lon"], q["lat"]) for q in w["geometry"])))
            preferred = tags.get("railway:preferred_direction")
            one_way = tags.get("oneway") == "yes" or preferred in ("forward", "backward")
            backward = one_way and tags.get("oneway") != "yes" and preferred == "backward"
            for a, b in zip(ids, ids[1:]):
                if a != b and not backward:
                    self.edges.append((a, b, tags))
                if a != b and (backward or not one_way):
                    self.edges.append((b, a, tags))
        self.lines = [LineString([points[a], points[b]]) for a, b, _ in self.edges]
        self.angle = [math.atan2(points[b][1] - points[a][1], points[b][0] - points[a][0]) for a, b, _ in self.edges]
        for k, (a, _, _) in enumerate(self.edges):
            self.out.setdefault(a, []).append(k)
        self.tree = shapely.STRtree(self.lines)
        in_tunnel = [e[2].get("tunnel") == "yes" for e in self.edges]
        self.tunnels = unary_union([g for g, x in zip(self.lines, in_tunnel) if x])
        self.surface = unary_union([g for g, x in zip(self.lines, in_tunnel) if not x])

    def near(self, point, angle, radius=20):
        return {int(k): self.lines[k].distance(point) for k in self.tree.query(point.buffer(radius))
                if self.lines[k].distance(point) <= radius and turn(self.angle[k], angle) < math.radians(50)}

    def route(self, starts, goals, guide=None, avoid=None, limit=4000):
        """Cheapest way from one of the starts to one of the goals ({edge: extra cost}), without
        sharp turns. With a guide, it stays close to that line. Returns (cost, edges)."""
        queue, done, best = [(3 * d, k, -1) for k, d in starts.items()], {}, None
        heapq.heapify(queue)
        while queue:
            cost, k, before = heapq.heappop(queue)
            if best and cost >= best[0]:
                break
            if k in done:
                continue
            done[k] = before
            if k in goals and (best is None or cost + 3 * goals[k] < best[0]):
                best = cost + 3 * goals[k], k
            for m in self.out.get(self.edges[k][1], ()):
                if avoid and avoid(m):
                    continue
                if m in done or self.edges[m][1] == self.edges[k][0] or turn(self.angle[m], self.angle[k]) > math.radians(70):
                    continue
                g = self.lines[m]
                away = min(g.interpolate(0.5, normalized=True).distance(guide), 30) if guide else 0
                if cost + g.length * (1 + away / 4) <= limit:
                    heapq.heappush(queue, (cost + g.length * (1 + away / 4), m, k))
        if best is None:
            return None
        way_ = [best[1]]
        while done[way_[-1]] != -1:
            way_.append(done[way_[-1]])
        return best[0], way_[::-1]


def split_point(arrive, depart):
    """Where two directions stop running side by side near an end: positions on both."""
    beside, s = 0, arrive.length
    while s > max(arrive.length - LOOP_MAX, 0):
        q = arrive.interpolate(s)
        at = depart.project(q)
        parallel = (q.distance(depart) <= LOOP_CLOSE and at < LOOP_MAX
                    and turn(heading(arrive, s), heading(depart, at) + math.pi) < math.radians(30))
        beside = beside + 3 if parallel else 0
        if beside >= LOOP_SIDE:
            s += LOOP_SIDE - 3
            return s, depart.project(arrive.interpolate(s))
        s -= 3
    return None


def turning_loop(tracks, arrive, depart, s, t, tunnel=None):
    """The whole way round at an end: from position s on arrive, past the arrival
    and departure stops, to position t on depart. tunnel: True if the stops must be
    in a tunnel, False if the loop can't use one, None for either. Returns (line, tunnel flag per
    vertex, True if it follows OSM's tracks)."""
    end, start = Point(arrive.coords[-1]), Point(depart.coords[0])
    way_in, way_out = substring(arrive, s, arrive.length), substring(depart, 0, t)
    at_end, at_start = tracks.near(end, heading(arrive, arrive.length)), tracks.near(start, heading(depart, 0))
    def in_tunnel(k):
        return tracks.edges[k][2].get("tunnel") == "yes"

    if tunnel is not None:
        at_end, at_start = ({k: d for k, d in v.items() if in_tunnel(k) == tunnel} for v in (at_end, at_start))
    avoid = in_tunnel if tunnel is False else None
    # Several tracks can be close to the arrival stop: try each of them and
    # keep the cheapest way round.
    path_, best = None, math.inf
    from_split = tracks.near(arrive.interpolate(s), heading(arrive, s))
    to_split = tracks.near(depart.interpolate(t), heading(depart, t))
    for k, away in at_end.items():
        first = tracks.route(from_split, {k: away}, way_in if way_in.length > 1 else None, avoid)
        if not first or first[0] >= best:
            continue
        # If both stops are on the same piece of track, the tram only has to go round
        # if it would otherwise have to drive backwards.
        if k in at_start and tracks.lines[k].project(start) >= tracks.lines[k].project(end) - 1:
            second = 0, [k]
        else:
            goals = {g: d for g, d in at_start.items() if g != k}
            second = tracks.route({k: 0}, goals, None, avoid) if goals else None
        third = second and tracks.route({second[1][-1]: 0}, to_split, way_out if way_out.length > 1 else None,
                                        avoid)
        if third and first[0] + second[0] + third[0] < best:
            best = first[0] + second[0] + third[0]
            path_ = first[1] + second[1][1:] + third[1][1:]
    if path_:
        coords = [tracks.lines[path_[0]].coords[0]] + [tracks.lines[k].coords[1] for k in path_]
        raw = LineString(coords)
        bounds = np.cumsum([tracks.lines[k].length for k in path_])
        # Start and end exactly where the two directions separate.
        a = tracks.lines[path_[0]].project(arrive.interpolate(s))
        last = tracks.lines[path_[-1]]
        b = raw.length - last.length + last.project(depart.interpolate(t))
    else:
        raw = LineString([*way_in.coords, *way_out.coords])
        a, b, bounds = 0, raw.length, None
    if b - a < 2 * LOOP_STEP:
        return None
    n = max(round((b - a) / LOOP_STEP), 4)
    at = np.linspace(a, b, n + 1)
    line = smooth([(q.x, q.y) for q in (raw.interpolate(x) for x in at)], LOOP_SMOOTH, LOOP_STEP)
    if bounds is None:
        return line, [False] * (n + 1), False
    flags = [tracks.edges[path_[min(int(np.searchsorted(bounds, x)), len(path_) - 1)]][2].get("tunnel") == "yes"
             for x in at]
    return line, flags, True


def load_tram(n):
    """A tram line with its directions as lines in metres, cut off and renamed as set above."""
    data = json.loads(Path(f"work/lines/{n}.json").read_text())
    for d, v in data["directions"].items():
        v["line"] = LineString(metres(v["shape"]))
        names = [s["name"] for s in v["stops"]]
        if n in CUT:
            i = names.index(CUT[n])
            at = v["line"].project(Point(metres([(v["stops"][i]["lon"], v["stops"][i]["lat"])])[0]))
            if names[0] == "Oper":
                v["line"], v["stops"] = substring(v["line"], 0, at), v["stops"][:i + 1]
            else:
                v["line"], v["stops"] = substring(v["line"], at, v["line"].length), v["stops"][i:]
        for s in v["stops"]:
            s["name"] = STOP_ALIAS.get((n, s["name"]), s["name"])
    return data


def tram_route(data, tracks, name):
    """The main line, a line for each stretch where direction 1 takes another
    route, and the turning loops as (line, tunnel flags, follows OSM, end stop).
    Without tracks (buses), there are no loops."""
    d0, d1 = (data["directions"][d]["line"] for d in ("0", "1"))
    ranges, loops = {"0": [0, d0.length], "1": [0, d1.length]}, []
    for x, y, arrive, depart in (("0", "1", d0, d1), ("1", "0", d1, d0)):
        stop = data["directions"][x]["stops"][-1]["name"]
        if stop == CUT.get(name) or tracks is None:
            continue
        s, t = split_point(arrive, depart) or (arrive.length, 0)
        loop = turning_loop(tracks, arrive, depart, s, t, name in LOOP_TUNNEL[stop] if stop in LOOP_TUNNEL else None)
        if loop:
            loops.append((*loop, stop))
            ranges[x][1], ranges[y][0] = s, t
    (a0, b0), (a1, b1) = ranges["0"], ranges["1"]
    d0, d1 = substring(d0, a0, b0), substring(d1, a1, b1)
    n, pts = round(d0.length / STEP), []
    for i in range(n + 1):
        p = d0.interpolate(i / n, normalized=True)
        q = d1.interpolate(d1.project(p))
        pts.append(((p.x + q.x) / 2, (p.y + q.y) / 2) if p.distance(q) <= TRAM_APART else (p.x, p.y))
    line = smooth(pts)
    far = [i * STEP for i in range(int(d1.length // STEP) + 1) if d1.interpolate(i * STEP).distance(d0) > TRAM_APART]
    runs = []
    # A bus's other direction that only crosses the main line is still on its own street (9A at
    # Gatterholzgasse, user); for trams, every return to the main line ends a stretch.
    join = BUS_BRANCH_GAP if tracks is None else STEP
    for s in far:
        if runs and s - runs[-1][1] <= join:
            runs[-1][1] = s
        else:
            runs.append([s, s])
    branches = []
    for s, e in runs:
        if e - s >= TRAM_BRANCH_MIN:
            s, e = max(s - 40, 0), min(e + 40, d1.length)
            mid = [d1.interpolate(x) for x in np.arange(s, e, STEP)]
            mid = [line.interpolate(line.project(mid[0])), *mid, line.interpolate(line.project(mid[-1]))]
            branches.append(smooth([(p.x, p.y) for p in mid]))
    return line, branches, loops


def displace(line, s, e, target, fade=SHARED_FADE):
    """Move the part of a line from s to e to target(i, point). It returns to its route over fade."""
    cum, xy = cumulative(line), np.array(line.coords)
    inside = [i for i, pos in enumerate(cum) if s <= pos <= e]
    if not inside:
        return line
    shift = {i: np.array(target(i, xy[i])) - xy[i] for i in inside}
    for i, pos in enumerate(cum):
        if i in shift:
            xy[i] += shift[i]
        else:
            gap, edge = (s - pos, shift[inside[0]]) if pos < s else (pos - e, shift[inside[-1]])
            if gap < fade:
                xy[i] += edge * (1 + math.cos(math.pi * gap / fade)) / 2
    return LineString(xy)


def move_beside(line, metros, width=None, under=None, min_length=TRAM_BESIDE_MIN):
    """Move a tram line off the U-Bahn lines it would cover, on the side where it mostly runs.
    width: of the moved line with its outline (px), TRAM_CASING_W if not given. under:
    the same for each line in metros, CASING_W if not given."""
    moved = []
    for name, metro in metros.items():
        under_w = (under or {}).get(name, CASING_W)
        clear = ((under_w + (TRAM_CASING_W if width is None else width)) / 2 + 0.5) / PX_PER_M
        if line.distance(metro) > clear:  # for speed; shared_runs would find nothing
            continue
        for s, e in shared_runs(line, metro, clear, min_length):
            def parts(xy):
                at = metro.project(Point(xy))
                q = metro.interpolate(at)
                return np.array([q.x, q.y]), left_normal(metro, at)

            total = 0
            for xy, pos in zip(line.coords, cumulative(line)):
                if s <= pos <= e:
                    q, normal = parts(xy)
                    total += np.dot(np.array(xy) - q, normal)
            side = 1 if total >= 0 else -1

            def target(i, xy):
                q, normal = parts(xy)
                return q + side * clear * normal

            line = smooth([tuple(q) for q in displace(line, s, e, target).coords])
            moved.append(f"{round(s)}-{round(e)} m beside {name}")
    return line, moved


def cut_at_city(data, city):
    """Cut each direction of a line where it leaves the city, keeping its longest piece
    inside and the stops there. Returns, per direction, whether its start and end were cut."""
    cut = {}
    for d, v in data["directions"].items():
        inside = v["line"].intersection(city)
        piece = max((g for g in getattr(inside, "geoms", [inside]) if g.geom_type == "LineString"),
                    key=lambda g: g.length)
        a, b = v["line"].project(Point(piece.coords[0])), v["line"].project(Point(piece.coords[-1]))
        cut[d] = (a > 1, b < v["line"].length - 1)
        v["line"] = substring(v["line"], a, b)
        v["stops"] = [s for s in v["stops"] if city.contains(Point(metres([(s["lon"], s["lat"])])[0]))]
    return cut


class Ways:
    """OSM ways of a layer with their tags, and a tree to find those near a point."""
    def __init__(self, osm, name):
        self.items = [(LineString(way(e)), e["tags"]) for e in load(osm, name) if len(way(e)) >= 2]
        self.tree = shapely.STRtree([g for g, _ in self.items])

    def near(self, q, d):
        return [self.items[i] for i in self.tree.query(q.buffer(d))]


def bus_s_top(q, s_real, bus_real, s_level, rails, roads):
    """Which is on top where a bus crosses the S-Bahn at q (real routes): ("S" or "bus", why),
    or (None, "unclear"). A bridge only counts if it crosses the other one there."""
    around = q.buffer(30)
    for g, tags in rails.near(q, 30):
        if track_level(tags) > 0 and g.intersection(around).intersects(bus_real):
            return "S", "railway bridge"
    for g, tags in roads.near(q, 15):
        if g.intersection(around).intersects(s_real.buffer(15)):
            if track_level(tags) > 0:
                return "bus", "road bridge"
            if track_level(tags) < 0:
                return "S", "road tunnel"
    if s_level < 0:
        return "bus", "S-Bahn in a tunnel"
    if any(tags.get("cutting") not in (None, "no") for _, tags in rails.near(q, 20)):
        return "bus", "railway in a cutting"
    if s_level > 0:
        return "S", "S-Bahn track higher"
    return None, "unclear"


def around_line(line, q, other, width):
    """(start, end) of the piece of line around its crossing q with other, which is
    width px wide with its outline: as far as they're closer than both outlines need."""
    pos = line.project(q)
    a = b = pos
    clear = ((CASING_W + width) / 2 + 1) / PX_PER_M
    while pos - a < 200 and a > 0 and line.interpolate(a).distance(other) < clear:
        a -= STEP
    while b - pos < 200 and b < line.length and line.interpolate(b).distance(other) < clear:
        b += STEP
    return max(a, 0), min(b, line.length)


def moved_point(piece, pos):
    """The point on the drawn line for a position on the real one. Both have the same vertices."""
    real, drawn = piece
    return drawn.interpolate(float(np.interp(pos, cumulative(real), cumulative(drawn))))


def follow(piece, earlier, min_length=None, bridge=0, fade=100, within=None):
    """Put a line exactly on the earlier lines wherever they really run on the same
    track. earlier: (piece, how close they have to be). They have to run together for
    min_length (TRAM_SHARED_MIN if not given). Stretches less than bridge apart are
    joined. The line returns to its own route over fade. within: (start, end) on the
    real line, if only that part may follow."""
    real, drawn = piece
    cum_real, cum_drawn = cumulative(real), cumulative(drawn)
    for other, limit in earlier:
        if real.distance(other[0]) > limit:
            continue
        other_real, other_drawn = cumulative(other[0]), cumulative(other[1])  # once per line, for speed
        runs = []
        for s, e in shared_runs(real, other[0], limit, min_length or TRAM_SHARED_MIN):
            if within:
                s, e = max(s, within[0]), min(e, within[1])
                if e <= s:
                    continue
            if runs and s - runs[-1][1] < bridge:
                runs[-1][1] = e
            else:
                runs.append([s, e])
        for s, e in runs:
            def target(i, xy):
                pos = other[0].project(Point(real.coords[i]))
                q = other[1].interpolate(float(np.interp(pos, other_real, other_drawn)))
                return q.x, q.y

            a, b = np.interp([s, e], cum_real, cum_drawn)
            drawn = displace(drawn, a, b, target, fade)
            cum_drawn = cumulative(drawn)
    return real, drawn


def ease_join(line, a, b):
    """Replace the line from a to b by a curve that keeps both ends and the line's
    direction there, where a line joins another one at an angle. Keeps the vertices."""
    def towards(p, q):
        v = np.array([q.x - p.x, q.y - p.y])
        return v / (np.hypot(*v) or 1)

    p0, p1 = line.interpolate(a), line.interpolate(b)
    t0 = towards(line.interpolate(max(a - 2 * STEP, 0)), p0)
    t1 = towards(p1, line.interpolate(min(b + 2 * STEP, line.length)))
    d = p0.distance(p1)
    xy, cum = np.array(line.coords), cumulative(line)
    for i, pos in enumerate(cum):
        if a < pos < b:
            u = (pos - a) / (b - a)
            xy[i] = ((2 * u**3 - 3 * u**2 + 1) * np.array([p0.x, p0.y]) + (u**3 - 2 * u**2 + u) * d * t0
                     + (-2 * u**3 + 3 * u**2) * np.array([p1.x, p1.y]) + (u**3 - u**2) * d * t1)
    return LineString(xy)


def attach(branch, line, ends_only=False):
    """Bend both ends of a branch or loop so that they meet the line, which may
    have been moved. Loops only meet one of its two ends (ends_only)."""
    cum, xy = cumulative(branch), np.array(branch.coords)
    total, new = cum[-1], xy.copy()
    tips = [Point(line.coords[0]), Point(line.coords[-1])]
    middle = Point((xy[0] + xy[-1]) / 2)
    for end in (0, -1):
        target = min(tips, key=middle.distance) if ends_only else line.interpolate(line.project(Point(xy[end])))
        edge = np.array([target.x, target.y]) - xy[end]
        fade = min(max(30, 4 * np.hypot(*edge)) if ends_only else SHARED_FADE, total / 2)
        for i, pos in enumerate(cum):
            gap = pos if end == 0 else total - pos
            if gap < fade:
                new[i] += edge * (1 + math.cos(math.pi * gap / fade)) / 2
    return LineString(new)


def in_parts(piece, tracks, flags=None):
    """Split the drawn line into [(part, in tunnel)]. Without flags, the nearest track decides."""
    real, drawn = piece
    shortest = 20 if flags else MIN_RUN
    if flags is None:
        flags = []
        for xy in real.coords:
            q = Point(xy)
            d = q.distance(tracks.tunnels)
            flags.append(d <= TRAM_TUNNEL_MATCH and d <= q.distance(tracks.surface) + 1)
    cum, runs = cumulative(drawn), []
    for i in range(len(cum) - 1):
        if runs and runs[-1][2] == flags[i]:
            runs[-1][1] = cum[i + 1]
        else:
            runs.append([cum[i], cum[i + 1], flags[i]])
    while len(runs) > 1 and min(b - a for a, b, _ in runs) < shortest:
        k = min(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        runs[k][2] = not runs[k][2]
        joined = []
        for run in runs:
            if joined and joined[-1][2] == run[2]:
                joined[-1][1] = run[1]
            else:
                joined.append(run)
        runs = joined
    return [(substring(drawn, a, b), tunnel) for a, b, tunnel in runs]


def densify(piece, flags, step=5):
    """The piece with vertices at most step m apart (the real line gets the same new
    vertices), and its tunnel flags (None, or one per vertex) for the new vertices."""
    r, d = np.array(piece[0].coords), np.array(piece[1].coords)
    seg = np.hypot(*np.diff(d, axis=0).T)
    out_r, out_d, src = [r[0]], [d[0]], [0]
    for i, length in enumerate(seg):
        k = math.ceil(length / step)  # 0 for a point that is there twice
        for j in range(1, k + 1):
            out_r.append(r[i] + j / k * (r[i + 1] - r[i]))
            out_d.append(d[i] + j / k * (d[i + 1] - d[i]))
            src.append(i)
    new_flags = None if flags is None else [flags[src[j + 1]] for j in range(len(src) - 1)] + [flags[-1]]
    return (LineString(out_r), LineString(out_d)), new_flags


def smooth_along(values, cum, sigma):
    """Gaussian smoothing of values (one row per vertex) along a line."""
    out, lo, hi = np.empty_like(values), 0, 0
    for i, c in enumerate(cum):
        while cum[lo] < c - 3 * sigma:
            lo += 1
        while hi < len(cum) and cum[hi] <= c + 3 * sigma:
            hi += 1
        w = np.exp(-0.5 * ((cum[lo:hi] - c) / sigma) ** 2)
        out[i] = w @ values[lo:hi] / w.sum()
    return out


def own_tracks(tram_lines, tram_flags, order, metros):
    """Give every tram line its own track where lines share one (`farben`).

    follow() has put lines on the same track onto one path. Here they are moved side
    by side, OWN_CASING_W apart. In each bundle, a line goes on the side where it
    leaves the others; two lines that come in on one side and leave on the other
    swap once, in the middle of the track they really share (the same place for
    all lines there, so that a line crosses several at once). Lines stay apart until they are OWN_KEEP away from
    each other. Beside a U-Bahn line (see move_beside), a bundle grows away from it
    instead of around its middle. Returns the moved pieces and flags, metres side by
    side and metres in the same bundle for each pair of lines, and a function that
    gives a stop's points on all lines through it.
    """
    gap = OWN_CASING_W / PX_PER_M  # m between the middles of neighbouring lines
    keep = OWN_KEEP * gap
    rank = {n: i for i, n in enumerate(order)}
    pieces, flags = {}, {}
    for n in order:
        done = [densify(q, f) for q, f in zip(tram_lines[n], tram_flags[n])]
        pieces[n], flags[n] = [q for q, _ in done], [f for _, f in done]

    # Every vertex of every piece, and every segment.
    owner, xy_all, tan_all, cum_all, ranges = [], [], [], [], {}
    for n in order:
        for k, (_, drawn) in enumerate(pieces[n]):
            xy = np.array(drawn.coords)
            t = np.gradient(xy, axis=0)
            ranges[n, k] = (len(owner), len(owner) + len(xy))
            owner += [(n, k)] * len(xy)
            xy_all.append(xy)
            tan_all.append(t / np.linalg.norm(t, axis=1)[:, None])
            cum_all.append(cumulative(drawn))
    XY, TAN, CUM = np.vstack(xy_all), np.vstack(tan_all), np.concatenate(cum_all)
    line_of = np.array([rank[n] for n, _ in owner])
    last = np.zeros(len(XY), bool)
    last[[hi - 1 for _, hi in ranges.values()]] = True
    first = np.flatnonzero(~last)  # segment i runs from vertex i to i + 1
    A, B = XY[first], XY[first + 1]
    seg_len = np.hypot(*(B - A).T)
    seg_dir = (B - A) / seg_len[:, None]
    tree = shapely.STRtree(shapely.linestrings(np.stack([A, B], axis=1)))
    vi, si = tree.query(shapely.points(XY), predicate="dwithin", distance=keep)
    si_v = first[si]
    ok = (line_of[vi] != line_of[si_v]) & (np.abs(np.sum(TAN[vi] * seg_dir[si], axis=1)) > 0.8)
    vi, si, si_v = vi[ok], si[ok], si_v[ok]
    t = np.clip(np.sum((XY[vi] - A[si]) * seg_dir[si], axis=1), 0, seg_len[si])
    foot = A[si] + t[:, None] * seg_dir[si]
    dist = np.hypot(*(foot - XY[vi]).T)
    normal = np.stack([-TAN[:, 1], TAN[:, 0]], axis=1)  # left of the direction of travel
    lateral = np.sum((foot - XY[vi]) * normal[vi], axis=1)
    orient = np.sign(np.sum(TAN[vi] * seg_dir[si], axis=1))
    # near[v][m] = (piece of m, position on it, direction against v's line, distance, sideways)
    near = [{} for _ in XY]
    for j in np.lexsort((dist, line_of[si_v], vi)):
        v, (m, k) = vi[j], owner[si_v[j]]
        if m not in near[v]:
            near[v][m] = (k, CUM[si_v[j]] + t[j], orient[j], dist[j], lateral[j])

    # Keep only stretches that include enough really shared track (the rest are
    # lines on nearby streets) and stay parallel. Record which side each pair is on.
    # (a, b) -> [(piece of a, from, to, side at start, side at end, where they swap)]: side 1 if b is left of a.
    # Both lines record the pair: a line may be in several pieces (main line and loop) along one stretch.
    runs = {}
    trees = {}
    for n in order:
        idx = np.flatnonzero(line_of == rank[n])
        trees[n] = (cKDTree(XY[idx]), idx)

    def leaving(x, y, v, ahead):
        """Where x goes next to the end of a stretch at vertex v, apart from y (None if it doesn't,
        or if it goes round y on both sides, as a turning loop that y runs through: then the
        side doesn't matter there, and the other end of the stretch decides)."""
        tree_x, idx = trees[x]
        g = idx[tree_x.query_ball_point(XY[v], OWN_LOOK)]
        # Ahead, or turning away sharply (9 leaving 43 in Hernals turns by more than 90 degrees).
        g = [u for u in g if y not in near[u] and np.hypot(*(XY[u] - XY[v])) > 2 * OWN_EPS
             and (XY[u] - XY[v]) @ ahead > -0.5 * np.hypot(*(XY[u] - XY[v]))]
        # Only x's piece there, if it goes on: not its other direction on a street nearby (2 and 9 in Hernals).
        k = owner[v][1] if owner[v][0] == x else near[v][x][0]
        own = [u for u in g if owner[u][1] == k]
        g = own or g
        return XY[g].mean(axis=0) - XY[v] if g else None

    # The vertices of each line's turning loops (pieces with tunnel flags, see tram_route).
    loop_trees = {}
    for n in order:
        idx = np.array([u for (m, k), (lo, hi) in ranges.items() if m == n and flags[n][k] is not None
                        for u in range(lo, hi)], int)
        if len(idx):
            loop_trees[n] = (cKDTree(XY[idx]), idx)

    def around(x, v):
        """True if x's turning loop goes round the line at vertex v, on both sides, within
        OWN_LOOK: the other line runs through it (5 and O at Praterstern)."""
        if x not in loop_trees:
            return False
        tree_x, idx = loop_trees[x]
        g = idx[tree_x.query_ball_point(XY[v], OWN_LOOK)]
        across = (XY[g] - XY[v]) @ np.array([-TAN[v][1], TAN[v][0]]) if len(g) else np.zeros(0)
        n_left, n_right = int(np.sum(across > 2 * OWN_EPS)), int(np.sum(across < -2 * OWN_EPS))
        return min(n_left, n_right) >= 0.2 * (n_left + n_right) > 0

    def side(a, b, v, inside):
        """1 if b is left of a (seen along a) where their stretch ends at v, -1 if right, 0 if unclear.
        Also 0 if one goes round the other there: then the side doesn't matter, and the other end decides.
        Where they go next decides first; only if that's unclear, how far apart they are at v (where
        one line has just crossed the other, as 31 and 1 near Schottenring, that would be wrong).
        Directions are seen along the shared track, from the vertex inside to v (OWN_END metres): at v,
        a line may already have turned (2 at Dornbach, which would hide where 10 goes)."""
        if around(a, v) or around(b, v):
            return 0.0
        chord = XY[v] - XY[inside]
        ahead = chord / np.hypot(*chord) if np.hypot(*chord) > 1 else TAN[v] * (1 if inside <= v else -1)
        travel = ahead if ahead @ TAN[v] >= 0 else -ahead
        da, db = leaving(a, b, v, ahead), leaving(b, a, v, ahead)  # one of them ends here
        cross = lambda p, q: p[0] * q[1] - p[1] * q[0]
        for d, sign in ((db, 1), (da, -1)):
            if d is not None and abs(cross(travel, d)) > 0.2 * np.hypot(*d):
                return sign * float(np.sign(cross(travel, d)))
        lat = near[v][b][4]
        return float(np.sign(lat)) if abs(lat) > 2 * OWN_EPS else 0.0

    back = round(OWN_END / 5)  # vertices, which densify() puts 5 m apart
    for (n, k), (lo, hi) in ranges.items():
        for m in {m for v in range(lo, hi) for m in near[v]}:
            inside = [m in near[v] for v in range(lo, hi)]
            i = 0
            while i < hi - lo:
                if not inside[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < hi - lo and inside[j + 1]:
                    j += 1
                same = [u for u in range(i, j + 1) if near[lo + u][m][3] <= OWN_EPS]
                core = sum(CUM[lo + u + 1] - CUM[lo + u] for u in same if u < j)
                if core < OWN_MIN:
                    for u in range(i, j + 1):
                        del near[lo + u][m]
                else:
                    runs.setdefault((n, m), []).append(
                        (k, CUM[lo + i], CUM[lo + j], side(n, m, lo + i, lo + min(i + back, j)), side(n, m, lo + j, lo + max(j - back, i)),
                         (CUM[lo + same[0]] + CUM[lo + same[-1]]) / 2))
                i = j + 1

    def lookup(a, b, k, pos):
        """Length of a's stretch with b at pos, and 1 if b is left of a there (0 if unclear)."""
        for k2, p0, p1, s0, s1, swap in runs.get((a, b), []):
            if k2 == k and p0 - 20 <= pos <= p1 + 20:
                return p1 - p0, (s0 if pos < swap else s1) if s0 and s1 and s0 != s1 else s0 or s1
        return -1, 0

    def prefer(a, b, at_a, at_b):
        """1 if b is left of a, seen along a. Uses the longer view of the stretch, a's or b's."""
        length_a, side_a = lookup(a, b, *at_a[:2])
        length_b, side_b = lookup(b, a, *at_b[:2])
        side_b *= -at_a[2] * at_b[2]  # a left of b (along b) is b left of a (along a) if they go the same way
        known = [(length, side) for length, side in ((length_a, side_a), (length_b, side_b)) if side]
        return max(known)[1] if known else from_main(a, b, at_a[0]) or 1

    def from_main(a, b, k):
        """For a stretch where neither line knows the side: the side b has on a's main line
        where a's piece k (another direction's street, or a loop) leaves it, so that they keep
        their order there (62 and the Badner Bahn in Meidling, on both streets). 0 if unknown."""
        if k == 0:
            return 0
        start = ranges[a, k][0]
        main = pieces[a][0][1]
        at = main.project(Point(XY[start]))
        lo, hi = ranges[a, 0]
        u = lo + int(np.argmin(np.abs(CUM[lo:hi] - at)))
        best = None
        for k2, p0, p1, s0, s1, swap in runs.get((a, b), []):
            gap_ = max(p0 - at, at - p1, 0)
            if k2 == 0 and gap_ <= OWN_LOOK and (best is None or gap_ < best[0]):
                best = (gap_, s0 if at < swap else s1) if s0 and s1 else (gap_, s0 or s1)
        if not best or not best[1]:
            return 0
        return best[1] * (1 if TAN[start] @ TAN[u] >= 0 else -1)  # the same side of the street

    # The U-Bahn line closest to each vertex, if it runs alongside.
    points = shapely.points(XY)
    metro_dist, metro_side = np.full(len(XY), np.inf), np.zeros(len(XY))
    for metro in metros.values():
        d = shapely.distance(points, metro)
        for v in np.flatnonzero(d < metro_dist):
            if d[v] * PX_PER_M > CASING_W / 2 + 8 * OWN_CASING_W or not near[v]:
                continue
            at = metro.project(points[v])
            q, (nx, ny) = metro.interpolate(at), left_normal(metro, at)
            if abs(TAN[v] @ np.array([ny, -nx])) > 0.8:
                metro_dist[v], metro_side[v] = d[v], np.sign((np.array([q.x, q.y]) - XY[v]) @ normal[v])

    # The slot of every vertex in its bundle, and how far that moves it.
    shift, beside, together = np.zeros_like(XY), {}, {}
    for v in range(len(XY)):
        if not near[v]:
            continue
        n, k = owner[v]
        where = {n: (k, CUM[v], 1)} | {m: e[:3] for m, e in near[v].items()}
        ref = min(where, key=rank.get)
        o_ref = where[ref][2]
        left = dict.fromkeys(where, 0)
        for x, y in combinations(where, 2):
            a, b = (x, y) if rank[x] < rank[y] else (y, x)
            left[b if prefer(a, b, where[a], where[b]) * where[a][2] * o_ref > 0 else a] += 1
        bundle = sorted(where, key=lambda x: (-left[x], rank[x]))
        slot, size = bundle.index(n), len(bundle)
        middle = (size - 1) / 2
        if metro_dist[v] * PX_PER_M < CASING_W / 2 + size * OWN_CASING_W + 1:
            middle = 0 if metro_side[v] * o_ref > 0 else size - 1  # the line next to the U-Bahn stays put
        shift[v] = (middle - slot) * gap * o_ref * normal[v]
        step = CUM[v + 1] - CUM[v] if not last[v] else 0
        for m in bundle[max(slot - 1, 0):slot] + bundle[slot + 1:slot + 2]:
            beside[frozenset((n, m))] = beside.get(frozenset((n, m)), 0) + step
        for m in bundle:
            if m != n:
                together[frozenset((n, m))] = together.get(frozenset((n, m)), 0) + step

    moved, new_flags = {}, flags
    for n in order:
        moved[n] = []
        for k, (real, _) in enumerate(pieces[n]):
            lo, hi = ranges[n, k]
            new = XY[lo:hi] + smooth_along(shift[lo:hi], CUM[lo:hi], OWN_SMOOTH)
            moved[n].append((real, LineString(new)))

    def stop_points(n, q, lines_with_stop):
        """The points of a stop at q (on n's path before moving) on every line through it that stops there."""
        tree_n, idx = trees[n]
        v = idx[tree_n.query((q.x, q.y))[1]]
        found = []
        for m, e in [(n, (owner[v][1], CUM[v])), *((m, e[:2]) for m, e in near[v].items() if e[3] <= OWN_EPS)]:
            if m in lines_with_stop:
                lo, hi = ranges[m, e[0]]
                drawn = np.array(moved[m][e[0]][1].coords)
                found.append(Point([float(np.interp(e[1], CUM[lo:hi], drawn[:, c])) for c in (0, 1)]))
        return found

    # To check: pairs of lines that cross twice within OWN_TWICE metres.
    twice = []
    for a, b in combinations(order, 2):
        if frozenset((a, b)) not in together:
            continue
        points = []
        for _, ga in moved[a]:
            for _, gb in moved[b]:
                x = ga.intersection(gb)
                points += [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]
        for p, q in combinations(points, 2):
            if 5 < p.distance(q) < OWN_TWICE:
                twice.append(f"{a}/{b} ({p.distance(q):.0f} m)")
                break
    return moved, new_flags, beside, together, stop_points, twice


def spread_colours(beside, together, lines, palette, fixed):
    """One colour per line from a larger palette. Lines side by side (for at least
    OWN_NEXT_MIN metres) must differ. Lines that share track at all should differ too
    (2 plus 1 per km together, if not). Each colour should be used about equally often,
    and none close to a fixed line beside it (the Badner Bahn). Local search from
    several starts; the result is always the same."""
    near = {n: set() for n in lines}
    for p, m in beside.items():
        if m >= OWN_NEXT_MIN:
            a, b = tuple(p)
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
    soft = {n: {} for n in lines}
    for p, m in together.items():
        a, b = tuple(p)
        if m >= OWN_NEXT_MIN and a in soft and b in soft and b not in near[a]:
            soft[a][b] = soft[b][a] = 2 + m / 1000
    close = {c: {f for f in set(fixed.values()) if np.linalg.norm(oklab(c) - oklab(f)) < 0.12} for c in palette}
    mean = len(lines) / len(palette)

    def cost(n, c, col):
        counts = sum(col[m] == c for m in lines if m != n)
        return (1000 * sum(col.get(m, fixed.get(m)) == c for m in near[n])
                + 50 * sum(fixed[m] in close[c] for m in near[n] if m in fixed)
                + sum(w for m, w in soft[n].items() if col[m] == c)
                + 0.5 * ((counts + 1 - mean) ** 2 - (counts - mean) ** 2))

    def total(col):
        counts = [sum(v == c for v in col.values()) for c in palette]
        return (sum(1000 * (col[n] == col.get(m, fixed.get(m)) and (m in fixed or n < m)) for n in lines for m in near[n])
                + sum(50 * (fixed[m] in close[col[n]]) for n in lines for m in near[n] if m in fixed)
                + sum(w for n in lines for m, w in soft[n].items() if n < m and col[n] == col[m])
                + 0.5 * sum((k - mean) ** 2 for k in counts))

    best, best_cost = None, math.inf
    for seed in SPREAD_SEEDS:
        rng = np.random.default_rng(seed)
        col = {n: palette[int(rng.integers(len(palette)))] for n in lines}
        for _ in range(SPREAD_ROUNDS):
            changed = False
            for n in rng.permutation(lines):
                now = {c: cost(n, c, col) for c in palette}
                c = min(palette, key=lambda c: (now[c], palette.index(c)))
                if now[c] < now[col[n]] - 1e-9:
                    col[n], changed = c, True
            if not changed:
                break
        if total(col) < best_cost - 1e-9:
            best, best_cost = dict(col), total(col)
    pairs = [tuple(p) for p, m in beside.items() if m >= OWN_NEXT_MIN]
    clash = [f"{a}/{b}" for a, b in pairs if best.get(a, fixed.get(a)) == best.get(b, fixed.get(b))]
    if clash:
        sys.exit(f"Lines side by side with the same colour: {clash}")
    same = sorted(f"{a}/{b}" for a in lines for b in soft[a] if a < b and best[a] == best[b])
    return best, pairs, same


def tram_stops(data, pieces, merge=None):
    """(name, point) per stop. Both directions share one marker on the main line.
    Elsewhere, such as in loops, they only do if they're at the same place. merge (m):
    on the main line too, only stops this close along it share one (buses: their two
    directions can be on different streets, and the main line can run out to an end
    and back between them, as 58A between both Montecuccoliplatz stops)."""
    found = {}
    for d in data["directions"].values():
        for s in d["stops"]:
            p = Point(metres([(s["lon"], s["lat"])])[0])
            k = min(range(len(pieces)), key=lambda i: pieces[i][0].distance(p))
            found.setdefault((s["name"], k), []).append(pieces[k][0].project(p))
    result = []
    for (name, k), positions in found.items():
        groups = []
        for pos in sorted(positions):
            if groups and ((k == 0 and (merge is None or pos - groups[-1][-1] <= merge))
                           or pos - groups[-1][-1] <= 15):
                groups[-1].append(pos)
            else:
                groups.append([pos])
        result += [(name, moved_point(pieces[k], sum(g) / len(g))) for g in groups]
    return result


def crossing_stops(trams):
    """Stops where enough lines meet and their routes split or cross.

    Lines that only run along the same track don't count: a stop then has just
    two neighbouring stops, however many lines there are.
    """
    lines_at, next_to = {}, {}
    for n, data in trams.items():
        for d in data["directions"].values():
            names = [s["name"] for s in d["stops"]]
            names = [s for i, s in enumerate(names) if i == 0 or s != names[i - 1]]
            for i, s in enumerate(names):
                lines_at.setdefault(s, set()).add(n)
                next_to.setdefault(s, set()).update(names[max(i - 1, 0):i] + names[i + 1:i + 2])
    return [s for s in lines_at if len(lines_at[s]) >= TRAM_NAME_LINES and len(next_to[s]) >= 3]


def tram_text(name):
    """Ways to write a tram name: in one line if it's short, or split in two or three."""
    s = abbreviate(name)
    options = [[s]] if len(s) <= 22 else []
    every = [i + 1 for i, c in enumerate(s) if c in "/ -" and 2 < i + 1 < len(s) - 2]
    cuts = [c for c in every if s[c - 1] == "/"] or every
    if cuts and len(s) > 9:
        cut = min(cuts, key=lambda c: abs(c - len(s) / 2))
        options.append([s[:cut].strip(), s[cut:].strip()])
    if len(every) >= 2 and len(s) > 18:
        a, b = min(combinations(every, 2), key=lambda ab: max(ab[0], ab[1] - ab[0], len(s) - ab[1]))
        options.append([s[:a].strip(), s[a:b].strip(), s[b:].strip()])
    return options or [[s]]


def place_together(items, size, routes, fixed, dots, frame):
    """Choose positions for many names at once.

    items: (name, [its dots]); fixed: shapes to keep free; dots: (name, point)
    of all stops. Each name has many possible positions. The cost of a position
    counts overlaps with lines (1x), fixed shapes (10x) and other names (10x),
    and being close to another stop. Starting with a lot of randomness and
    ending with none, each name in turn moves to a cheap position. This is done
    once per seed, and the best result is kept. It's always the same.
    Returns (name, anchor, x, top, lines, box, overlap with names and fixed shapes) per item.
    """
    f = font(size, False)
    fixed_tree, dot_tree = shapely.STRtree(fixed), shapely.STRtree([q for _, q in dots])
    dot_names = np.array([n for n, _ in dots], dtype=object)
    options, rects, costs, blocked = [], [], [], []
    for name, points in items:
        opts = []
        for q in points:
            for lines in tram_text(name):
                w, h = max(f.getlength(s) for s in lines) / 10 + 3, len(lines) * size * 1.1
                for k, gap in enumerate(NAME_GAPS):
                    g = TRAM_STOP_R + gap
                    c = g * 0.75
                    spots = [("start", q.x + g, q.y - h / 2), ("end", q.x - g, q.y - h / 2),
                             ("start", q.x + c, q.y - c - h), ("start", q.x + c, q.y + c),
                             ("end", q.x - c, q.y - c - h), ("end", q.x - c, q.y + c)]
                    for u in (0.5, 0.25, 0.75, 0.1, 0.9, 0, 1):  # shifted sideways, above and below
                        x = q.x - w * u
                        anchor, ax = (("middle", q.x) if u == 0.5 else ("start", x) if u < 0.5 else ("end", x + w))
                        spots += [(anchor, ax, q.y - g - h), (anchor, ax, q.y + g)]
                    for v in (0.8, 0.2, 1, 0):  # shifted up and down, on both sides
                        spots += [("start", q.x + g, q.y - h * v), ("end", q.x - g, q.y - h * v)]
                    for j, (anchor, ax, top) in enumerate(spots):
                        left = {"start": ax, "end": ax - w, "middle": ax - w / 2}[anchor]
                        # Slightly prefer few lines of text, then positions close to the dot
                        # and earlier in the list.
                        opts.append((anchor, ax, top, lines, (left, top, left + w, top + h),
                                     15 * max(len(lines) - 2, 0) + 2.5 * (gap - NAME_GAPS[0]) + 0.3 * j))
        r = np.array([o[4] for o in opts])
        boxes = shapely.box(*r.T)
        local = routes.intersection(box(r[:, 0].min(), r[:, 1].min(), r[:, 2].max(), r[:, 3].max()))
        cost = np.array([o[5] for o in opts]) + shapely.area(shapely.intersection(boxes, local))
        cost += 4 * shapely.area(shapely.difference(boxes, frame))
        block = np.zeros(len(opts))
        i, j = fixed_tree.query(boxes, predicate="intersects")
        np.add.at(block, i, shapely.area(shapely.intersection(boxes[i], fixed_tree.geometries[j])))
        own = shapely.distance(boxes, shapely.MultiPoint(points))
        clear = np.maximum(NAME_CLEAR, own + NAME_CLOSER)
        i, j = dot_tree.query(boxes, predicate="dwithin", distance=clear)
        other = dot_names[j] != name
        i, j = i[other], j[other]
        np.add.at(cost, i, NAME_WRONG_STOP * (clear[i] - shapely.distance(boxes[i], dot_tree.geometries[j])))
        cost += 10 * block
        keep = np.argsort(cost, kind="stable")[:NAME_KEEP]
        options.append([opts[k] for k in keep])
        rects.append(r[keep])
        costs.append(cost[keep])
        blocked.append(block[keep])

    # Cost of every position of one name with every position of its neighbours: real
    # overlaps (10x), and a little if there's too little space between them (1.5x).
    whole = shapely.box(*np.array([[r[:, 0].min() - NAME_SPACE, r[:, 1].min() - NAME_SPACE,
                                    r[:, 2].max() + NAME_SPACE, r[:, 3].max() + NAME_SPACE] for r in rects]).T)
    shared = [{} for _ in items]
    for a, b in zip(*shapely.STRtree(whole).query(whole, predicate="intersects")):
        if a < b:
            ra, rb = rects[a][:, None, :], rects[b][None, :, :]
            w = np.minimum(ra[..., 2], rb[..., 2]) - np.maximum(ra[..., 0], rb[..., 0])
            h = np.minimum(ra[..., 3], rb[..., 3]) - np.maximum(ra[..., 1], rb[..., 1])
            m = (10 * np.clip(w, 0, None) * np.clip(h, 0, None)
                 + 1.5 * np.clip(w + 2 * NAME_SPACE, 0, None) * np.clip(h + 2 * NAME_SPACE, 0, None)).astype(np.float32)
            if m.any():
                shared[a][b], shared[b][a] = m, m.T

    def total(pick):
        return sum(costs[i][pick[i]] + 0.5 * sum(m[pick[i], pick[j]] for j, m in shared[i].items())
                   for i in range(len(items)))  # half, because each pair is counted twice

    best, best_cost = None, math.inf
    for seed in NAME_SEEDS:
        rng, pick = np.random.default_rng(seed), [int(np.argmin(c)) for c in costs]
        for step in range(NAME_ROUNDS):
            heat = 60 * (1 - step / (NAME_ROUNDS * 0.9))
            for i in rng.permutation(len(items)):
                cost = costs[i].copy()
                for j, m in shared[i].items():
                    cost += m[:, pick[j]]
                pick[i] = int(np.argmin(cost + heat * rng.gumbel(size=len(cost)) if heat > 0 else cost))
            if heat <= 0 or step % 20 == 0:
                now = total(pick)
                if now < best_cost - 1e-6:
                    best, best_cost = list(pick), now
    result = []
    for i, (name, _) in enumerate(items):
        anchor, ax, top, lines, r, _ = options[i][best[i]]
        over = sum(box(*r).intersection(box(*rects[j][best[j]])).area for j in shared[i])
        result.append((name, anchor, ax, top, lines, box(*r), over + blocked[i][best[i]]))
    return result


def track_level(tags):
    """Which level an OSM track is on: its layer, or 1 on a bridge and -1 in a tunnel."""
    try:
        return int(tags["layer"])
    except (KeyError, ValueError):
        return 1 if tags.get("bridge") not in (None, "no") else -1 if tags.get("tunnel") not in (None, "no") else 0


def flag_runs(cum, flags, shortest=0):
    """(start, end) of the stretches where flags (one per vertex, for the piece after it)
    are true. Runs shorter than shortest take on the flag of the runs beside them."""
    runs = []
    for i in range(len(cum) - 1):
        if runs and runs[-1][2] == flags[i]:
            runs[-1][1] = cum[i + 1]
        else:
            runs.append([cum[i], cum[i + 1], flags[i]])
    while shortest and len(runs) > 1 and min(b - a for a, b, _ in runs) < shortest:
        k = min(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        runs[k][2] = not runs[k][2]
        joined = []
        for run in runs:
            if joined and joined[-1][2] == run[2]:
                joined[-1][1] = run[1]
            else:
                joined.append(run)
        runs = joined
    return [(a, b) for a, b, f in runs if f]


def load_sbahn(n, city):
    """An S-Bahn line in the city: both directions averaged where they're close,
    smoothed and cut off at the city limits. Returns its line, the track's
    (tunnel, level, closed) at each vertex, its stops as (position, name, distance
    from the line), and where it leaves the city ([at start, at end], with the
    destination there or None)."""
    data = json.loads(Path(f"work/lines/{n}.json").read_text())
    near = city.buffer(500)
    dirs, segs, attrs = [], [], []

    def span(g, zone):
        """From where g first enters the zone to where it last leaves it (a line can
        leave the city for a while, as S1 between Leopoldau and Süßenbrunn)."""
        inside = g.intersection(zone)
        parts = [p for p in getattr(inside, "geoms", [inside]) if p.length > S_OUTSIDE_MIN]
        at = [g.project(Point(p.coords[k])) for p in parts for k in (0, -1)]
        return min(at), max(at), len(parts)

    for d in data["directions"].values():
        g = LineString(d["coords"])
        a, b, _ = span(g, near)
        dirs.append((d, substring(g, a, b)))
        c = d["coords"]
        for i in range(len(c) - 1):
            seg = LineString([c[i], c[i + 1]])
            if seg.intersects(near):
                segs.append(seg)
                attrs.append((d["tunnel"][i], d["level"][i], d["closed"][i]))
    (d0, g0), (_, g1) = dirs
    # Averaged where they're close. Where they're further apart, the shorter of the
    # two: at a flyover, one direction loops under the other line (S2 and S7 at Süßenbrunn).
    count = max(round(g0.length / STEP), 1)
    samples = [g0.interpolate(i / count, normalized=True) for i in range(count + 1)]
    near1 = [g1.interpolate(g1.project(p)) for p in samples]
    apart = [p.distance(q) > S_APART for p, q in zip(samples, near1)]
    pts, i = [], 0
    while i <= count:
        if not apart[i]:
            p, q = samples[i], near1[i]
            pts.append(((p.x + q.x) / 2, (p.y + q.y) / 2))
            i += 1
            continue
        j = i
        while j <= count and apart[j]:
            j += 1
        s, e = max(i - 1, 0), min(j, count)
        ts, te = g1.project(samples[s]), g1.project(samples[e])
        if 0 < abs(te - ts) < (e - s) * g0.length / count - STEP:
            k = max(round(abs(te - ts) / STEP), 1)
            pts += [(q.x, q.y) for q in (g1.interpolate(x) for x in np.linspace(ts, te, k + 1)[1:-1])]
        else:
            pts += [(p.x, p.y) for p in samples[i:j]]
        i = j
    full = smooth(pts)
    a, b, pieces = span(full, city)
    line = substring(full, a, b)
    nearest = shapely.STRtree(segs).nearest([Point(c) for c in line.coords])
    flags = [attrs[k] for k in nearest]
    by_name, zone = {}, city.buffer(50)
    for d, _ in dirs:
        for s in d["stops"]:
            p = Point(s["x"], s["y"])
            if zone.contains(p):
                by_name.setdefault(s["name"], []).append(p)
    stops = []
    for name, ps in by_name.items():
        p = Point(sum(q.x for q in ps) / len(ps), sum(q.y for q in ps) / len(ps))
        stops.append((line.project(p), name, p.distance(line)))
    exits = [d0["from"] if a > 1 else None, d0["to"] if b < full.length - 1 else None]
    return {"line": line, "flags": flags, "stops": sorted(stops), "exits": exits, "pieces": pieces}


def line_order(name):
    return (0, int(name), "") if name.isdigit() else (1, 0, name)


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


def bus_order(name):
    return int(name[:-1]), name[-1]


def all_buses():
    """All bus lines that extract_line.py buses wrote (called a number and a letter)."""
    return sorted((f.stem for f in Path("work/lines").glob("*.json") if re.fullmatch(r"\d+[A-Z]", f.stem)),
                  key=bus_order)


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


def roman(n):
    out = ""
    for value, letters in ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= value:
            out, n = out + letters, n - value
    return out


def short_pieces(geoms, n=16):
    """Lines and outlines in pieces of at most n points, so that a spatial index finds the
    nearest one quickly: a long line has a large bounding box and is near everything."""
    out = []
    for geom in geoms:
        for g in getattr(geom, "geoms", [geom]):
            x0, y0, x1, y1 = g.bounds
            if g.geom_type == "Polygon" and max(x1 - x0, y1 - y0) < 300:  # names and dots stay whole
                out.append(g)  # (a number can lie inside a name's box, far from its outline)
                continue
            if g.geom_type == "Polygon":  # buffered lines: too narrow for a number inside
                rings = [g.exterior, *g.interiors]
            elif g.geom_type == "LineString":
                rings = [g]
            else:
                out.append(g)
                continue
            for r in rings:
                c = np.asarray(r.coords)
                out += [LineString(c[k:k + n + 1]) for k in range(0, max(len(c) - 1, 1), n) if len(c[k:k + n + 1]) > 1]
    return out


def district_numbers(districts, reach, labels, frame, report):
    """Each district's number in Roman numerals (user, 2026-12-16), where the visible part of the
    district (the legend is outside frame) has most room: the text's box as far as it can be from
    lines and stops (reach, at least DISTRICT_CLEAR), names and other labels (labels, at least 3 px)
    and the district's edge. Positions on a grid, then a finer one around the best. Placed last,
    so that nothing else moves for them."""
    trees = [(shapely.STRtree(short_pieces(g)), clear) for g, clear in ((reach, DISTRICT_CLEAR), (labels, 3)) if g]
    f = font(DISTRICT_SIZE, False)
    out, tight = [], []

    def room(part, edge, w, h, xs, ys):  # how far each box could grow; below 0: it doesn't fit
        boxes = shapely.box(xs - w / 2, ys - h / 2, xs + w / 2, ys + h / 2)
        score = np.where(shapely.contains(part, boxes), shapely.distance(boxes, edge), -np.inf)
        for tree, clear in trees:
            (k, _), dist = tree.query_nearest(boxes, return_distance=True)
            near = np.full(len(boxes), np.inf)
            np.minimum.at(near, k, dist)
            score = np.minimum(score, near - clear)
        return score

    for n, d in sorted(districts):
        text = roman(n)
        w = f.getlength(text) / 10 + DISTRICT_SPACING * DISTRICT_SIZE * (len(text) - 1)
        h = DISTRICT_SIZE * 0.75  # capitals only
        part = d.intersection(frame)
        if part.is_empty:
            continue
        edge = part.boundary
        x0, y0, x1, y1 = part.bounds
        step = max(4.0, math.sqrt(part.area) / 60)
        xs, ys = (v.ravel() for v in np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step)))
        score = room(part, edge, w, h, xs, ys)
        k = int(np.argmax(score))
        fine = np.linspace(-step, step, 9)
        fx, fy = (v.ravel() for v in np.meshgrid(xs[k] + fine, ys[k] + fine))
        fine_score = room(part, edge, w, h, fx, fy)
        j = int(np.argmax(fine_score))
        x, y, best = (fx[j], fy[j], fine_score[j]) if fine_score[j] > score[k] else (xs[k], ys[k], score[k])
        if best < 0:
            tight.append(text)
        out.append(f'<text x="{x:.1f}" y="{y + h / 2:.1f}">{text}</text>')
    report.append(f"district numbers: {len(out)}; little room: {tight or 'none'}")
    return (f'<g id="districts" font-size="{DISTRICT_SIZE}" fill="{DISTRICT_COLOR}" text-anchor="middle" '
            f'letter-spacing="{DISTRICT_SPACING}em">' + "".join(out) + "</g>")


def crop_page(reach, fs, page_mm, legend_w, legend_h, km, report, old_w, old_h):
    """The page around the lines and stops (reach, in px), with MARGIN for names at the edge and a
    strip below for the credits. The legend panel (legend units, enlarged by fs, from 50 to 50 + its
    size) needs a clear top left corner and the scale bar a clear bottom right one: the page grows
    to the left and up, and to the right and down, as little as it can for them. On a poster, the
    page then grows to the paper's shape on the legend's side. Returns x, y, width, height in px."""
    tree = shapely.STRtree(reach)
    x0, y0, x1, y1 = (f(v) for f, v in zip((min, min, max, max), np.array(shapely.bounds(reach)).T))
    x0, y0, x1, y1 = x0 - MARGIN, y0 - MARGIN, x1 + MARGIN, y1 + MARGIN + 50 * fs
    paper = page_mm or (420, 297)  # A3: only to compare sizes
    clear = 12  # px from any line or stop

    def size(w, h):  # px per mm on the paper: less is larger
        return max(w / paper[0], h / paper[1])

    def free(shape):
        return not len(tree.query(shape, predicate="dwithin", distance=clear))

    step = 10 * fs
    best = None
    for dr in np.arange(0, 400 * fs, step):  # the scale bar, at the bottom right
        for db in np.arange(0, 200 * fs, step):  # the page only grows from here on
            bx, by = x1 + dr, y1 + db
            if free(box(bx - 75 * fs - 5 * km, by - 110 * fs, bx - 45 * fs, by - 55 * fs)):
                if best is None or size(bx - x0, by - y0) < size(best[0] - x0, best[1] - y0):
                    best = (bx, by)
                break
    x1, y1 = best
    best = None
    for dx in np.arange(0, (legend_w + 100) * fs, step):  # the legend, at the top left
        for dy in np.arange(0, (legend_h + 100) * fs, step):
            ax, ay = x0 - dx, y0 - dy
            w, h = x1 - ax, y1 - ay
            if page_mm:  # the paper's shape
                if w / h < page_mm[0] / page_mm[1]:
                    ax -= h * page_mm[0] / page_mm[1] - w
                else:
                    ay -= w * page_mm[1] / page_mm[0] - h
            w, h = x1 - ax, y1 - ay
            if best is not None and size(w, h) >= best[0]:
                break  # the page only grows from here on
            if free(box(ax + 50 * fs, ay + 50 * fs, ax + (50 + legend_w) * fs, ay + (50 + legend_h) * fs)):
                best = (size(w, h), ax, ay, w, h)
                break
    _, ax, ay, w, h = best
    report.append(f"page: cropped to the lines and stops, {w:.0f} x {h:.0f} px instead of {old_w} x {old_h}; "
                  f"{size(old_w, old_h) / size(w, h):.2f}x larger on paper")
    return ax, ay, w, h


def full_legend(title, metro_rows, stand, *, k=1, sbahn=True, rapid=False, trams=0, colored=(), buses=0,
                hints=False, caps=True, short="g. = gasse, str. = straße"):
    """The legend with samples that are small pieces of map (user, 2026-12-14, after the Wiener
    Linien network map): what lines, stops, ends, badges and line numbers look like, in sections.
    German only. Each map gets only what it shows (user: on all maps).
    metro_rows: (line, colour, casing, text) for each U-Bahn line. stand: the data's dates.
    k: legend units per map px (1: samples twice their size on the bus poster, where the legend is
    enlarged by frame_scale 2; on A3 and A1 as on the map). rapid: the A3 map, with a wider Badner Bahn and
    no trams. trams: number of red tram lines; colored: (colours, casings, text) for each group of
    lines in one colour (colour poster). buses: number of bus lines. hints: line numbers along the
    lines. caps: U-Bahn and S-Bahn names in capitals. short: the abbreviations.
    Returns the SVG (in legend units) and the panel's width and height."""
    out, sw = [], 190  # legend units: the width of a sample
    compact = not (trams or colored or buses)  # A3: narrow, to fit the corner over the Wienerwald
    col_w, gap_x, x_text = (470 if compact else 700), 60, 215
    body, small, head = 22, 18, 28
    L = sw / k  # the sample's width in map px
    up = str.upper if caps else (lambda v: v)

    def text(x, y, s, size=body, bold=False, fill="#000", anchor="start"):
        weight = ' font-weight="700"' if bold else ""
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}"{weight} fill="{fill}" '
                   f'text-anchor="{anchor}">{escape(s)}</text>')

    def sample(x, y, svg_):  # map px, from (x, y) in legend units
        out.append(f'<g transform="translate({x:.1f},{y:.1f}) scale({k:.4g})">{svg_}</g>')

    def stroke(d, colour, casing, w, cw, extra=""):
        return (f'<path d="{d}" fill="none" stroke="{casing}" stroke-width="{cw}"/>'
                f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{w}"{extra}/>')

    def name(x, y, s, size, bold=False, anchor="start", fill="#000"):
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{700 if bold else 400}" '
                f'text-anchor="{anchor}" fill="{fill}" stroke="#fff" stroke-width="3" stroke-linejoin="round" '
                f'paint-order="stroke">{escape(s)}</text>')

    def badge(cx, top, n, fill, w=None, h=30, size=22, rx=0, ink="#fff"):
        w = w or (44 if len(n) <= 2 else 58)
        return (f'<rect x="{cx - w / 2:.1f}" y="{top:.1f}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>'
                f'<text x="{cx:.1f}" y="{top + h * 0.75:.1f}" font-size="{size}" font-weight="700" '
                f'text-anchor="middle" fill="{ink}">{escape(n)}</text>')

    def number_badge(cx, top, n, fill):  # like add_numbers
        w = font(TRAM_NUMBER_SIZE, True).getlength(n) / 10 + 10
        return badge(cx, top, n, fill, w, TRAM_NUMBER_SIZE + 5, TRAM_NUMBER_SIZE, 3.5)

    def hint(x, y, angle, tokens, fill):  # like line_hints: each number on its own piece of the line
        f, parts, pos = font(TRAM_NUMBER_SIZE, True), [], 0.0
        widths = [HINT_ARROW[0] if t in "▶◀" else f.getlength(t) / 10 for t in tokens]
        gap = f.getlength(HINT_GAP) / 10
        total = sum(widths) + gap * (len(tokens) - 1)
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        for t, w in zip(tokens, widths):
            mid = pos - total / 2 + w / 2
            tx, ty = x + c * mid, y + s * mid
            if t in "▶◀":
                a, b = HINT_ARROW[0] / 2, HINT_ARROW[1] / 2
                d = f"M{-a} {-b}L{a} 0L{-a} {b}Z" if t == "▶" else f"M{a} {-b}L{-a} 0L{a} {b}Z"
                parts.append(f'<path transform="translate({tx:.1f},{ty:.1f}) rotate({angle:.1f})" d="{d}" '
                             f'fill="{fill}" stroke="#fff" stroke-width="3" stroke-linejoin="round" paint-order="stroke"/>')
            else:
                parts.append(f'<text transform="translate({tx:.1f},{ty:.1f}) rotate({angle:.1f})" '
                             f'y="{TRAM_NUMBER_SIZE * 0.36:.1f}" font-size="{TRAM_NUMBER_SIZE}" font-weight="700" '
                             f'text-anchor="middle" fill="{fill}" stroke="#fff" stroke-width="3" '
                             f'stroke-linejoin="round" paint-order="stroke">{escape(t)}</text>')
            pos += w + gap
        return "".join(parts)

    def entry(x, y, h, lines_):  # the text beside a sample, centred on its height
        n = len(lines_)
        top = y + h / 2 - (n * body * 1.25) / 2 + body * 0.85
        for j, s in enumerate(lines_):
            grey = s.startswith("~")
            text(x + x_text, top + j * body * 1.25, s.lstrip("~"), small if grey else body, fill="#555" if grey else "#000")

    # Blocks: (height, draw(x, y)), in sections with a heading; each map puts them in two columns.
    def block(h, svg_at, lines_, gap=15):
        def draw(x, y):
            sample(x, y + svg_at(h)[0], svg_at(h)[1])
            entry(x, y, h, lines_)
        return (h + gap, draw)

    def bar(colour, casing, w, cw, label, rows=1):  # a short line and one row of text
        def draw(x, y):
            for j, (c_, cs_, lab) in enumerate(colour if rows > 1 else [([colour], [casing], label)]):
                dx = 300 * j
                if c_:
                    for m, (cc, cc_s) in enumerate(zip(c_, cs_)):
                        seg = 70 / k / len(c_)
                        sample(x + dx, y + 10, stroke(f"M{m * seg:.1f} 0h{seg:.1f}", cc, cc_s, w, cw))
                text(x + dx + 90, y + 18, lab)
        return (40, draw)

    def heading(s):
        return (40, lambda x, y: text(x, y + 22, s, head, True))

    def space(h):
        return (h, lambda x, y: None)

    u1, u1c = metro_rows[0][1], metro_rows[0][2]
    bb_w, bb_cw = (RAPID_BB_W, RAPID_BB_CASING_W) if rapid else (TRAM_W if not colored else OWN_W, TRAM_CASING_W if not colored else OWN_CASING_W)
    metro = [heading("Schnellverbindungen"),
             block(95, lambda h: (55, stroke(f"M0 0H{L - 20:.1f}", u1, u1c, LINE_W, CASING_W)
                                  + f'<circle cx="{L * 0.3:.1f}" cy="0" r="4.8" fill="#fff" stroke="#000" stroke-width="2"/>'
                                  + name(L * 0.3, 30, up("Station"), 17, anchor="middle")
                                  + f'<circle cx="{L - 20:.1f}" cy="0" r="8.5" fill="#fff" stroke="#000" stroke-width="3"/>'
                                  + name(L - 20, -16, up("Endstation"), 25, True, "end") + badge(L - 20, 14, metro_rows[0][0], u1)),
                   ["U-Bahn mit Station", "und Endstation"])]
    metro += [bar(c, cs, LINE_W, CASING_W, label) for _, c, cs, label in metro_rows] + [space(15)]
    (a, ac), (b, bc) = [(r[1], r[2]) for r in metro_rows[1:2] + metro_rows[3:4]]
    metro.append(block(70, lambda h: (h / 2, stroke(f"M0 {-PARALLEL_GAP / 2}H{L:.1f}", a, ac, LINE_W, CASING_W)
                                      + stroke(f"M0 {PARALLEL_GAP / 2}H{L:.1f}", b, bc, LINE_W, CASING_W)
                                      + "".join(f'<path d="M{L * 0.5:.1f} {-PARALLEL_GAP / 2}V{PARALLEL_GAP / 2}" stroke="{c_}" '
                                                f'stroke-width="{w_}" stroke-linecap="round" fill="none"/>'
                                                for c_, w_ in (("#000", 11.6), ("#fff", 7.6)))
                                      + name(L * 0.5, -22, up("Station"), 17, anchor="middle")),
                       ["Station mehrerer Linien:", "~eine Station, Umsteigen"]))
    rail, s_bars = [], []
    if sbahn:
        s_bars = [bar(c, darker(c), LINE_W, CASING_W, label) for c, label in
                  ((S_PINK, "S-Bahn-Stammstrecke"), (S_GREEN, "S45  Handelskai – Hütteldorf"), (S_BLUE, "übrige S-Bahn-Linien"))]
        s_bars.append(space(15))
        rail += [block(60, lambda h: (h / 2, stroke(f"M{L * 0.68:.1f} 0H{L:.1f}", S_BLUE, darker(S_BLUE), LINE_W, CASING_W)
                 + f'<text x="{L * 0.65:.1f}" y="6" font-size="{EXIT_SIZE}" text-anchor="end" stroke="#fff" stroke-width="3" '
                 f'paint-order="stroke"><tspan font-weight="700" fill="{darker(S_BLUE, 0.7)}">S2</tspan> nach Mödling</text>'),
                 ["Linie verlässt die Stadt"])]
    bb_dots = "".join(f'<circle cx="{q:.1f}" cy="0" r="{BB_STOP_R}" fill="#fff" stroke="{BB_CASING}" stroke-width="1.2"/>'
                      for q in (L * 0.25, L * 0.6)) if rapid else ""
    rail.append(block(50, lambda h: (h / 2, stroke(f"M0 0H{L:.1f}", BB_COLOR, BB_CASING, bb_w, bb_cw) + bb_dots),
                      ["Badner Bahn (BB)"] + (["~mit Haltestelle"] if rapid else []), 5))
    if trams and not colored:
        n_d = int(L // BB_DASH)
        stripes = "".join(f'<path d="M{j * BB_DASH:.1f} 0h{BB_DASH}" stroke="{(TRAM_COLOR, BB_COLOR)[j % 2]}" '
                          f'stroke-width="{TRAM_W}"/>' for j in range(n_d))
        rail.append(block(50, lambda h: (h / 2, f'<path d="M0 0H{n_d * BB_DASH}" stroke="{BB_CASING}" '
                                         f'stroke-width="{TRAM_CASING_W}"/>' + stripes),
                          ["Badner Bahn und Straßenbahn", "~auf demselben Gleis"]))
    rail.append(block(50, lambda h: (h / 2, stroke(f"M0 0H{L / 2:.1f}", u1, u1c, LINE_W, CASING_W)
                                     + stroke(f"M{L / 2:.1f} 0H{L:.1f}", lighter(u1), u1c, LINE_W, CASING_W)),
                      ["im Tunnel: heller"], 10))
    if sbahn:
        rail.append(block(50, lambda h: (h / 2, f'<path d="M0 0H{L:.1f}" stroke="#000" stroke-width="{CASING_W}"/>'
                          f'<path d="M0 0H{L:.1f}" stroke="{CLOSED_FILL}" stroke-width="{LINE_W}"/>'
                          f'<path d="M0 0H{L:.1f}" stroke="#000" stroke-width="{LINE_W}" stroke-dasharray="{CLOSED_DASH}"/>'
                          f'<g transform="translate({L / 2:.1f},0)"><circle r="11" fill="#fff" stroke="#000" stroke-width="2.5"/>'
                          '<path d="M-6,-6L6,6M6,-6L-6,6" stroke="#000" stroke-width="2.5"/></g>'),
                          ["gesperrt (Bauarbeiten)"], 0))

    # Trams and buses
    local = []
    if trams or colored or buses:
        local.append(heading("Straßenbahn und Bus" if buses else "Straßenbahn"))
    kinds = []
    if trams and not colored:
        kinds.append((TRAM_COLOR, TRAM_CASING, TRAM_W, TRAM_CASING_W, TRAM_STOP_R, TRAM_END_R, 1.2, "43",
                      ["Straßenbahn mit Haltestelle", "und Endstelle", f"~{trams} Linien, alle in Rot"]))
    if buses:
        kinds.append((BUS_COLOR, BUS_CASING, BUS_W, BUS_CASING_W, BUS_STOP_R, BUS_END_R, 1, "13A",
                      ["Bus mit Haltestelle", "und Endstelle", f"~{buses} Linien, alle in Blau"]))
    for colour, casing, w, cw, r_stop, r_end, sw_, numbers, label in kinds:
        def svg_at(h, colour=colour, casing=casing, w=w, cw=cw, r_stop=r_stop, r_end=r_end, sw_=sw_, numbers=numbers):
            end_x = L - 10
            return (70, stroke(f"M0 0H{end_x:.1f}", colour, casing, w, cw)
                    + "".join(f'<circle cx="{q:.1f}" cy="0" r="{r_stop}" fill="#fff" stroke="{casing}" stroke-width="{sw_}"/>'
                              for q in (L * 0.12, L * 0.42))
                    + name(L * 0.42, 22, "Haltestelle", TRAM_NAME_SIZE, anchor="middle")
                    + f'<circle cx="{end_x:.1f}" cy="0" r="{r_end}" fill="#fff" stroke="{casing}" stroke-width="{sw_}"/>'
                    + name(end_x, -10, "Endstelle", TRAM_END_SIZE, True, "end")
                    + number_badge(end_x, -10 - TRAM_END_SIZE - TRAM_NUMBER_SIZE - 9, numbers, colour))
        local.append(block(100, svg_at, label))
    if colored:  # lines side by side, a white bar where they stop, an end label with each line's colour
        cols = [g[0][0] for g in colored[:3]]
        cass = [g[1][0] for g in colored[:3]]
        step = OWN_W
        def svg_at(h):
            end_x = L - 10
            lines_ = "".join(stroke(f"M0 {(j - 1) * step:.1f}H{end_x:.1f}", c_, cs_, OWN_W, OWN_CASING_W)
                             for j, (c_, cs_) in enumerate(zip(cols, cass)))
            stop = (f'<path d="M{L * 0.42:.1f} {-step * 1.5 - 1:.1f}V{step * 1.5 + 1:.1f}" stroke="#000" stroke-width="5" '
                    f'stroke-linecap="round"/><path d="M{L * 0.42:.1f} {-step * 1.5 - 1:.1f}V{step * 1.5 + 1:.1f}" '
                    f'stroke="#fff" stroke-width="3" stroke-linecap="round"/>')
            f = font(TRAM_NUMBER_SIZE, True)
            nums = [g[2].split(", ")[0] for g in colored[:3]]
            widths = [f.getlength(n) / 10 + 8 for n in nums]
            x_ = end_x - sum(widths)
            top = -12 - TRAM_END_SIZE - TRAM_NUMBER_SIZE - 9
            badges = ""
            for n, c_, wd in zip(nums, cols, widths):
                ink = "#000" if oklab(c_)[0] > 0.72 else "#fff"
                badges += (f'<rect x="{x_:.1f}" y="{top:.1f}" width="{wd:.1f}" height="{TRAM_NUMBER_SIZE + 2}" rx="2.5" fill="{c_}"/>'
                           f'<text x="{x_ + wd / 2:.1f}" y="{top + TRAM_NUMBER_SIZE * 0.93:.1f}" font-size="{TRAM_NUMBER_SIZE}" '
                           f'font-weight="700" text-anchor="middle" fill="{ink}">{n}</text>')
                x_ += wd
            return (70, lines_ + stop + name(L * 0.42, 26, "Haltestelle", TRAM_NAME_SIZE, anchor="middle")
                    + name(end_x, -12, "Endstelle", TRAM_END_SIZE, True, "end") + badges)
        local.append(block(105, svg_at, ["Straßenbahnen nebeneinander,", "mit Haltestelle und Endstelle",
                                         "~jede Linie in ihrer Farbe:"]))
        pairs = list(zip(colored[::2], list(colored[1::2]) + [None]))
        for a_, b_ in pairs:
            row = [(a_[0], a_[1], a_[2])] + ([(b_[0], b_[1], b_[2])] if b_ else [])
            local.append(bar(row, None, OWN_W, OWN_CASING_W, None, rows=2))
        local.append(space(15))
    if hints:
        fill, nums, one = (BUS_COLOR, ("13A", "14A"), "9A") if buses else (TRAM_COLOR, ("37", "38"), "5")
        casing, w, cw = (BUS_CASING, BUS_W, BUS_CASING_W) if buses else (TRAM_CASING, TRAM_W, TRAM_CASING_W)
        def fork(h):
            f_ = L * 0.55
            u = (L - f_) * 0.7
            return (75, stroke(f"M0 0H{L:.1f}", fill, casing, w, cw)
                    + stroke(f"M{f_:.1f} 0L{f_ + u:.1f} {-u:.1f}", fill, casing, w, cw)
                    + hint(f_ * 0.5, 0, 0, list(nums), fill)
                    + hint(f_ + (L - f_) * 0.55, 0, 0, [nums[0]], fill)
                    + hint(f_ + u * 0.55, -u * 0.55, -45, [nums[1]], fill))
        local.append(block(110, fork, ["Liniennummern, wo sich", "Linien teilen, treffen", "oder kreuzen"]))
        local.append(block(60, lambda h: (h / 2, stroke(f"M0 0H{L:.1f}", fill, casing, w, cw) + hint(L / 2, 0, 0, [one, "▶"], fill)),
                           ["Linie fährt hier nur in", "Pfeilrichtung"]))
    if trams or colored:
        tc, tcs = (TRAM_COLOR, TRAM_CASING) if not colored else (colored[0][0][0], colored[0][1][0])
        tw, tcw = (TRAM_W, TRAM_CASING_W) if not colored else (OWN_W, OWN_CASING_W)
        local.append(block(50, lambda h: (h / 2, stroke(f"M0 0H{L / 2:.1f}", tc, tcs, tw, tcw)
                                          + stroke(f"M{L / 2:.1f} 0H{L:.1f}", lighter(tc), tcs, tw, tcw)),
                           ["Straßenbahn im Tunnel"], 25))

    # Names
    names = [heading("Namen")]
    stations = "U-Bahn- und S-Bahn-Station" if sbahn else "U-Bahn-Station"
    rows_ = [(name(0, 0, up("Karlsplatz") if caps else "Karlspl.", 17), stations if caps else "Station")]
    if trams or colored or buses:
        rows_ += [(name(0, 0, "Rathausplatz", TRAM_NAME_SIZE), "Haltestelle"),
                  (name(0, 0, "Neuwaldegg", TRAM_END_SIZE, True), "Endstelle")]
    else:
        rows_ += [(name(0, 0, "Hütteldorf", 25, True), "Endstation der U-Bahn")]
    rows_ += [(name(0, 0, "Brüßlg." if caps else "Westbf.", TRAM_NAME_SIZE if caps else 17), short)]
    for svg_, label in rows_:
        label = label.split("\n")
        names.append((42 + (len(label) - 1) * body * 1.25, lambda x, y, svg_=svg_, label=label: (
            sample(x, y + 32, svg_), [text(x + x_text, y + 32 + j * body * 1.25, s) for j, s in enumerate(label)])))

    if local:
        columns = [metro + s_bars + rail, local + names]
    else:  # A3: narrow, so that it keeps clear of "S40 nach St. Pölten"
        columns = [metro + s_bars, rail + [space(25)] + names]
    x0, y0 = 90, 245
    bottoms = []
    for c, col in enumerate(columns):
        x, y = x0 + c * (col_w + gap_x), y0
        for h, draw in col:
            draw(x, y)
            y += h
        bottoms.append(y)
    height = max(bottoms) + 40
    width = 2 * col_w + gap_x + 2 * (x0 - 50)
    f, foot = font(small, False), []
    for s in stand:  # each item on a new line, wrapped to the panel
        words = s.split(" ")
        foot.append(words[0])
        for word in words[1:]:
            if f.getlength(foot[-1] + " " + word) / 10 <= width - 2 * (x0 - 50):
                foot[-1] += " " + word
            else:
                foot.append(word)
    for j, s in enumerate(foot):
        text(x0, height + j * small * 1.3, s, small, fill="#555")
    height += len(foot) * small * 1.3 + 15
    head_svg = (f'<rect x="50" y="50" width="{width}" height="{height - 50}" rx="24" fill="#fff"/>'
                f'<text x="{x0}" y="150" font-size="90" font-weight="700">Wien</text>'
                f'<text x="{x0}" y="205" font-size="30">{escape(title)}</text>'
                f'<path d="M{x0} 232H{50 + width - (x0 - 50)}" stroke="#000" stroke-width="1.5"/>')
    return head_svg + "".join(out), width, height


def main():
    global PX_PER_M, SMOOTH, BESIDE_DIST, SHORT_GASSE, SHORT_PLATZ, TRAM_END_SIZE, TRAM_NAME_SIZE, TRAM_NUMBER_SIZE, TRAM_W, TRAM_CASING_W
    spec, osm = parse_args(sys.argv[1:])
    names, mode, trams = list(spec.metro), spec.mode, list(spec.trams)
    buses = all_buses() if spec.buses == ("all",) else list(spec.buses)
    rapid, sbahn, poster = spec.rapid, spec.sbahn, spec.poster is not None
    if rapid:
        TRAM_W, TRAM_CASING_W = RAPID_BB_W, RAPID_BB_CASING_W
        SHORT_GASSE = SHORT_PLATZ = True
    # Colours are chosen once the lines are on their own tracks (spread_colours).
    colored = {n: None for n in FINAL_TRAMS if n != "BB"} if spec.colored else {}
    page_mm, zoom, frame_scale = POSTERS[spec.poster] if poster else (None, 1, 1)
    if colored:  # every line on its own track, so they're thinner
        TRAM_W, TRAM_CASING_W = OWN_W, OWN_CASING_W
    if poster:
        TRAM_END_SIZE, TRAM_NAME_SIZE, TRAM_NUMBER_SIZE = POSTER_TRAM_SIZES
        SHORT_GASSE = True
    # A larger map needs less smoothing, and lines have to be closer to overlap.
    PX_PER_M, SMOOTH, BESIDE_DIST = PX_PER_M * zoom, SMOOTH / zoom, BESIDE_DIST / zoom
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
    width, height = (round((b - a) * PX_PER_M + 2 * MARGIN) for a, b in ((x0, x1), (y0, y1)))

    left, upper_edge, paper = MARGIN, MARGIN, f'width="{width}" height="{height}"'
    if poster:  # centre the city on the page
        page = max(width / page_mm[0], height / page_mm[1])  # px per mm
        page_w, page_h = (round(page * mm) for mm in page_mm)
        left, upper_edge = left + (page_w - width) / 2, upper_edge + (page_h - height) / 2
        width, height, paper = page_w, page_h, f'width="{page_mm[0]}mm" height="{page_mm[1]}mm"'

    def px(p):
        return (p[0] - x0) * PX_PER_M + left, (y1 - p[1]) * PX_PER_M + upper_edge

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
        clear = (CASING_W + 1) / PX_PER_M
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
            count = 2 * max(1, round((b - a) * PX_PER_M / DASH / 2)) + 1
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
                stroke(upper, a, b, "butt", inset=2 / PX_PER_M)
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
                count = 2 * max(1, round((b - a) * PX_PER_M / DASH / 2)) + 1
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
                        outlines.append(f'<path d="{path(g)}" stroke="{BB_CASING}" stroke-width="{TRAM_CASING_W}" '
                                        f'stroke-linecap="{cap}"/>')
                        fills.append(f'<path d="{path(g)}" stroke="{lighter(BB_COLOR) if tunnel else BB_COLOR}" '
                                     f'stroke-width="{TRAM_W}" stroke-linecap="{cap}"/>')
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
                clear = ((CASING_W + (CASING_W if high != "BB" else TRAM_CASING_W)) / 2 + 1) / PX_PER_M
                if lo > hi:
                    (raise_u if kind == "U" else raise_s).append((low, *around(g_low, q, g_high, clear)))
                near = min(stops[low], key=lambda s: abs(s[0] - lines[low].project(q)))[1] if kind == "U" else \
                    min(s_lines[low]["stops"], key=lambda s: abs(s[0] - s_lines[low]["real"].project(q)), default=(0, "?"))[1]
                report.append(f"  crossing: {low} ({lo}) and {high} ({hi}) near {near}: "
                              + (f"{low} drawn above" if lo > hi else f"{high} above" if lo < hi else f"SAME LEVEL, {high} above"))
        svg.append('<g id="raised-rapid" fill="none" stroke-linejoin="round">')
        for m, a, b in raise_u:
            stroke(m, a, b, "butt", inset=2 / PX_PER_M)
        for n, a, b in raise_s:
            s_stroke(n, a, b, "butt", inset=2 / PX_PER_M)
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
                        clear = ((CASING_W + TRAM_CASING_W) / 2 + 1) / PX_PER_M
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
                        clear = ((CASING_W + TRAM_CASING_W) / 2 + 1) / PX_PER_M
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
                below[f"{m}/{k}"], under[f"{m}/{k}"] = g, TRAM_CASING_W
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
            count = 2 * max(1, round((b - a) * PX_PER_M / BB_DASH / 2)) + 1
            dash = (b - a) / count
            return [f'<path d="{path(substring(g, a + j * dash, a + (j + 1) * dash))}" '
                    f'stroke="{fill}" stroke-width="{TRAM_W}"/>' for j in range(1, count, 2)]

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
                                            f'stroke-width="{TRAM_CASING_W}" stroke-linecap="{cap}"/>')
                            colour_fills.append(f'<path d="{d}" stroke="{lighter(c) if layer else c}" '
                                                f'stroke-width="{TRAM_W}" stroke-linecap="{cap}"/>')
                            continue
                        for a, b, same in together(g) if n == "BB" else [(0, g.length, False)]:
                            if same:
                                striped += b - a
                                stripes += dashes(g, a, b, fill)
                            else:
                                d = path(substring(g, a, b))
                                outlines.append(f'<path d="{d}" stroke="{casing}" stroke-width="{TRAM_CASING_W}" '
                                                f'stroke-linecap="{cap}"/>')
                                fills.append(f'<path d="{d}" stroke="{fill}" stroke-width="{TRAM_W}" '
                                             f'stroke-linecap="{cap}"/>')
            svg += outlines + fills + colour_fills + stripes
        if "BB" in trams and not colored:
            report.append(f"Badner Bahn striped: {striped:.0f} m")
        svg.append('</g><g id="raised" fill="none" stroke-linejoin="round">')
        for m, a, b in raised:
            stroke(m, a, b, "butt", inset=2 / PX_PER_M)
        for m, a, b in raised_s:
            s_stroke(m, a, b, "butt", inset=2 / PX_PER_M)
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
                return min(math.dist(p, r) for r in places[s]["points"]) / PX_PER_M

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
                            + [LineString([px(q) for q in g.coords]).buffer(TRAM_CASING_W / 2 + 1) for _, g in bb_pieces])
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
            short="g. = gasse, pl. = platz,\nbf. = bahnhof, str. = straße" if SHORT_PLATZ else "g. = gasse, str. = straße")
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
        ox, oy, width, height = crop_page(reach, frame_scale, page_mm, legend_w, legend_h, 1000 * PX_PER_M,
                                          report, width, height)
    legend_box = box(ox, oy, ox + (legend_w + 80) * frame_scale, oy + (legend_h + 70) * frame_scale)
    frame = box(ox, oy, ox + width, oy + height)
    if spec.crop:  # names keep clear of the legend too
        frame = frame.difference(legend_box)
    if sbahn:  # to check: other stations close to a U-Bahn station
        for s, v in places.items():
            if s not in metro_places:
                for m in metro_places:
                    d = min(math.dist(a, b) for a in v["points"] for b in places[m]["points"]) / PX_PER_M
                    if d < RAPID_CHECK:
                        merged.append(f"NOT merged: {s} is {d:.0f} m from {m}")
        for s, q in bb_dots:
            if any(s in v["names"] for v in places.values()):
                continue
            for m in metro_places:
                d = min(math.dist(px((q.x, q.y)), b) for b in places[m]["points"]) / PX_PER_M
                if d < RAPID_CHECK:
                    merged.append(f"NOT merged: {s} (BB) is {d:.0f} m from {m}")
    if poster and trams:
        route = unary_union([route] + [LineString([px(q) for q in g.coords]).buffer(TRAM_CASING_W / 2 + 1)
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
            group = next((g for g in exits if g[0].distance(p) < 500 * PX_PER_M), None)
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
        all_routes = unary_union([route] + [LineString([px(q) for q in g.coords]).buffer(TRAM_CASING_W / 2 + 1)
                                            for _, g in all_pieces])
        metro_markers = [v["marker"] for v in places.values()]
        def line_hints():
            """Line numbers along the lines, next to junctions where one could take a wrong turn (see
            HINT_NEAR). Placed before all names, so that the names avoid them. Returns SVG elements."""
            hint_font, hint_h = font(TRAM_NUMBER_SIZE, True), TRAM_NUMBER_SIZE
            gap = hint_font.getlength(HINT_GAP) / 10
            near_px, end_px = HINT_NEAR * PX_PER_M, HINT_END * PX_PER_M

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
                add_pieces(g, TRAM_CASING_W, "BB")
            for n in trams:
                for _, g in tram_lines[n]:
                    add_pieces(g, TRAM_CASING_W, n)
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
                    (TRAM_COLOR, line_order, TRAM_CASING_W, {n: tram_lines[n] for n in trams if n != "BB"}, tram_data),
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
                        ways = [g for g in ways if all(g.distance(q) < HINT_ONE_WAY * PX_PER_M for q in samples)]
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
                report.append(f"  no room: {label_}: {why}, stretch {length / PX_PER_M:.0f} m, "
                              f"window {window / PX_PER_M:.0f} m, at {q.x:.0f}, {q.y:.0f} px")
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
                         and v["marker"].distance(at) < SAME_STATION * PX_PER_M), None)

        def add_name(stop, end, marker=None):
            """marker: of the stop, if it isn't a tram stop."""
            size = TRAM_END_SIZE if end else TRAM_NAME_SIZE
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
            f, row_h = font(TRAM_NUMBER_SIZE, True), TRAM_NUMBER_SIZE + 2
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
                    r_ = NUMBERS_LEFT_R * PX_PER_M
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
                            f'y="{y + 1.5 + row_h * r_ + TRAM_NUMBER_SIZE * 0.93:.1f}" font-size="{TRAM_NUMBER_SIZE}" '
                            f'font-weight="700" text-anchor="middle" fill="{ink}" stroke="none">{n}</text>')
                        cx += cw
                return
            spans = "".join(f'<tspan x="{x + w / 2:.1f}" y="{y + 1.5 + row_h * k + TRAM_NUMBER_SIZE * 0.93:.1f}">{s}</tspan>'
                            for k, s in enumerate(text))
            tram_labels.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="3.5" fill="{fill}" '
                f'stroke="none"/><text font-size="{TRAM_NUMBER_SIZE}" font-weight="700" text-anchor="middle" '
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
            if station and places[station]["marker"].distance(q) < BUS_HUB * PX_PER_M:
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
            elif any(name_parts(e) & name_parts(s) and tram_point(e).distance(q) < SAME_STATION * PX_PER_M
                     for e in end_labels):
                kinds["T"] += 1
            elif any(b == s and bq.distance(q) < SAME_STATION * PX_PER_M for b, bq in bus_named):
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
                              and min(q.distance(o) for o in c) < NAME_CLUSTER * PX_PER_M), None)
                if group is None:
                    clusters.append((s, [q]))
                else:
                    group.append(q)
            items, at_station, at_bus_end = [], set(), set()
            for s, c in clusters:
                parts = name_parts(s)
                if any(short(m) in parts and min(v["marker"].distance(q) for q in c) < SAME_STATION * PX_PER_M
                       for m, v in places.items()):
                    at_station.add(s)
                elif any(name_parts(b) & parts and min(bq.distance(q) for q in c) < SAME_STATION * PX_PER_M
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
                                  and min(q.distance(o) for o in c) < NAME_CLUSTER * PX_PER_M), None)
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
                    found = shown_tree.query(shapely.MultiPoint(c).buffer(SAME_STATION * PX_PER_M), predicate="intersects")
                    if any(name_parts(shown[i][0]) & parts for i in found):
                        bus_shown += 1
                    else:
                        bus_items.append((s, c))
                items += bus_items
            placed = place_together(items, TRAM_NAME_SIZE, all_routes, taken + [legend_box],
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
                spans = "".join(f'<tspan x="{ax:.1f}" y="{top + TRAM_NAME_SIZE * (0.86 + 1.1 * k):.1f}">{escape(v)}</tspan>'
                                for k, v in enumerate(text))
                tram_labels.append(f'<text font-size="{TRAM_NAME_SIZE}" text-anchor="{anchor}">{spans}</text>')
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
                outer, inner = (TRAM_CASING_W, TRAM_W) if fills in ([TRAM_COLOR], [BB_COLOR]) or set(fills) <= set(colored.values()) else (CASING_W, LINE_W)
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
    km = 1000 * PX_PER_M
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
