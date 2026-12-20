"""Step for the names and line numbers of trams and buses."""
import math
from html import escape
from types import SimpleNamespace

import numpy as np
import shapely.affinity
from shapely.geometry import LineString, Point, box
from shapely.ops import substring, unary_union

from transit import settings as S
from transit.colours import oklab
from transit.geometry import heading, overlap_sum, turn
from transit.labels import font, place_label, place_together, split_name
from transit.osm import bus_order, line_order, metres
from transit.trams import crossing_stops
from transit.settings import *  # noqa: F403


def tram_names(ctx, station_set, metro_names, routes, bus_net, page, tram_drawn, metro, rail_net):
    """Tram and bus names, their line numbers at ends and along the lines (hints)."""
    trams, px, report, spec, poster, colored, buses, svg = ctx.trams, ctx.px, ctx.report, ctx.spec, ctx.poster, ctx.colored, ctx.buses, ctx.svg
    places = station_set.places
    taken, problems = metro_names.taken, metro_names.problems
    tram_marks, tram_points, tram_lines, tram_data, tram_ends = routes.tram_marks, routes.tram_points, routes.tram_lines, routes.tram_data, routes.tram_ends
    bus_points, bus_end_at, bus_lines, bus_data = bus_net.bus_points, bus_net.bus_end_at, bus_net.bus_lines, bus_net.bus_data
    route, frame, legend_box, name_boxes = page.route, page.frame, page.legend_box, page.name_boxes
    all_pieces = tram_drawn.all_pieces
    lines = metro.lines
    s_lines, bb_pieces = rail_net.s_lines, rail_net.bb_pieces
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

            out, placed_n, no_room, n_junctions, on_other = [], 0, [], 0, []
            for fill, order, width, lines_, data_ in (
                    (S.TRAM_COLOR, line_order, S.TRAM_CASING_W, {n: tram_lines[n] for n in trams if n != "BB"}, tram_data),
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
                    pi, gi = tree.query(shapely.line_interpolate_point(part, steps), predicate="dwithin", distance=S.HINT_TOGETHER)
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

                def shared_end(q, on):
                    """Lines that end here leave on several tracks (user, 2026-12-20: "lines from Schottentor
                    take either of several tracks"): where a stretch starts, others that end here aren't on it."""
                    if not S.HINT_SHARED_ENDS:
                        return False
                    ending = {m for m in lines_ if ends[m].distance(q) <= end_px}
                    return bool(ending & set(on)) and bool(ending - set(on))

                todo = []
                for n, part, runs in walks:
                    for on, a, b in runs:
                        if on[0] != n:  # each stretch once, by the first of its lines
                            continue
                        edge = substring(part, a, min(b + 2, part.length))
                        first, last = (at_junction(Point(edge.coords[k])) or shared_end(Point(edge.coords[k]), on)
                                       for k in (0, -1))
                        L = edge.length
                        if first and last and L <= 2 * near_px:
                            todo.append((on, edge, 0, L, L / 2, None))  # once, in the middle
                        else:
                            # Close to each end; if that's too curved, further along: up to the middle,
                            # or anywhere if the other end isn't a junction.
                            if first:
                                todo.append((on, edge, 0, min(L, near_px), min(L / 2, 40), (0, L / 2 if last else L)))
                            if last:
                                todo.append((on, edge, max(0, L - near_px), L, max(L / 2, L - 40), (L / 2 if first else 0, L)))
                for on, edge, lo, hi, target, wider in sorted(todo, key=lambda v: v[3] - v[2]):  # short ones have less choice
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
                    for lo_, hi_ in [(lo, hi)] + ([wider] if wider and wider != (lo, hi) else []):
                        if best is not None:
                            break
                        for pos in np.arange(lo_ + w / 2 + 4, hi_ - w / 2 - 4, 3):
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
                                if shapely.distance(LineString([p0, p1]), shapely.points(substring(edge, m0, m1).coords)).max() > HINT_BEND:
                                    break
                                angle = (math.degrees(math.atan2(p1.y - p0.y, p1.x - p0.x)) + (0 if along else 180) + 180) % 360 - 180
                                if abs(angle) > 100:  # upside down
                                    break
                                laid.append((t, edge.interpolate((m0 + m1) / 2), angle, size_))
                            else:  # any curve is fine, only not upside down (user, 2026-12-16)
                                shape = unary_union([shapely.affinity.rotate(
                                    box(c.x - size_ / 2 - 1, c.y - hint_h / 2, c.x + size_ / 2 + 1, c.y + hint_h / 2), angle, origin=c)
                                    for _, c, angle, size_ in laid])
                                near_numbers = {id(o): o for cell in cells(shape) for o in grid.get(cell, ())}  # each once
                                on_numbers = sum(shape.intersection(o).area for o in near_numbers.values())
                                if on_numbers > HINT_ON_NUMBERS:  # not much on other numbers: rather none (user: don't force them in)
                                    continue
                                # Names placed before (stations, their badges): like numbers, touched a
                                # little at most (Graz bus map, 2026-12-20: "1 6 16" through HAUPTBAHNHOF).
                                on_names = sum(shape.intersection(taken[k]).area for k in fixed_tree.query(shape))
                                if S.HINT_ON_NAMES and on_names > HINT_ON_NUMBERS:  # Graz only
                                    continue
                                cost = sum(shape.intersection(pieces_[k]).area for k in piece_tree.query(shape)
                                           if piece_line[k] not in on)
                                cost += 10 * on_names
                                cost += 10 * on_numbers
                                cost += 0.01 * abs(pos - target)
                                if best is None or cost < best[0]:
                                    best = (cost, laid, shape, on_numbers)
                    if best is None:
                        no_room.append((label_, "curved", edge.length, hi - lo, edge.interpolate((lo + hi) / 2)))
                        continue
                    cost, laid, shape, on_numbers = best
                    if on_numbers > 0:
                        on_other.append(f"{label_} ({on_numbers:.0f} px²)")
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
                          f"({sum(v[1] == 'curved' for v in no_room)} too curved or on other numbers, the others too short; "
                          f"listed below)")
            report.append(f"line numbers on other numbers: {sorted(on_other, key=lambda v: -float(v.split('(')[-1].split()[0])) or 'none'}")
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

        def add_numbers(stop, label, numbers, fill=S.TRAM_COLOR, gaps=(3,), left=None, beside=None):
            """Place one label with all line numbers beside a name, in one to three rows.
            gaps: px from the name or dot, tried in this order (further only if better).
            beside: the box of another label of numbers at this name (a tram end's, for the buses
            ending there): right or left of it, as one group, are tried first.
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
                if beside is not None:
                    bx0, by0, bx1, by1 = beside.bounds
                    spots = ((bx1 + 4, by0), (bx1 + 4, by1 - h), (bx0 - 4 - w, by0), (bx0 - 4 - w, by1 - h)) + spots
                if left:  # nearest to the dot first, all of the label left of it
                    q = tram_point(stop)
                    r_ = NUMBERS_LEFT_R * S.PX_PER_M
                    spots = sorted(((q.x - gap - w - dx, q.y - h / 2 + dy) for dx in np.arange(0, r_, 2)
                                    for dy in np.arange(-r_, r_, 2) if left != "above" or q.y - h / 2 + dy + h <= q.y),
                                   key=lambda v: box(v[0], v[1], v[0] + w, v[1] + h).distance(q))
                near = q.buffer(r_ + 2 * w + h) if left else None
                routes_ = all_routes.intersection(near) if left else all_routes
                taken_ = np.asarray([o for o in taken if o.intersects(near)] if left else taken, dtype=object)
                taken_bounds = shapely.bounds(taken_).reshape(-1, 4)
                for x, y in spots:
                    b = box(x, y, x + w, y + h)
                    cost = (b.intersection(routes_).area + 3 * overlap_sum(b, taken_, taken_bounds)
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
                                   f'fill="{S.TRAM_COLOR}" stroke="none"/>')
                for r_, row in enumerate(split):
                    widths = [f.getlength(n) / 10 + 8 for n in row]
                    cx = x + (w - sum(widths)) / 2
                    for n, cw in zip(row, widths):
                        c = colored.get(n, S.TRAM_COLOR)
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
        end_labels, end_badge = {}, {}
        for s, station in at_metro.items():
            if not station:
                end_labels[s] = add_name(s, True)
                add_all_numbers(s, end_labels[s], tram_ends[s])
                end_badge[s] = taken[-1]
        # Bus ends: the line numbers go beside the end's own dot (user: as on the Stuttgart map,
        # each badge where its line ends); lines that end at the same dot share one. The name only
        # if no U-Bahn station, tram end or other bus end nearby shows it already. Ends right at a
        # U-Bahn station share one label beside its name instead (user: at hubs, badges at every
        # dot crowd the station).
        # On a map without U-Bahn, tram ends with a name of their own are the hubs too (Graz:
        # Jakominiplatz had four bus badges round its dot).
        at_dot, hubs, tram_hubs, rest = {}, {}, {}, []
        for (n, s), q in bus_end_at.items():
            at_dot.setdefault((s, round(q.x, 1), round(q.y, 1)), [s, Point(px((q.x, q.y))), set()])[2].add(n)
        for s, q, ns in sorted(at_dot.values(), key=lambda v: (v[0], v[1].x, v[1].y)):
            station = metro_station(s, q)
            tram_end = None if metro.lines else next(
                (e for e in end_labels if name_parts(e) & name_parts(s)
                 and tram_point(e).distance(q) < BUS_HUB * S.PX_PER_M), None)
            if station and places[station]["marker"].distance(q) < BUS_HUB * S.PX_PER_M:
                hubs.setdefault(station, [0, set()])[1].update(ns)
                hubs[station][0] += 1
            elif tram_end:
                tram_hubs.setdefault(tram_end, [0, set()])[1].update(ns)
                tram_hubs[tram_end][0] += 1
            else:
                rest.append((s, q, ns, station))
        for station, (_, ns) in sorted(hubs.items()):
            add_numbers(station, places[station]["label"][-1], sorted(ns, key=bus_order), BUS_COLOR)
        for e, (_, ns) in sorted(tram_hubs.items()):
            add_numbers(e, end_labels[e], sorted(ns, key=bus_order), BUS_COLOR, beside=end_badge[e])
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
                          f"(one label beside the name), "
                          + (f"{sum(v[0] for v in tram_hubs.values())} at {len(tram_hubs)} tram ends with a name "
                             f"({', '.join(tram_hubs)}; the same), " if tram_hubs else "")
                          + f"{kinds['U']} near a U-Bahn name, {kinds['T']} at tram ends, "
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
            every_dot = all_dots + bus_dots
            dot_tree = shapely.STRtree([q for _, q in every_dot])
            for (_, c), (s, *_, b, _) in zip(items, placed):  # in the same order; names can repeat
                own = min(b.distance(q) for q in c)
                # Only stops about as close as its own can count (the index finds them, then exactly).
                near_ = dot_tree.query(b, predicate="dwithin", distance=own + 2)
                other = min(((b.distance(q), n) for n, q in (every_dot[i] for i in sorted(near_)) if n != s),
                            default=(math.inf, ""))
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
    return SimpleNamespace(name_boxes=name_boxes, taken=taken)
