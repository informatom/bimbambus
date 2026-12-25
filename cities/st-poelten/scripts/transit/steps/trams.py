"""Steps for the trams: their routes, and drawing them."""
from itertools import combinations
from types import SimpleNamespace

import numpy as np
from shapely.geometry import LineString, Point, box
from shapely.ops import substring, unary_union

from transit import settings as S
from transit.colours import darker, lighter
from transit.osm import cut_at_city, line_order, load, load_tram, metres, track_level, way
from transit.own import own_tracks, spread_colours
from transit.trams import around_line, attach, follow, in_parts, move_beside, real_crossing, Tracks, tram_colors, tram_route, tram_stops
from transit.settings import *  # noqa: F403


def tram_routes(ctx, metro, rail_net):
    """The routes of the tram lines and the Badner Bahn: turning loops, shared track, own
    tracks on the colour poster, beside the U-Bahn and S-Bahn, and their crossings."""
    trams, names, report, px, osm, colored = ctx.trams, ctx.names, ctx.report, ctx.px, ctx.osm, ctx.colored
    lines, stops = metro.lines, metro.stops
    s_lines, rails = rail_net.s_lines, rail_net.rails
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
            for real_g, g in pieces:
                x = g.intersection(v["drawn"])
                for q in [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]:
                    key = (n, round(q.x / 30), round(q.y / 30))
                    if key in seen:
                        continue
                    seen.add(key)
                    # The levels where the real routes cross (O-Bus 7 under S3 at Aigner Straße, 2026-12-21)
                    at, vr = real_crossing(q, real_g, s_lines)
                    at, xy, flags = (at, vr["real"].coords, vr["flags"]) if at is not None else (q, v["drawn"].coords, v["flags"])
                    high = flags[int(np.argmin(np.hypot(*(np.array(xy) - [at.x, at.y]).T)))][1]
                    own = rails_of(n)
                    low = track_level(own.edges[int(own.tree.nearest(at))][2])
                    near = min(v["stops"], key=lambda s: abs(s[0] - v["real"].project(q)), default=(0, "?"))[1]
                    user = TRAM_CROSSING.get((n, m, near))
                    level = high == low and S.LEVEL_S_TOP  # a level crossing
                    if user == "S" if user else high > low or level:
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
                             f"same level ({low}), {m} above" if level else
                             f"SAME LEVEL ({low}), tram above")
                    report.append(f"  crossing: {n} and {m} near {near}: {where}")

    loops_drawn, loops_open = 0, []
    if trams:
        tracks = [(LineString(way(e)), e["tags"]) for e in (load(osm, "subway") if names else []) if len(way(e)) >= 2]
        rails = Tracks(osm)
        # The O-Bus runs on roads, routed on its own layers (Linz, 2026-12-22).
        obus_rails = Tracks(osm, S.OBUS_LAYERS) if any(n in S.OBUS_LINES for n in trams) else None

    def rails_of(n):
        return obus_rails if n in S.OBUS_LINES else rails

    def kind(n):
        return n in S.OBUS_LINES
    for n in trams:
        # Only lines of the same kind share a path: an O-Bus beside a tram goes beside it.
        before = [(piece, flags is None) for m in tram_lines if kind(m) == kind(n)
                  for piece, flags in zip(tram_lines[m], tram_flags[m])]
        cut = cut_at_city(tram_data[n], line_area(ctx, n)) if n in S.TRAM_EXIT else None
        line, branches, loops = tram_route(tram_data[n], rails_of(n), n, cut)
        others = {f"tram {m}": tram_lines[m][0][1] for m in tram_lines if kind(m) != kind(n)}
        drawn, moved = move_beside(line, {**lines, **{m: v["drawn"] for m, v in s_lines.items()}, **others},
                                   under={m: S.TRAM_CASING_W for m in others})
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
            for k, s in enumerate((names_d[0], names_d[-1])):
                if cut and cut[d][k]:  # it goes on, so that's no end
                    if d == "0":
                        tip = Point(tram_data[n]["directions"][d]["line"].coords[-k])
                        ctx.color[n] = tram_colors(n)[0]
                        rail_net.rapid_exits.append((main_piece[1].interpolate(main_piece[1].project(tip)), n, S.TRAM_EXIT[n]))
                    continue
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
    ctx.colored = colored
    return SimpleNamespace(loops_drawn=loops_drawn, loops_open=loops_open, rails=rails, rails_of=rails_of, raised=raised, raised_s=raised_s, tram_data=tram_data, tram_ends=tram_ends, tram_flags=tram_flags, tram_lines=tram_lines, tram_marks=tram_marks, tram_points=tram_points)



def line_area(ctx, n):
    """Where a line that leaves the city is drawn: the city, or on past its limits up to a place (Spec.beyond)."""
    if n not in dict(ctx.spec.beyond):
        return ctx.city
    side, lon, lat = dict(ctx.spec.beyond)[n]
    (x, y), = metres([(lon, lat)])
    x0, y0, x1, y1 = ctx.city.bounds
    return {"south": box(x0 - 5000, y, x1 + 5000, y1 + 5000),
            "east": box(x0 - 5000, y0 - 5000, x, y1 + 5000)}[side]


def draw_trams(ctx, routes, metro, rail_net, bus_net=None):
    """The tram lines (and the Badner Bahn with them), with their stops and the pieces of
    U-Bahn and S-Bahn drawn again on top where those are higher. bus_net: buses cross tram
    tunnels above them (user, 2026-12-20: 52 and 52Z east of Graz Hauptbahnhof)."""
    trams, report, colored, path, svg, px = ctx.trams, ctx.report, ctx.colored, ctx.path, ctx.svg, ctx.px
    tram_lines, tram_flags, rails, loops_drawn, loops_open, raised, raised_s, tram_points, tram_marks, tram_ends = routes.tram_lines, routes.tram_flags, routes.rails, routes.loops_drawn, routes.loops_open, routes.raised, routes.raised_s, routes.tram_points, routes.tram_marks, routes.tram_ends
    stroke = metro.stroke
    s_stroke, s_lines, closed_part = rail_net.s_stroke, rail_net.s_lines, rail_net.closed_part
    all_pieces = bb_tint = tram_tint = None  # only set for some maps
    if trams or ctx.buses:
        tram_tint, bb_tint = lighter(S.TRAM_COLOR), lighter(BB_COLOR)
        all_pieces = [piece for pieces in tram_lines.values() for piece in pieces]
        parts = {n: [in_parts(q, routes.rails_of(n), f) for q, f in zip(tram_lines[n], tram_flags[n])] for n in trams}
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

        def buses_over(tunnels):
            """The pieces of bus lines that cross tram tunnels, drawn again above them (and
            below the trams on the surface). The outline is a little shorter, as on other
            pieces drawn again, so that it leaves no seam."""
            if not tunnels:
                return []
            under = unary_union(tunnels)
            inset = 2 / S.PX_PER_M
            out_c, out_f = [], []
            for pieces in bus_net.bus_lines.values():
                for _, drawn in pieces:
                    if not drawn.intersects(under):
                        continue
                    hit = drawn.intersection(under.buffer(0.01))
                    for q in (hit.geoms if hasattr(hit, "geoms") else [hit]):
                        q = q.representative_point()
                        a, b = around_line(drawn, q, under, S.TRAM_CASING_W)
                        if b - a <= 2 * inset:
                            continue
                        out_c.append(f'<path d="{path(substring(drawn, a + inset, b - inset))}" stroke="{BUS_CASING}" '
                                     f'stroke-width="{BUS_CASING_W}" stroke-linecap="butt"/>')
                        out_f.append(f'<path d="{path(substring(drawn, a, b))}" stroke="{BUS_COLOR}" '
                                     f'stroke-width="{BUS_W}" stroke-linecap="butt"/>')
            return out_c + out_f

        # Tunnels first, so that they never cover tracks above them. In each layer,
        # all outlines come first, so that lines join up. Coloured lines go above red ones.
        svg.append('<g id="trams" fill="none" stroke-linejoin="round">')
        striped = 0
        for layer in (True, False):
            outlines, fills, colour_fills, stripes = [], [], [], []
            for n in trams:
                main_color, casing, light = ((BB_COLOR, BB_CASING, bb_tint) if n == "BB"
                                             else (*tram_colors(n), lighter(tram_colors(n)[0])))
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
            if layer and bus_net is not None and bus_net.bus_lines:
                svg += buses_over([g for n in trams for v in parts[n] for g, t in v if t])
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
                    BB_CASING if n == "BB" else darker(colored[n]) if n in colored else tram_colors(n)[1]))
            else:  # one bar across all the lines that stop here
                d = "M{:.1f},{:.1f}L{:.1f},{:.1f}".format(*px((mark[0].x, mark[0].y)), *px((mark[1].x, mark[1].y)))
                svg.append(f'<path d="{d}" stroke="#333" stroke-width="{2 * r + 1.2}" stroke-linecap="round"/>'
                           f'<path d="{d}" stroke="#fff" stroke-width="{2 * r - 1.2}" stroke-linecap="round"/>')
        svg.append("</g>")
    tunnels = bool(trams) and any(t for v in parts.values() for q in v for _, t in q)  # for the legend
    return SimpleNamespace(all_pieces=all_pieces, bb_tint=bb_tint, tram_tint=tram_tint, tunnels=tunnels)
