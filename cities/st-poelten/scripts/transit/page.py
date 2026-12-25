"""The page around the map: district numbers, the crop and the legend."""
import math
import re
from html import escape

import numpy as np
import shapely
from shapely.geometry import box

from transit.geometry import heading, short_pieces
from transit.metro import stations
from transit.colours import ink_on, oklab, lighter, darker, on_white
from transit.labels import font
from transit.settings import *  # noqa: F403
from transit import settings as S


def roman(n):
    out = ""
    for value, letters in ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= value:
            out, n = out + letters, n - value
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
            # Only boxes that fit, and only as far as could still lower their score.
            inside = np.flatnonzero(score > -np.inf)
            if not len(inside):
                break
            (k, _), dist = tree.query_nearest(boxes[inside], max_distance=score[inside].max() + clear + 1,
                                              return_distance=True)
            near = np.full(len(boxes), np.inf)
            np.minimum.at(near, inside[k], dist)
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


def window_box(window, px_per_m):
    """What a map with a window shows, in metres. px_per_m: that map's own scale."""
    lon, lat, w, h, _ = window
    x, y = TO_M.transform(lon, lat)
    return box(x - w / 2 / px_per_m, y - h / 2 / px_per_m, x + w / 2 / px_per_m, y + h / 2 / px_per_m)


INSET_PAD, INSET_HEAD, INSET_GAP = 20, 76, 30  # px: white around the picture, its title, between the panels and the legend


def inset_places(windows, legend_box):
    """The insets' white panels (px): above the legend, side by side from its left edge, INSET_GAP apart."""
    x0, y1, out = legend_box.bounds[0], legend_box.bounds[1] - INSET_GAP, []
    for _, _, w, h, _ in windows:
        out.append(box(x0, y1 - h - INSET_PAD - INSET_HEAD, x0 + w + 2 * INSET_PAD, y1))
        x0 += w + 2 * INSET_PAD + INSET_GAP
    return out


def inset_panel(key, inset, title, factor, panel, shown):
    """An enlarged part of the map (inset: that map's SVG) in a white panel like the legend's, with its
    title and a small scale bar. key: for its ids. shown: the same part on the big map (px).
    Returns two SVG elements: the outline of that part, to go below the lines, and the panel."""
    vx, vy, w, h = (float(v) for v in re.search(r'viewBox="([^"]*)"', inset).group(1).split())
    inner = inset[inset.index(">") + 1:inset.rindex("</svg>")]
    inner = re.sub(r' id="([^"]*)"', rf' id="inset-{key}-\1"', inner)
    x0, y0, x1, y1 = panel.bounds
    x, y = x0 + INSET_PAD, y0 + INSET_HEAD
    a, b, c, d = shown.bounds
    mark = (f'<rect id="inset-{key}-place" x="{a:.1f}" y="{b:.1f}" width="{c - a:.1f}" height="{d - b:.1f}" rx="6" '
            'fill="none" stroke="#777" stroke-width="2.5" stroke-dasharray="10 6"/>')
    km = 1000 * S.PX_PER_M * factor
    metres = 500 if km / 2 < w / 2.5 else 200 if km / 5 < w / 2.5 else 100
    bar_w = km * metres / 1000
    bar = x + w - bar_w
    times = f"{factor:g}-fach".replace(".", ",")
    if w > 1000:  # user, 2026-12-21; on the O-Bus map's smaller panels it would run into the scale bar
        times += " vergrößert"
    return mark, (
        f'<g id="inset-{key}"><rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="24" fill="#fff"/>'
        f'<text x="{x + 20:.1f}" y="{y - 23:.1f}" font-size="40" font-weight="700">{escape(title)}'
        f'<tspan dx="16" font-size="26" font-weight="400">{times}</tspan></text>'
        f'<rect x="{bar:.1f}" y="{y - 30:.1f}" width="{bar_w:.1f}" height="10" fill="#000"/>'
        f'<text x="{bar + bar_w / 2:.1f}" y="{y - 40:.1f}" font-size="22" font-weight="700" text-anchor="middle">{metres} m</text>'
        f'<clipPath id="inset-{key}-clip"><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="10"/></clipPath>'
        f'<g clip-path="url(#inset-{key}-clip)"><g transform="translate({x - vx:.1f},{y - vy:.1f})">{inner}</g></g></g>')


def legend_top(bottom, fs, lf, legend_h):
    """Where the legend starts (y of its units' zero) if its panel ends above the scale bar and the
    credits at the bottom of the page (y of the page's lower edge)."""
    return bottom - 125 * fs - (50 + legend_h) * lf


def crop_page(reach, fs, page_mm, legend_w, legend_h, km, report, old_w, old_h, ls=1, down=False, low=False, middle=None):
    """The page around the lines and stops (reach, in px), with MARGIN for names at the edge and a
    strip below for the credits. The legend panel (legend units, enlarged by fs, from 50 to 50 + its
    size) needs a clear top left corner and the scale bar a clear bottom right one: the page grows
    to the left and up, and to the right and down, as little as it can for them. On a poster, the
    page then grows to the paper's shape on the legend's side. ls: the legend's own scale, on top of fs.
    down: a taller page grows up only as far as the legend needs, and the rest down, where the city
    goes on (Graz with buses, user 2026-12-20: "push Graz upwards, it is cut at the bottom anyway"),
    if the scale bar is clear there too. middle: with down, the page grows up and down so that this y
    (px, the middle of the city's height) is in the middle of the page, as far as it can without
    losing what's already on it (Linz, user 2026-12-22: "can you center it vertically?"; down alone
    left a quarter of the A0 page empty below and cut off the north).
    low: the legend at the bottom left, above the scale bar and the credits (Salzburg's S-Bahn, user
    2026-12-21): the page grows to the left and down for it.
    Returns x, y, width, height in px."""
    # km: px of a fifth of the scale bar (S.SCALE_KM)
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
    bar_x = x1

    def bar_free(by):
        return free(box(bar_x - 75 * fs - 5 * km, by - 110 * fs, bar_x - 45 * fs, by - 55 * fs))

    best = None
    lf = fs * ls
    for dx in np.arange(0, (legend_w + 100) * lf, step):  # the legend, at the top left
        for dy in np.arange(0, (legend_h + 100) * lf, step):
            ax, ay, by = (x0 - dx, y0, y1 + dy) if low else (x0 - dx, y0 - dy, y1)
            if low and not bar_free(by):
                continue
            w, h = x1 - ax, by - ay
            if page_mm:  # the paper's shape
                if w / h < page_mm[0] / page_mm[1]:
                    ax -= h * page_mm[0] / page_mm[1] - w
                elif (down or low) and bar_free(by + w * page_mm[1] / page_mm[0] - h - (
                        up := 0 if low or middle is None else
                        min(w * page_mm[1] / page_mm[0] - h, max(0, ay - middle + w * page_mm[1] / page_mm[0] / 2)))):
                    by += w * page_mm[1] / page_mm[0] - h - up
                    ay -= up
                else:
                    ay -= w * page_mm[1] / page_mm[0] - h
            w, h = x1 - ax, by - ay
            if best is not None and size(w, h) >= best[0]:
                break  # the page only grows from here on
            ly = legend_top(by, fs, lf, legend_h) if low else ay
            if free(box(ax + 50 * lf, ly + 50 * lf, ax + (50 + legend_w) * lf, ly + (50 + legend_h) * lf)):
                best = (size(w, h), ax, ay, w, h)
                break
    _, ax, ay, w, h = best
    report.append(f"page: cropped to the lines and stops, {w:.0f} x {h:.0f} px instead of {old_w} x {old_h}; "
                  f"{size(old_w, old_h) / size(w, h):.2f}x larger on paper")
    return ax, ay, w, h


def full_legend(title, metro_rows, stand, *, k=1, sbahn=True, rapid=False, trams=0, obus=0, colored=(), buses=0,
                hints=False, caps=True, short="g. = gasse, str. = straße", s_rows=(), exit_=None, tunnel=True,
                shared=None, tram_tunnel=True, bus_rows=()):
    """The legend with samples that are small pieces of map (user, 2026-12-14, after the Wiener
    Linien network map): what lines, stops, ends, badges and line numbers look like, in sections.
    German only. Each map gets only what it shows (user: on all maps).
    metro_rows: (line, colour, casing, text) for each U-Bahn line. stand: the data's dates.
    k: legend units per map px (1: samples twice their size on the bus poster, where the legend is
    enlarged by frame_scale 2; on A3 and A1 as on the map). rapid: the A3 map, with a wider Badner Bahn and
    no trams. trams: number of red tram lines; colored: (colours, casings, text) for each group of
    lines in one colour (colour poster). obus: number of O-Bus lines beside the trams (Linz). buses: number of bus lines. hints: line numbers along the
    lines. caps: U-Bahn and S-Bahn names in capitals. short: the abbreviations.
    Without metro_rows (no U-Bahn: Graz, 2026-12-19), s_rows: (colour, text) for each S-Bahn line,
    exit_: (line, destination, colour) for the sample of a line that leaves the city, tunnel: a tunnel sample,
    shared: the colour of a line on the same track as exit_'s, for the stripes (None: no such sample).
    tram_tunnel: a sample of a tram tunnel.
    bus_rows: (colour, line, text) for each bus line, where each has its own colour (St. Pölten, 2026-12-25).
    Returns the SVG (in legend units) and the panel's width and height."""
    out, sw = [], 190  # legend units: the width of a sample
    reach = [0]  # how far right each text goes
    local_only = not metro_rows and not s_rows  # only trams and buses (Gmunden, 2026-12-25)
    tight = local_only or bool(buses and s_rows)  # Salzburg's bus map (user, 2026-12-21): no wide gaps right of the texts, so that
    # the legend fits beside the lines and the map gets larger; the names go under the S-Bahn's shorter column
    compact = not (trams or colored or buses)  # A3: narrow, to fit the corner over the Wienerwald
    col_w, gap_x, x_text = (470 if compact else 700), 60, 215
    body, small, head = 22, 18, 28
    L = sw / k  # the sample's width in map px
    up = str.upper if caps else (lambda v: v)

    def text(x, y, s, size=body, bold=False, fill="#000", anchor="start"):
        weight = ' font-weight="700"' if bold else ""
        reach.append(x + font(size, bold).getlength(s) / 10)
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
        w = font(S.TRAM_NUMBER_SIZE, True).getlength(n) / 10 + 10
        return badge(cx, top, n, fill, w, S.TRAM_NUMBER_SIZE + 5, S.TRAM_NUMBER_SIZE, 3.5, ink_on(fill))

    def hint(x, y, angle, tokens, fill, own=False):  # like line_hints: each number on its own piece of the line; own: the triangle is only for the number before it
        f, parts, pos = font(S.TRAM_NUMBER_SIZE, True), [], 0.0
        widths = [HINT_ARROW[0] if t in "▶◀" else f.getlength(t) / 10 for t in tokens]
        gap = f.getlength(HINT_GAP) / 10
        after = [HINT_ARROW_GAP if own and t == "▶" else gap for t in tokens[1:]] + [0]
        total = sum(widths) + sum(after)
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        for i, (t, w, after_) in enumerate(zip(tokens, widths, after)):
            m = t if t not in "▶◀" else tokens[i - 1] if own and t == "▶" else None
            ink = fill if fill != BUS_COLOR or not bus_rows else on_white(bus_own[m]) if m else BUS_CASING
            mid = pos - total / 2 + w / 2
            tx, ty = x + c * mid, y + s * mid
            if t in "▶◀":
                a, b = HINT_ARROW[0] / 2, HINT_ARROW[1] / 2
                d = f"M{-a} {-b}L{a} 0L{-a} {b}Z" if t == "▶" else f"M{a} {-b}L{-a} 0L{a} {b}Z"
                parts.append(f'<path transform="translate({tx:.1f},{ty:.1f}) rotate({angle:.1f})" d="{d}" '
                             f'fill="{ink}" stroke="#fff" stroke-width="3" stroke-linejoin="round" paint-order="stroke"/>')
            else:
                parts.append(f'<text transform="translate({tx:.1f},{ty:.1f}) rotate({angle:.1f})" '
                             f'y="{S.TRAM_NUMBER_SIZE * 0.36:.1f}" font-size="{S.TRAM_NUMBER_SIZE}" font-weight="700" '
                             f'text-anchor="middle" fill="{ink}" stroke="#fff" stroke-width="3" '
                             f'stroke-linejoin="round" paint-order="stroke">{escape(t)}</text>')
            pos += w + after_
        return "".join(parts)

    bus_own = {n: c for c, n, _ in bus_rows}  # each bus line's colour, where it has its own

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

    if local_only:
        metro_rows = [("", S.TRAM_COLOR, S.TRAM_CASING, "")]  # for the samples below, which this map doesn't show
    elif not metro_rows:  # no U-Bahn: the S-Bahn's lines, each in its colour (Graz)
        c0 = exit_[2]  # the samples in the colour of the line they name
        cs0 = darker(c0)
        n_d = int(L // DASH)
        only_s = [heading("Linien"),
                  block(95, lambda h: (55, stroke(f"M0 0H{L - 20:.1f}", c0, cs0, LINE_W, CASING_W)
                                       + f'<circle cx="{L * 0.3:.1f}" cy="0" r="4.8" fill="#fff" stroke="#000" stroke-width="2"/>'
                                       + name(L * 0.3, 30, up("Station"), 17, anchor="middle")
                                       + f'<circle cx="{L - 20:.1f}" cy="0" r="8.5" fill="#fff" stroke="#000" stroke-width="3"/>'
                                       + name(L - 20, -16, up("Endstation"), 25, True, "end")
                                       + badge(L - 20, 14, exit_[0], c0)),
                        ["S-Bahn mit Station", "und Endstation"])]
        only_s += [bar(c, darker(c), *S.S_WIDTH.get(label.split()[0], (LINE_W, CASING_W)), label) for c, label in s_rows] + [space(15)]
        if shared:
            only_s.append(block(50, lambda h: (h / 2, f'<path d="M0 0H{n_d * DASH}" stroke="{cs0}" stroke-width="{CASING_W}"/>'
                                               + "".join(f'<path d="M{j * DASH:.1f} 0h{DASH}" stroke="{(c0, shared)[j % 2]}" '
                                                         f'stroke-width="{LINE_W}"/>' for j in range(n_d))),
                                ["Linien auf demselben Gleis"]))
        only_s.append(block(60, lambda h: (h / 2, stroke(f"M{L * 0.68:.1f} 0H{L:.1f}", c0, cs0, LINE_W, CASING_W)
                            + f'<text x="{L * 0.65:.1f}" y="6" font-size="{EXIT_SIZE}" text-anchor="end" stroke="#fff" '
                            f'stroke-width="3" paint-order="stroke"><tspan font-weight="700" fill="{darker(c0, 0.7)}">'
                            f'{escape(exit_[0])}</tspan> nach {escape(exit_[1])}</text>'), ["Linie verlässt die Stadt"]))
        if tunnel:
            only_s.append(block(50, lambda h: (h / 2, stroke(f"M0 0H{L / 2:.1f}", c0, cs0, LINE_W, CASING_W)
                                               + stroke(f"M{L / 2:.1f} 0H{L:.1f}", lighter(c0), cs0, LINE_W, CASING_W)),
                                ["im Tunnel: heller"], 10))
        named = [(name(0, 0, up("Viehofen"), 17), "Bahnhof"),
                 (name(0, 0, up("Hauptbahnhof"), 25, True), "Endbahnhof")]
        if buses:
            named += [(name(0, 0, s, S.TRAM_END_SIZE if end else S.TRAM_NAME_SIZE, end), label) for s, end, label in S.LEGEND_NAMES]
        if trams:
            named += [(name(0, 0, "Claudiaplatz", S.TRAM_NAME_SIZE), "Haltestelle"),
                      (name(0, 0, "Amras", S.TRAM_END_SIZE, True), "Endstelle"),
                      (name(0, 0, "Museumstr.", S.TRAM_NAME_SIZE), short)]
        only_names = [heading("Namen")]
        # Hauptbahnhof is as wide as a sample, and ran into its text (user, 2026-12-24).
        x_names = max(x_text, k * font(25, True).getlength(up("Hauptbahnhof")) / 10 + 20)
        for svg_, label in named:
            label = label.split("\n")
            only_names.append((42 + (len(label) - 1) * body * 1.25, lambda x, y, svg_=svg_, label=label: (
                sample(x, y + 32, svg_), [text(x + x_names, y + 32 + j * body * 1.25, s) for j, s in enumerate(label)])))
        metro_rows = [("", c0, cs0, "")]  # for the samples below, which this map doesn't show
    u1, u1c = metro_rows[0][1], metro_rows[0][2]
    bb_w, bb_cw = (RAPID_BB_W, RAPID_BB_CASING_W) if rapid else (S.TRAM_W if not colored else OWN_W, S.TRAM_CASING_W if not colored else OWN_CASING_W)
    metro = [heading("Schnellverbindungen"),
             block(95, lambda h: (55, stroke(f"M0 0H{L - 20:.1f}", u1, u1c, LINE_W, CASING_W)
                                  + f'<circle cx="{L * 0.3:.1f}" cy="0" r="4.8" fill="#fff" stroke="#000" stroke-width="2"/>'
                                  + name(L * 0.3, 30, up("Station"), 17, anchor="middle")
                                  + f'<circle cx="{L - 20:.1f}" cy="0" r="8.5" fill="#fff" stroke="#000" stroke-width="3"/>'
                                  + name(L - 20, -16, up("Endstation"), 25, True, "end") + badge(L - 20, 14, metro_rows[0][0], u1)),
                   ["U-Bahn mit Station", "und Endstation"])]
    metro += [bar(c, cs, LINE_W, CASING_W, label) for _, c, cs, label in metro_rows] + [space(15)]
    (a, ac), (b, bc) = [(r[1], r[2]) for r in metro_rows[1:2] + metro_rows[3:4]] or [(u1, u1c)] * 2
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
        stripes = "".join(f'<path d="M{j * BB_DASH:.1f} 0h{BB_DASH}" stroke="{(S.TRAM_COLOR, BB_COLOR)[j % 2]}" '
                          f'stroke-width="{S.TRAM_W}"/>' for j in range(n_d))
        rail.append(block(50, lambda h: (h / 2, f'<path d="M0 0H{n_d * BB_DASH}" stroke="{BB_CASING}" '
                                         f'stroke-width="{S.TRAM_CASING_W}"/>' + stripes),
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
    if trams or colored or buses or obus:
        words = [S.TRAM_WORD] * bool(trams or colored) + [S.OBUS_WORD] * bool(obus) + ["Bus"] * bool(buses)
        local.append(heading(" und ".join([", ".join(words[:-1]), words[-1]]) if len(words) > 1 else words[0]))
    kinds = []
    if trams and not colored:
        kinds.append((S.TRAM_COLOR, S.TRAM_CASING, S.TRAM_W, S.TRAM_CASING_W, TRAM_STOP_R, TRAM_END_R, 1.2, S.LEGEND_TRAM_NUMBERS[0],
                      [f"{S.TRAM_WORD} mit Haltestelle", "und Endstelle", f"~{trams} Linien, alle in {S.TRAM_COLOR_WORD}" if trams > 1 else f"~in {S.TRAM_COLOR_WORD}"]))
    if obus:
        kinds.append((S.OBUS_COLOR, S.OBUS_CASING, S.TRAM_W, S.TRAM_CASING_W, TRAM_STOP_R, TRAM_END_R, 1.2, S.OBUS_LINES[0],
                      [f"{S.OBUS_WORD} mit Haltestelle", "und Endstelle", f"~{obus} Linien, alle in {S.OBUS_COLOR_WORD}" if obus > 1 else f"~in {S.OBUS_COLOR_WORD}"]))
    if buses:
        kinds.append((bus_rows[0][0] if bus_rows else BUS_COLOR, BUS_CASING, BUS_W, BUS_CASING_W, BUS_STOP_R, BUS_END_R, 1, S.LEGEND_BUS_NUMBERS[0],
                      ["Stadtbus mit Haltestelle", "und Endstelle", f"~{buses} Linien, jede in ihrer Farbe" if bus_rows else f"~{buses} Linien, alle in Blau"]))
    for colour, casing, w, cw, r_stop, r_end, sw_, numbers, label in kinds:
        def svg_at(h, colour=colour, casing=casing, w=w, cw=cw, r_stop=r_stop, r_end=r_end, sw_=sw_, numbers=numbers):
            end_x = L - 10
            return (70, stroke(f"M0 0H{end_x:.1f}", colour, casing, w, cw)
                    + "".join(f'<circle cx="{q:.1f}" cy="0" r="{r_stop}" fill="#fff" stroke="{casing}" stroke-width="{sw_}"/>'
                              for q in (L * 0.12, L * 0.42))
                    + name(L * 0.42, 22, "Haltestelle", S.TRAM_NAME_SIZE, anchor="middle")
                    + f'<circle cx="{end_x:.1f}" cy="0" r="{r_end}" fill="#fff" stroke="{casing}" stroke-width="{sw_}"/>'
                    + name(end_x, -10, "Endstelle", S.TRAM_END_SIZE, True, "end")
                    + number_badge(end_x, -10 - S.TRAM_END_SIZE - S.TRAM_NUMBER_SIZE - 9, numbers, colour))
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
            f = font(S.TRAM_NUMBER_SIZE, True)
            nums = [g[2].split(", ")[0] for g in colored[:3]]
            widths = [f.getlength(n) / 10 + 8 for n in nums]
            x_ = end_x - sum(widths)
            top = -12 - S.TRAM_END_SIZE - S.TRAM_NUMBER_SIZE - 9
            badges = ""
            for n, c_, wd in zip(nums, cols, widths):
                ink = "#000" if oklab(c_)[0] > 0.72 else "#fff"
                badges += (f'<rect x="{x_:.1f}" y="{top:.1f}" width="{wd:.1f}" height="{S.TRAM_NUMBER_SIZE + 2}" rx="2.5" fill="{c_}"/>'
                           f'<text x="{x_ + wd / 2:.1f}" y="{top + S.TRAM_NUMBER_SIZE * 0.93:.1f}" font-size="{S.TRAM_NUMBER_SIZE}" '
                           f'font-weight="700" text-anchor="middle" fill="{ink}">{n}</text>')
                x_ += wd
            return (70, lines_ + stop + name(L * 0.42, 26, "Haltestelle", S.TRAM_NAME_SIZE, anchor="middle")
                    + name(end_x, -12, "Endstelle", S.TRAM_END_SIZE, True, "end") + badges)
        local.append(block(105, svg_at, ["Straßenbahnen nebeneinander,", "mit Haltestelle und Endstelle",
                                         "~jede Linie in ihrer Farbe:"]))
        pairs = list(zip(colored[::2], list(colored[1::2]) + [None]))
        for a_, b_ in pairs:
            row = [(a_[0], a_[1], a_[2])] + ([(b_[0], b_[1], b_[2])] if b_ else [])
            local.append(bar(row, None, OWN_W, OWN_CASING_W, None, rows=2))
        local.append(space(15))
    if local_only and exit_:
        local.append(block(60, lambda h: (h / 2, stroke(f"M{L * 0.75:.1f} 0H{L:.1f}", exit_[2], S.TRAM_CASING, S.TRAM_W, S.TRAM_CASING_W)
                           + f'<text x="{L * 0.72:.1f}" y="6" font-size="{EXIT_SIZE}" text-anchor="end" stroke="#fff" '
                           f'stroke-width="3" paint-order="stroke"><tspan font-weight="700" fill="{darker(exit_[2], 0.7)}">'
                           f'{escape(exit_[0])}</tspan> nach {escape(exit_[1])}</text>'), ["Linie verlässt die Stadt"]))

    def striped(x0_, x1_, ns):  # a street that several bus lines share, their colours in turn
        k_ = len(ns) * max(1, round((x1_ - x0_) / BUS_DASH / len(ns)))
        step_ = (x1_ - x0_) / k_
        return (f'<path d="M{x0_:.1f} 0H{x1_:.1f}" stroke="{BUS_CASING}" stroke-width="{BUS_CASING_W}"/>'
                + "".join(f'<path d="M{x0_ + j * step_:.1f} 0h{step_:.1f}" stroke="{bus_own[ns[j % len(ns)]]}" stroke-width="{BUS_W}"/>'
                          for j in range(k_)))
    if bus_rows:
        local += [bar(c, BUS_CASING, BUS_W, BUS_CASING_W, label) for c, _, label in bus_rows] + [space(15)]
        local.append(block(50, lambda h: (h / 2, striped(0, L, [n for _, n, _ in bus_rows[:3]])), ["Linien auf derselben Straße"]))
    n_kinds = len(local)  # local's part before the line numbers
    if hints:
        fill, nums = (BUS_COLOR, S.LEGEND_BUS_NUMBERS[1]) if buses else (S.TRAM_COLOR, S.LEGEND_TRAM_NUMBERS[1])
        casing, w, cw = (BUS_CASING, BUS_W, BUS_CASING_W) if buses else (S.TRAM_CASING, S.TRAM_W, S.TRAM_CASING_W)
        def fork(h):
            f_ = L * 0.55
            u = (L - f_) * 0.7
            c1, c2 = [bus_own[n] for n in nums] if bus_rows else (fill, fill)
            return (75, stroke(f"M{f_:.1f} 0L{f_ + u:.1f} {-u:.1f}", c2, casing, w, cw)
                    + stroke(f"M0 0H{L:.1f}", c1, casing, w, cw) + (striped(0, f_, nums) if bus_rows else "")
                    + hint(f_ * 0.5, 0, 0, list(nums), fill)
                    + hint(f_ + (L - f_) * 0.55, 0, 0, [nums[0]], fill)
                    + hint(f_ + u * 0.55, -u * 0.55, -45, [nums[1]], fill))
        local.append(block(110, fork, ["Liniennummern, wo sich", "Linien teilen, treffen", "oder kreuzen"]))
        for own, lines_ in ((True, [f"Nur die {nums[1]} fährt hier nur", "in Pfeilrichtung"]),
                            (False, ["Alle Linien fahren hier nur", "in Pfeilrichtung"])):
            local.append(block(60, lambda h, own=own: (h / 2, (striped(0, L, nums) if bus_rows else stroke(f"M0 0H{L:.1f}", fill, casing, w, cw))
                                                       + hint(L / 2, 0, 0, [*nums, "▶"], fill, own)), lines_))
        if trams or buses:  # numbers beside a stretch that's too short for them (segment_labels)
            def beside(h):
                a_, b_ = L * 0.36, L * 0.64
                if bus_rows:
                    c1, c2 = (bus_own[n] for n in nums)
                    return (h - 14, stroke(f"M{a_:.1f} 0L{a_ - 14:.1f} -14", c2, casing, w, cw)
                            + stroke(f"M{b_:.1f} 0L{b_ + 14:.1f} -14", c1, casing, w, cw) + striped(0, L, nums)
                            + "".join(name(L / 2 + d_, -10, n, S.TRAM_NUMBER_SIZE, True, "middle", on_white(bus_own[n]))
                                      for n, d_ in zip(nums, (-5, 5))))
                return (h - 14, stroke(f"M0 0H{L:.1f}", fill, casing, w, cw)
                        + stroke(f"M{a_:.1f} 0L{a_ - 14:.1f} -14M{b_:.1f} 0L{b_ + 14:.1f} -14", fill, casing, w, cw)
                        + name(L / 2, -10, S.LEGEND_BESIDE[bool(buses)], S.TRAM_NUMBER_SIZE, True, "middle", fill))
            local.append(block(60, beside, ["Kein Platz auf der Linie:", "Nummern stehen daneben"]))
    if (trams or colored) and tram_tunnel:
        tc, tcs = (S.TRAM_COLOR, S.TRAM_CASING) if not colored else (colored[0][0][0], colored[0][1][0])
        tw, tcw = (S.TRAM_W, S.TRAM_CASING_W) if not colored else (OWN_W, OWN_CASING_W)
        local.append(block(50, lambda h: (h / 2, stroke(f"M0 0H{L / 2:.1f}", tc, tcs, tw, tcw)
                                          + stroke(f"M{L / 2:.1f} 0H{L:.1f}", lighter(tc), tcs, tw, tcw)),
                           [f"{S.TRAM_WORD} im Tunnel"], 25))

    # Names
    names = [heading("Namen")]
    x_names = x_text
    stations = "U-Bahn- und S-Bahn-Station" if sbahn else "U-Bahn-Station"
    rows_ = [(name(0, 0, up("Karlsplatz") if caps else "Karlspl.", 17), stations if caps else "Station")]
    if trams or colored or buses:
        rows_ += [(name(0, 0, "Rathausplatz", S.TRAM_NAME_SIZE), "Haltestelle"),
                  (name(0, 0, "Neuwaldegg", S.TRAM_END_SIZE, True), "Endstelle")]
    else:
        rows_ += [(name(0, 0, "Hütteldorf", 25, True), "Endstation der U-Bahn")]
    if local_only:  # this map's own stops
        rows_ = [(name(0, 0, s, size, bold), label) for s, end, label in S.LEGEND_NAMES
                 for size, bold in [(S.TRAM_END_SIZE if end else S.TRAM_NAME_SIZE, end)]]
    else:
        rows_ += [(name(0, 0, "Brüßlg." if caps else "Westbf.", S.TRAM_NAME_SIZE if caps else 17), short)]
    for svg_, label in rows_:
        label = label.split("\n")
        names.append((42 + (len(label) - 1) * body * 1.25, lambda x, y, svg_=svg_, label=label: (
            sample(x, y + 32, svg_), [text(x + x_names, y + 32 + j * body * 1.25, s) for j, s in enumerate(label)])))

    if s_rows:  # no U-Bahn (Graz): with trams, those in a second column
        columns = [only_s + [space(20)] + only_names, local] if tight else [only_s, local + only_names] if local else [only_s + [space(25)] + only_names]
    elif local_only:
        columns = [local[:n_kinds] + names, [heading("Liniennummern")] + local[n_kinds:]]
    elif local:
        columns = [metro + s_bars + rail, local + names]
    else:  # A3: narrow, so that it keeps clear of "S40 nach St. Pölten"
        columns = [metro + s_bars, rail + [space(25)] + names]
    x0, y0 = 90, 245
    bottoms, x = [], x0
    for c, col in enumerate(columns):
        x, y = max(reach) + gap_x if tight and c else x0 + c * (col_w + gap_x), y0
        for h, draw in col:
            draw(x, y)
            y += h
        bottoms.append(y)
    height = max(bottoms) + 40
    width = len(columns) * col_w + (len(columns) - 1) * gap_x + 2 * (x0 - 50)
    if tight:
        width = math.ceil(max(reach)) + (x0 - 50) - 50
    # At least as wide as the title ("Linz und Leonding" ran past the panel, 2026-12-22).
    width = max(width, math.ceil(font(90, True).getlength(S.CITY_TITLE or S.CITY_NAME) / 10) + 2 * (x0 - 50))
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
                f'<text x="{x0}" y="150" font-size="90" font-weight="700">{S.CITY_TITLE or S.CITY_NAME}</text>'
                f'<text x="{x0}" y="205" font-size="30">{escape(title)}</text>'
                f'<path d="M{x0} 232H{50 + width - (x0 - 50)}" stroke="#000" stroke-width="1.5"/>')
    return head_svg + "".join(out), width, height
