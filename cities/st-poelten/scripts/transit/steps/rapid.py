"""Step for the S-Bahn and, on A3, the Badner Bahn."""
from types import SimpleNamespace

import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import linemerge, substring, unary_union

from transit import settings as S
from transit.colours import darker, lighter
from transit.geometry import cumulative, distances, flag_runs, moved_point, segment_tree
from transit.osm import load, load_sbahn, load_tram, track_level, way
from transit.trams import attach, ease_join, follow, in_parts, move_beside, Tracks, tram_route, tram_stops
from transit.settings import *  # noqa: F403


def draw_rapid(ctx, metro):
    """The S-Bahn (and, on A3, the Badner Bahn), above the U-Bahn; the Stammstrecke closure."""
    sbahn, city, color, report, osm, rapid, path, svg, names = ctx.sbahn, ctx.city, ctx.color, ctx.report, ctx.osm, ctx.rapid, ctx.path, ctx.svg, ctx.names
    lines, stops, stroke = metro.lines, metro.stops, metro.stroke
    closed_part = rails = s_stroke = None  # only set for some maps
    # S-Bahn and Badner Bahn (`schnell`), above the U-Bahn. Where OSM says a line
    # that's drawn below is higher at a crossing, a piece of it is drawn again on top.
    s_lines, bb_pieces, bb_parts, rapid_stops, rapid_exits, closure, closure_at = {}, [], [], [], [], None, None
    if sbahn:
        earlier = []
        for n in S.S_LINES:
            v = load_sbahn(n, ctx.land)  # on through BACKGROUND_ONLY's towns (Linz: Traun)
            drawn, moved = move_beside(v["line"], lines, CASING_W)
            v["real"], v["drawn"] = follow((v["line"], drawn), [(q, S_SHARED) for q in earlier], S_SHARED_MIN)
            if n in S.S_BESIDE:  # from its real course: follow() may have put it on the other line
                m = S.S_BESIDE[n]
                v["drawn"], moved = move_beside(v["line"], {m: s_lines[m]["drawn"]}, S.S_WIDTH[n][1], {m: S.S_WIDTH[m][1]})
            if n in S.S_END_AT:
                m, stop, length = S.S_END_AT[n]
                (a, b), o = [next(moved_point((w["real"], w["drawn"]), pos) for pos, name, _ in w["stops"] if name == stop)
                             for w in (v, s_lines[m])], s_lines[m]["drawn"]
                at, length, pts = o.project(b), length / S.PX_PER_M, []
                for x, y in o.coords:
                    t = min(max(1 - abs(o.project(Point(x, y)) - at) / length, 0), 1)
                    t = t * t * (3 - 2 * t)
                    pts.append((x + t * (a.x - b.x), y + t * (a.y - b.y)))
                s_lines[m]["drawn"] = LineString(pts)
            if n in S.S_FOLLOW:  # the user's corridors, on tracks further apart
                m, limit, between = S.S_FOLLOW[n]
                at = sorted(pos for pos, name, _ in v["stops"] if name in between)
                v["drawn"] = follow((v["real"], v["drawn"]), [((s_lines[m]["real"], s_lines[m]["drawn"]), limit)],
                                    S_SHARED_MIN, S_BLUE_BRIDGE, S_BLUE_FADE, (at[0], at[-1]))[1]
                if n in S.S_EASE:  # curve into the other line where it joins it
                    stop, length = S.S_EASE[n]
                    pos = next(pos for pos, name, _ in v["stops"] if name == stop)
                    cum_r, cum_d = cumulative(v["real"]), cumulative(v["drawn"])
                    j = float(np.interp(pos, cum_r, cum_d))
                    own = 1 if at[-1] <= pos + 1 else -1  # which side of the station has its own track
                    v["drawn"] = ease_join(v["drawn"], *sorted((j, j + own * length)))
            if n not in S.S_COLOR:  # blue lines on tracks side by side: one blue line (user)
                blue_before = [(q, S_SHARED_BLUE) for m, q in zip(s_lines, earlier) if m not in S.S_COLOR]
                v["drawn"] = follow((v["real"], v["drawn"]), blue_before, S_SHARED_MIN, S_BLUE_BRIDGE, S_BLUE_FADE)[1]
            if n in S.STAMM_LINES:  # also short stretches, where the relations end differently (Praterstern)
                v["drawn"] = follow((v["real"], v["drawn"]), [(earlier[0], S_SHARED)], STAMM_MIN)[1]
            earlier.append((v["real"], v["drawn"]))
            v["color"] = color[n] = S.S_COLOR.get(n, S_BLUE)
            s_lines[n] = v
            report.append(f"{n}: {v['drawn'].length:.0f} m, stops up to {max(s[2] for s in v['stops']):.1f} m "
                          f"from the line, leaves the city towards {[x for x in v['exits'] if x] or 'none'}, "
                          f"moved: {moved or 'none'}, pieces in the city: {v['pieces']}")
            report.append("  " + " – ".join(s[1] for s in v["stops"]))
        # Only closed where no line runs as usual: where the routes end before the
        # gap, the relations differ a little (some end on a siding).
        open_parts = unary_union([substring(v["real"], a, b) for v in s_lines.values()
                                  for a, b in flag_runs(cumulative(v["real"]), [not f[2] for f in v["flags"]])])
        open_tree = segment_tree(open_parts)
        for n, v in s_lines.items():
            cum_d = cumulative(v["drawn"])
            far = distances(v["real"].coords, open_parts, open_tree) > S_APART
            shut = [bool(f[2] and x) for x, f in zip(far, v["flags"])]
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

        rails = Tracks(osm) if ctx.trams or rapid else None  # Salzburg has no tram tracks (2026-12-21)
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
            line_w, casing_w = S.S_WIDTH.get(n, (LINE_W, CASING_W))
            svg.append(f'<path d="{path(substring(g, a + inset, b - inset))}" stroke="{darker(c)}" '
                       f'stroke-width="{casing_w}" stroke-linecap="{cap}"/>')
            edges = [a, *(x for s, e in skip for x in (max(s, a), min(e, b)) if min(e, b) > max(s, a)), b]
            for s, e in zip(edges[::2], edges[1::2]):
                svg.append(f'<path d="{path(substring(g, s, e))}" stroke="{c}" stroke-width="{line_w}" '
                           f'stroke-linecap="{cap if (s, e) == (a, b) else "butt"}"/>')
            for s, e in v["tunnels"]:
                if min(b, e) > max(a, s):
                    svg.append(f'<path d="{path(substring(g, max(a, s), min(b, e)))}" stroke="{lighter(c)}" '
                               f'stroke-width="{line_w}"/>')

        def closed_part(g):
            d = path(g)
            return (f'<path d="{d}" stroke="#000" stroke-width="{CASING_W}"/>'
                    f'<path d="{d}" stroke="{CLOSED_FILL}" stroke-width="{LINE_W}"/>'
                    f'<path d="{d}" stroke="#000" stroke-width="{LINE_W}" stroke-dasharray="{CLOSED_DASH}"/>')

        # Blue lines first, then the green and the pink one on top. Where S45 shares
        # track with a blue line, it's striped.
        order_s = sorted(s_lines, key=lambda n: (n not in S.S_BESIDE, n in S.S_COLOR, n == "S"))
        blue = unary_union([v["drawn"] for n, v in s_lines.items() if n not in S.S_COLOR])
        stripes = {}
        # Graz (2026-12-19): every line has its own colour, so a line is striped wherever it's on the
        # path of a line drawn before it in another colour. In Vienna, that's S45 on the blue lines.
        has_blue = not set(S.S_COLOR) >= set(S.S_LINES)
        for n in S.S_COLOR:
            g, runs = s_lines[n]["drawn"], []
            under = unary_union([s_lines[m]["drawn"] for m in order_s[:order_s.index(n)]
                                 if s_lines[m]["color"] != s_lines[n]["color"]]) if n in S.S_STRIPED else blue
            k = max(round(g.length / 5), 1)
            for i in range(k):
                same = g.interpolate((i + 0.5) / k, normalized=True).distance(under) < 2.5
                if runs and runs[-1][2] == same:
                    runs[-1][1] = (i + 1) / k * g.length
                else:
                    runs.append([i / k * g.length, (i + 1) / k * g.length, same])
            stripes[n] = [(a, b) for a, b, same in runs if same and b - a >= 100] if n in S.S_STRIPED else []
            report.append(f"{n} on the same path as {'a blue line' if has_blue else 'a line in another colour'}: {[(round(a), round(b)) for a, b, s in runs if s and b - a >= 20] or 'none'}"
                          + (" (striped)" if stripes[n] else ""))

        def shared_by_more(n, a, b):
            """The stretches of line n from a to b (m along it) that it shares with lines of two or more other
            colours: (start, end, those colours). All colours take turns there (Innsbruck, S3, S4 and S6 at
            Hauptbahnhof, 2026-12-24: S4's and S6's own stripes left almost nothing of S3)."""
            g, runs = s_lines[n]["drawn"], []
            below = [s_lines[m] for m in order_s[:order_s.index(n)] if s_lines[m]["color"] != s_lines[n]["color"]]
            k = max(round((b - a) / 5), 1)
            for i in range(k):
                q = g.interpolate(a + (i + 0.5) / k * (b - a))
                on = list(dict.fromkeys(v["color"] for v in below if q.distance(v["drawn"]) < 2.5))
                if runs and runs[-1][2] == on:
                    runs[-1][1] = a + (i + 1) / k * (b - a)
                else:
                    runs.append([a + i / k * (b - a), a + (i + 1) / k * (b - a), on])
            return [r for r in runs if len(r[2]) > 1 and r[1] - r[0] >= 100]

        svg.append('<g id="s-bahn" fill="none" stroke-linejoin="round">')
        for n in order_s:
            g = s_lines[n]["drawn"]
            svg.append(f'<path d="{path(g)}" stroke="{darker(s_lines[n]["color"])}" stroke-width="{S.S_WIDTH.get(n, (LINE_W, CASING_W))[1]}" '
                       'stroke-linecap="round"/>')
        for n in order_s:
            v = s_lines[n]
            before = len(svg)
            s_stroke(n, 0, v["drawn"].length, "round", skip=stripes.get(n, ()))
            del svg[before]  # the outline is already there
            pairs = []  # the stretches striped in two colours
            for a, b in stripes.get(n, ()):
                rest = a
                for s, e, colours in shared_by_more(n, a, b):
                    pairs.append((rest, s))
                    rest = e
                    colours = [*colours, v["color"]]
                    count = len(colours) * max(1, round((e - s) * S.PX_PER_M / DASH / len(colours)))
                    dash = (e - s) / count
                    svg += [f'<path d="{path(substring(v["drawn"], s + j * dash, s + (j + 1) * dash))}" '
                            f'stroke="{colours[j % len(colours)]}" stroke-width="{LINE_W}"/>' for j in range(count)]
                pairs.append((rest, b))
            for a, b in pairs:
                if b - a < 1:
                    continue
                count = 2 * max(1, round((b - a) * S.PX_PER_M / DASH / 2)) + 1
                dash = (b - a) / count
                for j in range(1, count, 2):
                    svg.append(f'<path d="{path(substring(v["drawn"], a + j * dash, a + (j + 1) * dash))}" '
                               f'stroke="{v["color"]}" stroke-width="{LINE_W}"/>')
        # Lines on the same track are on almost the same path: draw each closed stretch
        # once, or the dashes of several lines would run into each other.
        closure = []
        for n in S.S_LINES:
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
        u_tracks = [(LineString(way(e)), e["tags"]) for e in (load(osm, "subway") if names else []) if len(way(e)) >= 2]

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
    return SimpleNamespace(bb_pieces=bb_pieces, closed_part=closed_part, closure=closure, closure_at=closure_at, rails=rails, rapid_exits=rapid_exits, rapid_stops=rapid_stops, s_lines=s_lines, s_stroke=s_stroke)
