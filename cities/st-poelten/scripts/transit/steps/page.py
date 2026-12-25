"""Steps for the legend and the cropped page."""
import math
from types import SimpleNamespace

import shapely
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

from transit import settings as S
from transit.colours import darker, lighter
from transit.labels import font
from transit.osm import drawn_rails, line_order, load, way
from transit.page import crop_page, full_legend, legend_top, inset_places, window_box
from transit.settings import *  # noqa: F403


def legend_rows(ctx, metro, tram_drawn, rail_net):
    """The legend: its rows and title, and its size (the page is cropped around it)."""
    names, rapid, trams, sbahn, buses, color, colored, tint, spec = ctx.names, ctx.rapid, ctx.trams, ctx.sbahn, ctx.buses, ctx.color, ctx.colored, ctx.tint, ctx.spec
    stops = metro.stops
    tram_tint, bb_tint = tram_drawn.tram_tint, tram_drawn.bb_tint
    legend_svg = None  # only set for some maps
    listed = sorted(names)  # names itself is in drawing order
    # The legend, here because the page is cropped around it and names keep clear of it.
    title = "S-Bahn" if not names else f"U-Bahn-Linie {names[0]}" if len(names) == 1 else \
        "U-Bahn-Linien " + ", ".join(listed[:-1]) + " und " + listed[-1]
    if rapid:
        title = "U-Bahn, S-Bahn und Badner Bahn"
    if trams:
        title = "U-Bahn, Straßenbahn und Badner Bahn" if "BB" in trams else "U-Bahn und Straßenbahn"
    if trams and sbahn:
        title = "U-Bahn, S-Bahn, Straßenbahn und Badner Bahn"
    if trams and sbahn and buses:
        title = "U-Bahn, S-Bahn, Straßenbahn, Bus und Badner Bahn"
    if not names:  # no U-Bahn (Graz): what the map has
        obus_ = set(trams) & set(S.OBUS_LINES)
        kinds = (["S-Bahn"] * sbahn + [S.TRAM_WORD] * bool(set(trams) - obus_) + [S.OBUS_WORD] * bool(obus_)
                 + ["Bus"] * bool(buses) + ["Badner Bahn"] * ("BB" in trams))
        title = " und ".join([", ".join(kinds[:-1]), kinds[-1]]) if len(kinds) > 1 else kinds[0]
    title = S.MAP_TITLE or title
    title_size = min(36, 36 * 560 / (font(36, False).getlength(title) / 10))
    rows = [([color[n]], [CASING[n]], f"{n}  {stops[n][0][1]} – {stops[n][-1][1]}") for n in listed]
    if trams:
        red_lines = sorted(set(trams) - {"BB"} - set(colored) - set(S.OBUS_LINES), key=line_order)
        few = " " + ", ".join(red_lines) if len(red_lines) <= 8 else f" ({len(red_lines)} Linien)"
        if red_lines:
            rows.append(([S.TRAM_COLOR], [S.TRAM_CASING], "Straßenbahn" + few))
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
                 + ([S.TRAM_CASING] if trams else []) + ([BB_CASING] if "BB" in trams else [])
                 + ([BB_CASING] if rapid else []), "im Tunnel"))
    legend_w, legend_h = 640, 230 + 50 * (len(rows) + sbahn)  # the last row is the closure
    s_rows, exit_, s_tunnel, shared = (), None, True, None
    if sbahn and not names:  # no U-Bahn (Graz): each S-Bahn line in its colour, from where to where
        s_lines = rail_net.s_lines
        s_rows = []
        for n in S.S_LINES:
            ends = [s_lines[n]["stops"][k][1] for k in (0, -1)]
            ends = [x if x else e for x, e in zip(s_lines[n]["exits"], ends)]
            if ends[1].startswith(S.CITY_NAME + " "):  # the city's station first, named as on the map
                ends = ends[::-1]
            ends[0] = ends[0].removeprefix(S.CITY_NAME + " ")
            s_rows.append((S.S_COLOR[n], f"{n}  {ends[0]} – {ends[1]}"))
        exit_ = min(((n, x, S.S_COLOR[n]) for n in S.S_LINES for x in s_lines[n]["exits"] if x),
                    key=lambda e: len(e[1]))  # the shortest fits
        # The stripes in the legend: exit_'s line and one that really is on its path (Salzburg: S3 and S2).
        mine = s_lines[exit_[0]]
        # The one that's on it the longest: S6 with S4, not S3 on the last 650 m (Innsbruck).
        on_it = {v["color"]: mine["drawn"].intersection(v["drawn"].buffer(2.5)).length
                 for v in s_lines.values() if v["color"] != mine["color"]}
        shared = max(on_it, key=on_it.get) if on_it and max(on_it.values()) > 100 else None
        s_tunnel = any(v["tunnels"] for v in s_lines.values())
    if trams and not names and not sbahn and S.TRAM_EXIT:  # no S-Bahn (Gmunden): the tram that leaves the city
        exit_ = (*min(S.TRAM_EXIT.items()), S.TRAM_COLOR)
    if spec.full_legend:  # each map with only what it shows (user, 2026-12-15)
        legend_svg, legend_w, legend_h = full_legend(
            title, [(n, color[n], CASING[n], f"{n}  {stops[n][0][1]} – {stops[n][-1][1]}") for n in listed],
            [*S.LEGEND_STAND, S.LEGEND_MADE], sbahn=sbahn, rapid=rapid, trams=len(red_lines) if trams else 0,
            obus=len(set(trams) & set(S.OBUS_LINES)),
            colored=groups_ if trams and colored else (), buses=len(buses), hints=spec.hints, caps=bool(trams or buses),
            short="g. = gasse, pl. = platz,\nbf. = bahnhof, str. = straße" if S.SHORT_PLATZ else "g. = gasse, str. = straße",
            bus_rows=[(ctx.color[n], n, f"{n}  {ends[0]} – {ends[1]}") for n in buses for ends in [
                [d["stops"][k]["name"].replace("straße", "str.").replace("Straße", "Str.") for k in (0, -1)]
                for d in [ctx.bus_data[n]["directions"]["0"]]]] if BUS_OWN_COLORS else (),
            s_rows=s_rows, exit_=exit_, tunnel=s_tunnel, shared=shared, tram_tunnel=tram_drawn.tunnels)
        legend_h -= 50  # like the old panel's height, which starts at 50
    return SimpleNamespace(legend_h=legend_h, legend_svg=legend_svg, legend_w=legend_w, listed=listed, rows=rows, title=title, title_size=title_size)



def crop(ctx, station_set, routes, bus_net, legend, tram_drawn, insets=()):
    """The page cropped to the lines and stops (crop_page), and the frame names stay in."""
    px, spec, frame_scale, page_mm, report, width, height, sbahn, poster, trams, buses = ctx.px, ctx.spec, ctx.frame_scale, ctx.page_mm, ctx.report, ctx.width, ctx.height, ctx.sbahn, ctx.poster, ctx.trams, ctx.buses
    route, places, bb_marks, metro_places, merged, bb_dots = station_set.route, station_set.places, station_set.bb_marks, station_set.metro_places, station_set.merged, station_set.bb_dots
    tram_lines, tram_points = routes.tram_lines, routes.tram_points
    bus_lines, bus_points = bus_net.bus_lines, bus_net.bus_points
    legend_w, legend_h = legend.legend_w, legend.legend_h
    all_pieces = tram_drawn.all_pieces
    # The page, cropped to the lines and stops instead of the city (user, 2026-12-16: printed,
    # the text was too small), so that everything is larger on the same paper. The legend
    # (top left) and the scale bar (bottom right) need a corner clear of lines and stops: the
    # page grows to the left and up, or to the right and down, as little as it can for them.
    ox, oy, name_boxes = 0, 0, []
    # A line that runs on past the city limits (Spec.beyond) doesn't make the page larger: only its part in the city counts.
    beyond = dict(spec.beyond)
    inside = [part for n in tram_lines if n in beyond for _, g in tram_lines[n]
              for part in shapely.get_parts(g.intersection(ctx.city)) if part.geom_type == "LineString"]
    reach = ([route] + [LineString([px(q) for q in g.coords]) for g in inside + [
        g for n, pieces in list(tram_lines.items()) + list(bus_lines.items()) if n not in beyond for _, g in pieces]]
             + [v["marker"] for v in places.values()] + bb_marks
             + [Point(px((q.x, q.y))) for _, q, n in tram_points + bus_points if n not in beyond or ctx.city.contains(q)])
    if spec.window:  # only this part, and only the stations and ends in it are named
        shown = window_box(spec.window, S.PX_PER_M)
        (ox, _), (_, oy) = px(shown.bounds[:2]), px(shown.bounds[2:])
        ctx.width, ctx.height = width, height = spec.window[2:4]
        frame = box(ox, oy, ox + width, oy + height)
        for s in [s for s, v in places.items() if not v["marker"].within(frame)]:
            del places[s]
        for s in [s for s in routes.tram_ends
                  if not any(frame.contains(Point(px((q.x, q.y)))) for t, q, _ in tram_points if t == s)]:
            del routes.tram_ends[s]
        route = unary_union([route] + [LineString([px(q) for q in g.coords]).buffer(S.TRAM_CASING_W / 2 + 1)
                                       for _, g in all_pieces]).intersection(frame)
        return SimpleNamespace(frame=frame, legend_box=Point(ox, oy), legend_x=ox, legend_y=oy, name_boxes=[], ox=ox, oy=oy,
                               reach=reach, route=route, panels=[], shown=[])
    reach = [g for g in reach if not g.is_empty]  # no stations without U-Bahn and S-Bahn (Gmunden)
    if spec.crop:
        ox, oy, width, height = crop_page(reach, frame_scale, page_mm, legend_w, legend_h, 200 * S.SCALE_KM * S.PX_PER_M,
                                          report, width, height, spec.legend_scale, spec.paper_down, spec.legend_low,
                                          (px((0, ctx.city.bounds[1]))[1] + px((0, ctx.city.bounds[3]))[1]) / 2)
    lf = frame_scale * spec.legend_scale
    if spec.page_right:  # the page's spare width on the right, not on the left, as far as the legend is clear of the lines
        # not so far that it cuts off the city's western end
        left = min(min(g.bounds[0] for g in reach) - MARGIN, px((ctx.city.bounds[0], 0))[0] - MARGIN / 2)
        near = shapely.STRtree(reach)

        def clear(x):
            lx = x + width - (legend_w + 100) * lf if spec.legend_right else x
            panel = box(lx + 50 * lf, oy + 50 * lf, lx + (50 + legend_w) * lf, oy + (50 + legend_h) * lf)
            bar = x + width
            scale = box(bar - 75 * frame_scale - 1000 * S.SCALE_KM * S.PX_PER_M, oy + height - 110 * frame_scale,
                        bar - 45 * frame_scale, oy + height - 55 * frame_scale)
            return not any(len(near.query(b, predicate="dwithin", distance=12)) for b in (panel, scale))
        start = ox
        while ox + 10 <= left and clear(ox + 10):
            ox += 10
        report.append(f"page: moved {ox - start:.0f} px to the right; its right edge is {ox + width - px((ctx.city.bounds[2], 0))[0]:.0f} px "
                      f"from the city's eastern end, at x = {ctx.city.bounds[2] + (ox + width - px((ctx.city.bounds[2], 0))[0]) / S.PX_PER_M:.0f} m")
    legend_y = legend_top(oy + height, frame_scale, lf, legend_h) + spec.legend_drop * frame_scale if spec.legend_low else oy
    legend_x = ox + width - (legend_w + 100) * lf if spec.legend_right else ox
    legend_box = box(legend_x, legend_y + (30 * lf if spec.legend_low else 0), legend_x + (legend_w + (100 if spec.legend_right else 80)) * lf, legend_y + (legend_h + 70) * lf)
    frame = box(ox, oy, ox + width, oy + height)
    if spec.crop:  # names keep clear of the legend too
        frame = frame.difference(legend_box)
    # The cut-outs: their panels above the legend, and the parts they show (px on this map)
    white = box(legend_x + 50 * lf, legend_y + 50 * lf, legend_x + (50 + legend_w) * lf, legend_y + (50 + legend_h) * lf)
    panels = inset_places([s.window for s in insets], white)
    shown = []
    for s in insets:
        x0, y0, x1, y1 = window_box(s.window, S.PX_PER_M * s.window[4]).bounds
        shown.append(box(*px((x0, y1)), *px((x1, y0))))
    for panel in panels:
        frame = frame.difference(panel)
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
    rails = [LineString([px(q) for q in g.coords]).buffer(S.RAIL_W / 2 + 1) for g in drawn_rails(ctx.osm)]
    route = unary_union([route] + rails)  # names keep clear of the railway too (Gmunden)
    ctx.height = height
    ctx.width = width
    return SimpleNamespace(frame=frame, legend_box=legend_box, legend_x=legend_x, legend_y=legend_y, name_boxes=name_boxes, ox=ox, oy=oy, reach=reach, route=route, panels=panels, shown=shown)
