"""Names and labels: text widths, abbreviations and where names go."""
import math
import re
from itertools import combinations

import numpy as np
from PIL import ImageFont
import shapely
from shapely.geometry import box

from transit.settings import *  # noqa: F403
from transit import settings as S


def font(size, bold):
    f = ImageFont.truetype(FONT_FILE, size * 10)  # 10x for accurate widths
    f.set_variation_by_name("Bold" if bold else "Regular")
    return f


def with_ranges(numbers):
    """Line numbers with three or more in a row as an interval (user, 2026-12-21): 1 2 3 4 6 -> 1–4 6.
    Only if no number is missing: 12 14 stays. Names such as 13A stay too."""
    out, k = [], 0
    while k < len(numbers):
        j = k
        while j + 1 < len(numbers) and numbers[j].isdigit() and numbers[j + 1].isdigit() \
                and int(numbers[j + 1]) == int(numbers[j]) + 1:
            j += 1
        out += [f"{numbers[k]}–{numbers[j]}"] if j - k >= 2 else numbers[k:j + 1]
        k = j + 1
    return out


def abbreviate(name):
    name = name.replace("straße", "str.").replace("Straße", "Str.")
    if S.SHORT_GASSE:
        name = re.sub(r"gasse\b", "g.", re.sub(r"Gasse\b", "G.", name))
    if S.SHORT_PLATZ:  # and bahnhof to bf. (Westbf., Franz-Josefs-Bf.)
        name = re.sub(r"platz\b", "pl.", re.sub(r"Platz\b", "Pl.", name))
        name = re.sub(r"bahnhof\b", "bf.", re.sub(r"Bahnhof\b", "Bf.", name))
    return name


def split_name(name):
    name = abbreviate(name)
    if len(name) <= 13:
        return [name]
    # A "/" joins two names, so cut there first (user, 2026-12-19: "Smart City/" over "Peter-Tunner-G."),
    # then at a hyphen, then at a space.
    cuts = next(([i + 1 for i, c in enumerate(name) if c == sep] for sep in "/- "
                 if sep in name), [])
    if not cuts:
        return [name]
    cut = min(cuts, key=lambda c: abs(c - len(name) / 2))
    return [name[:cut].strip(), name[cut:].strip()]


def place_label(marker, lines, size, bold, route, taken, frame, others, left_only=False,
                gaps=LABEL_GAPS, extra=None, left_side=False, below=False):
    """Try eight positions around the marker, then the same ones further away.

    Besides overlaps, being close to another station's marker (others) counts
    against a position, because the label would seem to belong there.
    extra(box) can add to the cost, such as for a badge beside the label.
    below: only positions south of the marker (Spec.names_below).
    Returns (cost, overlap, anchor, x, top, box).
    """
    f = font(size, bold)
    w = max(f.getlength(s) for s in lines) / 10 + 4
    h = len(lines) * size * 1.1
    mx0, my0, mx1, my1 = marker.bounds
    near = box(mx0 - 500, my0 - 200, mx1 + 500, my1 + 200)
    route = route.intersection(near)
    taken = [o for o in taken if o.intersects(near)]
    if len(others):  # stations further than any position could reach add nothing
        r = max(gaps) + w + h + OTHER_CLEAR
        ob = shapely.bounds(np.asarray(others, dtype=object))
        reach = (ob[:, 0] <= mx1 + r) & (ob[:, 2] >= mx0 - r) & (ob[:, 1] <= my1 + r) & (ob[:, 3] >= my0 - r)
        others = [o for o, k in zip(others, reach) if k]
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
        if below:  # only south of the marker, also shifted sideways
            options = [("middle", x + dx, y + v) for dx in (0, 8, -8, 16, -16, 24, -24, 32, -32)]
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


def place_together(items, size, routes, fixed, dots, frame, below=()):
    """Choose positions for many names at once.

    items: (name, [its dots]); fixed: shapes to keep free; dots: (name, point)
    of all stops. Each name has many possible positions. The cost of a position
    counts overlaps with lines (1x), fixed shapes (10x) and other names (10x),
    and being close to another stop. Starting with a lot of randomness and
    ending with none, each name in turn moves to a cheap position. This is done
    once per seed, and the best result is kept. It's always the same.
    below: names that only go south of their stop.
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
                        if name in below and top < q.y:
                            continue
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
