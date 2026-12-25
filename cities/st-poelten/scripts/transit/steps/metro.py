"""Steps for the U-Bahn: its lines, its stations (shared with the S-Bahn), their names."""
import math
import sys
from html import escape
from itertools import combinations
from types import SimpleNamespace

import numpy as np
from shapely.geometry import LineString, Point, box
from shapely.ops import substring, unary_union

from transit import settings as S
from transit.colours import darker, oklab
from transit.labels import abbreviate, place_label, split_name
from transit.metro import centreline, join_shared, stations, tunnel_runs
from transit.settings import *  # noqa: F403


def draw_metro(ctx):
    """The U-Bahn lines, with their tunnels; lines that run together side by side."""
    names, data, report, mode, osm, path, svg, color, tint = ctx.names, ctx.data, ctx.report, ctx.mode, ctx.osm, ctx.path, ctx.svg, ctx.color, ctx.tint
    # Tunnels and stations are matched to the real routes, then moved along
    # with the lines where those are shifted.
    real = {}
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
    return SimpleNamespace(lines=lines, redrawn=redrawn, shared=shared, stops=stops, stroke=stroke)



def station_places(ctx, metro, rail_net):
    """One marker per U-Bahn station name (shared with the S-Bahn and the Badner Bahn), and
    the areas names must keep clear of."""
    names, px, sbahn = ctx.names, ctx.px, ctx.sbahn
    stops, lines = metro.stops, metro.lines
    rapid_stops, s_lines, bb_pieces = rail_net.rapid_stops, rail_net.s_lines, rail_net.bb_pieces
    metro_places = None  # only set for some maps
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
            s = abbreviate(s).removeprefix(S.CITY_NAME + " ").removeprefix("Bahnhof ")
            return {v.strip() for v in (s, *s.split("/"))}

        metro_places, place_names_seen = set(places), set()
        for place in places.values():
            place["names"] = set()
        for name, q, n, end in rapid_stops:
            p = px((q.x, q.y))

            def dist(s):
                return min(math.dist(p, r) for r in places[s]["points"]) / S.PX_PER_M

            same = [s for s in places if (name_set(s) & name_set(name) or name in places[s]["names"]
                                          or S.RAPID_SAME.get(name) == s) and dist(s) < S_SAME]
            target = min(same, key=dist, default=None)
            if n == "BB":  # its stops are like tram stops: dots, which only share the name
                bb_dots.append((name, q))
                if target is None:
                    continue
            if target is None:
                target = name if name in S.FULL_NAMES else name.removeprefix(S.CITY_NAME + " ")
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
        place["big"] = (any(n in CASING for n in place["ends"]) or (not names and bool(place["ends"]))) if sbahn \
            else bool(place["ends"])  # without a U-Bahn, S-Bahn ends are large (Graz Hauptbahnhof, user 2026-12-19)
        place["r"] = r = 8.5 if place["big"] else 4.8
        pts = place["points"]
        if sbahn:  # many lines stop at the same point
            pts = place["points"] = [q for k, q in enumerate(pts) if all(math.dist(q, o) >= 3 for o in pts[:k])]
        if len(pts) > 1 and max(math.dist(p, q) for p, q in combinations(pts, 2)) < 3:
            pts = place["points"] = [tuple(np.mean(pts, axis=0))]
        if len(pts) > 2:
            ends = max(combinations(pts, 2), key=lambda pair: math.dist(*pair))
            if all(LineString(ends).distance(Point(q)) < r + 8 for q in pts):  # straight (St. Pölten Hauptbahnhof)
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
    return SimpleNamespace(bb_dots=bb_dots, bb_marks=bb_marks, merged=merged, metro_places=metro_places, places=places, route=route, taken=taken)



def metro_labels(ctx, page, station_set, rail_net):
    """Names and badges of U-Bahn and S-Bahn stations, and where lines leave the city."""
    poster, trams, rapid, sbahn, color, px, svg = ctx.poster, ctx.trams, ctx.rapid, ctx.sbahn, ctx.color, ctx.px, ctx.svg
    route, frame = page.route, page.frame
    places, bb_marks, taken, bb_dots = station_set.places, station_set.bb_marks, station_set.taken, station_set.bb_dots
    rapid_exits, closure, closure_at = rail_net.rapid_exits, rail_net.closure, rail_net.closure_at
    dots, labels, problems, close = [], [], [], []

    def free(b):
        return b.intersection(route).area + sum(b.intersection(o).area for o in taken) <= 0.01

    pinned = set() if poster else LABEL_LEFT

    def metro_text(stop):
        """U-Bahn names are in capitals on maps with trams, so that they stand out."""
        lines_ = POSTER_BREAKS[stop] if poster and stop in POSTER_BREAKS else split_name(stop)
        return [s.upper() if trams or ctx.buses else s for s in lines_]

    def badge_w(n):
        return 44 if len(n) <= 2 else 58

    def badge_boxes(b, j, ends):
        # At most BADGE_ROW badges side by side, the rest in rows below (user, 2026-12-22, Linz
        # Hauptbahnhof, S1 to S5: "make it 2 rows").
        k = BADGE_ROW or len(ends)
        rows_n, r = -(-len(ends) // k), j // k
        mine = ends[r * k:(r + 1) * k]
        w, off = badge_w(ends[j]), sum(badge_w(m) + 6 for m in mine[:j - r * k])
        # Above or below the name: one badge starts at its middle, a row of them is centred on it
        # (user, 2026-12-19: at Graz Hauptbahnhof, S3 S6 S61 S7 started "way too far to the right").
        row = sum(badge_w(m) + 6 for m in mine) - 6
        bx = b.centroid.x + (-22 if len(ends) == 1 else -row / 2) + off
        boxes = [box(bx, by, bx + w, by + 30) for by in (b.bounds[1] - 34 * (rows_n - r), b.bounds[3] + 4 + 34 * r)]
        if rows_n > 1:  # beside the name, the rows centred on it
            top = b.centroid.y - 15 - 17 * (rows_n - 1) + 34 * r
            return boxes + [box(x, top, x + w, top + 30) for x in (b.bounds[2] + 4 + off, b.bounds[0] - 4 - row + off)]
        if poster:
            top = b.centroid.y - 15
            # Left of the name, a row still reads in line order, ending 4 px before the name.
            boxes += [box(x, top, x + w, top + 30) for x in (b.bounds[2] + 4 + off, b.bounds[0] - 4 - row + off)]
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
        if poster and place["ends"] and stop not in S.BADGES_AT:  # place the name and its badges together
            more = {"left_side": stop in POSTER_LEFT_SIDE, "gaps": (*LABEL_GAPS, 24, 32),
                    "extra": lambda b: sum(min(map(badge_cost, badge_boxes(b, j, place["ends"])))
                                           for j in range(len(place["ends"])))}
        if rapid and stop in S.RAPID_LABEL_AT:
            more["only"] = S.RAPID_LABEL_AT[stop]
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
        # A station's badges stay together: the first position where all of them are free (Graz
        # Hauptbahnhof, 2026-12-19: S7, the fourth, went elsewhere, beside another station's name);
        # if none is, the one where the row covers least, never split (on the bus map, 2026-12-20).
        all_options = [badge_boxes(b, j, place["ends"]) for j in range(len(place["ends"]))]
        rows = [k for k in range(len(all_options[0])) if not any(o[k].intersects(b) for o in all_options)] \
            if len(place["ends"]) > 1 else []
        together = None
        if rows and stop in ctx.spec.badges_below:  # below the name, as the map says (Linz's bus map)
            together = 1
        elif rows:
            together = next((k for k in rows if all(free(o[k]) for o in all_options)), None)
            if together is None:
                together = min(rows, key=lambda k: sum(badge_cost(o[k]) for o in all_options))
        for j, n in enumerate(place["ends"]):
            options = all_options[j]
            if stop in S.BADGES_AT:
                cols, dx, dy = S.BADGES_AT[stop]
                x = place["marker"].bounds[0] + dx + (badge_w(n) + 6) * (j % cols)
                y = place["marker"].bounds[1] + dy + 34 * (j // cols)
                options, together = [box(x, y, x + badge_w(n), y + 30)], 0
            fallback = min(options, key=badge_cost) if poster or rapid else options[0]
            badge = options[together] if together is not None else \
                next((o for o in options if free(o) and not o.intersects(b)), fallback)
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
    if sbahn or rapid_exits:  # a tram too, on a map without S-Bahn (Gmunden, 2026-12-25)
        exits = []
        # Exits close together share one label, but only of one kind: a bus that leaves near an
        # S-Bahn line has its own, where it leaves (Graz 32 and 78, user 2026-12-20).
        for q, n, dest in rapid_exits:
            if ctx.spec.window and not frame.contains(Point(px((q.x, q.y)))):
                continue
            p, kind = Point(px((q.x, q.y))), "bus" if n in ctx.buses else "tram" if n in trams else "S"
            group = next((g for g in exits if g[2] == kind and g[0].distance(p) < 500 * S.PX_PER_M), None)
            if group is None:
                exits.append(group := (p, {}, kind))
            group[1].setdefault(dest, set()).add(n)
        exit_boxes = []
        for at, rows_, _ in exits:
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
        if closure is not None and not closure.is_empty:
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
    return SimpleNamespace(close=close, problems=problems, taken=taken)
