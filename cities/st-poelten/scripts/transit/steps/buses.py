"""Step for the bus lines."""
from types import SimpleNamespace

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import substring, unary_union

from transit import settings as S
from transit.osm import cut_at_city, load, load_tram, metres, way, Ways
from transit.trams import around_line, attach, bus_s_top, follow, move_beside, second_route, tram_route, tram_stops
from transit.settings import *  # noqa: F403


def same_street(lines, order, step=5, near=2.5, short=25):
    """Where bus lines share a path. lines: {line: [drawn pieces]}; order: the lines, as their colours take turns.
    Returns (piece, lines on it) for every stretch with two or more lines, once, on the first line's path.
    Stretches shorter than short (m) are crossings and count as the one before."""
    whole, out = {n: unary_union(pieces) for n, pieces in lines.items()}, []
    for n in order:
        for g in lines[n]:
            k = max(round(g.length / step), 1)
            points = shapely.line_interpolate_point(g, (np.arange(k) + 0.5) / k, normalized=True)
            close = {m: shapely.distance(points, whole[m]) < near for m in order}
            runs = []
            for i in range(k):
                on = tuple(m for m in order if m == n or close[m][i])
                if runs and runs[-1][0] == on:
                    runs[-1][2] = (i + 1) / k * g.length
                else:
                    runs.append([on, i / k * g.length, (i + 1) / k * g.length])
            merged = []
            for on, a, b in runs:
                if merged and (b - a < short or merged[-1][0] == on):
                    merged[-1][2] = b
                else:
                    merged.append([on, a, b])
            out += [(substring(g, a, b), on) for on, a, b in merged if len(on) > 1 and on[0] == n]
    return out


def draw_buses(ctx, metro, rail_net, routes):
    """The bus lines, above the U-Bahn and S-Bahn and below the trams, with their stops."""
    buses, osm, trams, color, city, names, report, svg, path, px = ctx.buses, ctx.osm, ctx.trams, ctx.color, ctx.city, ctx.names, ctx.report, ctx.svg, ctx.path, ctx.px
    lines = metro.lines
    s_lines, rapid_exits = rail_net.s_lines, rail_net.rapid_exits
    tram_lines, raised, raised_s = routes.tram_lines, routes.raised, routes.raised_s
    # Buses: above the U-Bahn and S-Bahn, unless those are on a bridge, and below the
    # trams. Like trams, but without turning loops. Lines on the same street share one path.
    bus_lines, bus_points, bus_ends, bus_at, bus_data, bus_end_at = {}, [], {}, {}, {}, {}
    if buses:
        u_tracks = [(LineString(way(e)), e["tags"]) for e in (load(osm, "subway") if names else []) if len(way(e)) >= 2]
        below, under = {**lines, **{m: v["drawn"] for m, v in s_lines.items()}}, {}
        for m in trams:
            for k, (_, g) in enumerate(tram_lines[m]):
                below[f"{m}/{k}"], under[f"{m}/{k}"] = g, S.TRAM_CASING_W
        earlier, bus_moved, bus_x = [], {}, {"U-Bahn bridge": [], "S-Bahn on top": [], "bus on top": [],
                                             "decided by the user": [], "unclear, bus on top": []}
        rail_ways, road_ways = Ways(osm, "rail"), Ways(osm, "roads")
        # Buses from OSM (Graz) bring their own ways, with bridges, tunnels and level crossings.
        bus_ways = Ways(osm, "bus_routes") if (osm / "bus_routes.json").exists() else None
        bus_seen = set()  # each crossing once; lines on one path come in the order of S_LINES, the Stammstrecke first
        far_out = []
        for n in buses:
            data_n = bus_data[n] = load_tram(n, S.BUS_DIR)
            color[n] = data_n["color"] if BUS_OWN_COLORS else BUS_COLOR
            if n in S.BUS_EXIT:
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
            for b, free in second_route(data_n, pieces):
                real_b, drawn_b = follow((b, b), [(q, TRAM_APART) for q in earlier + pieces])
                for k in (0, -1):  # each end joins the piece that it meets, which can be a branch
                    if not free[k]:
                        meets = min(pieces, key=lambda p: p[0].distance(Point(b.coords[k])))[1]
                        drawn_b = attach(drawn_b, meets, free=(k != 0, k != -1))
                pieces.append((real_b, drawn_b))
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
                        rapid_exits.append((main.interpolate(main.project(tip)), n,
                                            S.BUS_EXIT[n] if isinstance(S.BUS_EXIT[n], str) else S.BUS_EXIT[n][k]))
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
                        top, why = bus_s_top(qr, vr["real"], real_g, high, rail_ways, road_ways, bus_ways)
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
        fills = [color[n] for n, pieces in bus_lines.items() for _ in pieces]
        svg += [f'<path d="{d}" stroke="{BUS_CASING}" stroke-width="{BUS_CASING_W}"/>' for d in bus_paths]
        svg += [f'<path d="{d}" stroke="{c}" stroke-width="{BUS_W}"/>' for d, c in zip(bus_paths, fills)]
        if BUS_OWN_COLORS:  # on a shared street, all its lines' colours take turns
            shared = same_street({n: [g for _, g in v] for n, v in bus_lines.items()}, list(bus_lines))
            for g, on in shared:
                count = len(on) * max(1, round(g.length * S.PX_PER_M / BUS_DASH / len(on)))
                for j in range(count):
                    svg.append(f'<path d="{path(substring(g, j / count, (j + 1) / count, normalized=True))}" stroke="{color[on[j % len(on)]]}" '
                               f'stroke-width="{BUS_W}" stroke-linecap="butt"/>')
            most = max((len(on) for _, on in shared), default=0)
            report.append(f"  shared streets: {sum(g.length for g, _ in shared):.0f} m in stripes, up to {most} lines")
        svg.append(f'</g><g id="bus-stops" fill="#fff" stroke="{BUS_CASING}" stroke-width="1">')
        end_dots = {(q.x, q.y) for q in bus_end_at.values()}  # only where a line really ends, not every stop of that name
        svg += ['<circle cx="{:.1f}" cy="{:.1f}" r="{}"/>'.format(*px((q.x, q.y)), BUS_END_R if (q.x, q.y) in end_dots else BUS_STOP_R)
                for s, q, _ in bus_points]
        svg.append("</g>")
    ctx.bus_data = bus_data  # for the legend
    return SimpleNamespace(bus_data=bus_data, bus_end_at=bus_end_at, bus_lines=bus_lines, bus_points=bus_points)
