#!/usr/bin/env python3
"""Draw the diagram of Vienna's U-Bahn and trams from layout.toml, then check it.

Usage (from schematics/wien-u-tram): python3 -I scripts/build.py [layout.toml] [output.svg]

Lists names that touch a line, a stop or another name, lines that cross outside a hub (a tram may cross
over the U-Bahn, but not at a stop), and
differences between the layout's stops and those in assets/lines."""
import math
import sys
from html import escape
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from PIL import ImageFont  # noqa: E402
from shapely.geometry import LineString, MultiLineString, Point, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402
import schema  # noqa: E402

INK, GREY, WATER, PAPER = "#1d1d1f", "#6b6b70", "#cfe3ee", "#ffffff"
FONT_FILE = ROOT / "assets/fonts/UbuntuSans[wdth,wght].ttf"
fonts = {}


def text_width(text, size, bold=False):
    if bold not in fonts:
        fonts[bold] = ImageFont.truetype(str(FONT_FILE), 100)
        fonts[bold].set_variation_by_axes([100, 700 if bold else 400] if fonts[bold].get_variation_axes()[0]["name"] in (b"Width", "Width") else [700 if bold else 400, 100])
    return fonts[bold].getlength(text) * size / 100


def badge(line, pitch):
    """How wide a line's number is: a square, for two digits too, as they stand side by side."""
    return max(pitch - .1, text_width(line, 1.9, True) + .3)


def order(line):
    """Lines by number, then those without one."""
    return (0, int(line), "") if line.isdigit() else (1, 0, line)


def ink_on(colour):
    r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return INK if .299 * r + .587 * g + .114 * b > .55 else "#ffffff"


def width(layout, line):
    """The line's stroke: the U-Bahn's is wider ("width" in the layout)."""
    return layout["lines"][line].get("width", layout["style"]["width"])


def under(layout):
    """The lines that run below the others: the U-Bahn."""
    return [k for k, v in layout["lines"].items() if "width" in v]


def hub_boxes(layout):
    return [box(h["at"][0] - h["size"][0] / 2, h["at"][1] - h["size"][1] / 2, h["at"][0] + h["size"][0] / 2, h["at"][1] + h["size"][1] / 2)
            for h in layout["hubs"].values()]


def shapes_of(paths):
    return {k: MultiLineString([schema.outline(p) for p in v]) for k, v in paths.items()}


def crossings(layout, paths):
    """Where a tram crosses over the U-Bahn outside a hub: (tram, U-Bahn line, point)."""
    shapes, hubs = shapes_of(paths), unary_union(hub_boxes(layout))
    return [(a, b, p) for b in under(layout) for a in shapes if a not in under(layout)
            for p in getattr(shapes[a].intersection(shapes[b]), "geoms", [shapes[a].intersection(shapes[b])])
            if p.geom_type == "Point" and not hubs.contains(p)]


def shorten(name):
    """Straße, Gasse and Platz as str., g. and pl."""
    for word, short in (("straße", "str."), ("gasse", "g."), ("platz", "pl.")):
        name = name.replace(word, short).replace(word.capitalize(), short.capitalize())
    return name


def split(name):
    """A long name on two lines: where the layout says ("|"), after " - " or "/", else at the space nearest the
    middle, else at the hyphen nearest it."""
    if "|" in name:
        return name.split("|")
    if " - " in name:  # OSM's "Strozzi - Fallaci"
        first, rest = name.split(" - ")
        return [first + " –", rest]
    if "/" in name:
        i = name.index("/") + 1
        return [name[:i].strip(), name[i:].strip()] if len(name) > 14 else [name]
    if len(name) > 20:
        i = min((k for k, c in enumerate(name) if c == " "), key=lambda k: abs(k - len(name) / 2), default=None)
        if i:
            return [name[:i], name[i + 1:]]
        i = min((k for k, c in enumerate(name) if c == "-"), key=lambda k: abs(k - len(name) / 2), default=None)
        if i:
            return [name[:i + 1], name[i + 1:]]
    return [name]


class Page:
    def __init__(self, size):
        self.size, self.out = size, []

    def add(self, s):
        self.out.append(s)

    def text(self, x, y, s, size, anchor="start", weight=400, fill=INK, extra=""):
        self.add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}"{extra}>{escape(s)}</text>')

    def pill(self, a, b, r=.95, stroke=.42):
        """A white stop from a to b, across the lines that stop there."""
        self.add(f'<path d="M{a[0]:.2f},{a[1]:.2f} L{b[0] + .001:.3f},{b[1]:.2f}" stroke="{INK}" stroke-width="{2 * r + stroke:.2f}" stroke-linecap="round"/>'
                 f'<path d="M{a[0]:.2f},{a[1]:.2f} L{b[0] + .001:.3f},{b[1]:.2f}" stroke="#fff" stroke-width="{2 * r - stroke:.2f}" stroke-linecap="round"/>')

    def number(self, x, y, line, colour, pitch, turn=0):
        s = pitch - .1
        w = badge(line, pitch)
        self.add(f'<g transform="translate({x:.2f},{y:.2f}) rotate({turn})"><rect x="{-w / 2:.2f}" y="{-s / 2:.2f}" width="{w:.2f}" height="{s:.2f}" rx=".5" fill="{colour}"/>'
                 f'<text y=".68" font-size="1.9" font-weight="700" text-anchor="middle" fill="{ink_on(colour)}">{line}</text></g>')

    def save(self, path):
        w, h = self.size
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}" font-family="\'Ubuntu Sans\', Ubuntu, sans-serif">\n'
                        + "\n".join(self.out) + "\n</svg>\n")


def rounded(pts, cut):
    """A path through the points, each corner cut off by a curve."""
    out = [f"M{pts[0][0]},{pts[0][1]}"]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        k, m = min(cut, math.dist(a, b) / 2), min(cut, math.dist(b, c) / 2)
        d, e = schema.unit(a, b), schema.unit(b, c)
        out.append(f"L{b[0] - d[0] * k:.2f},{b[1] - d[1] * k:.2f} Q{b[0]},{b[1]} {b[0] + e[0] * m:.2f},{b[1] + e[1] * m:.2f}")
    return " ".join(out) + f" L{pts[-1][0]},{pts[-1][1]}"


def d_of(pieces):
    out = []
    for p in pieces:
        if p[0] in "ML":
            out.append(f"{p[0]}{p[1][0]:.3f},{p[1][1]:.3f}")
        else:
            out.append(f"A{p[3]:.3f},{p[3]:.3f} 0 0 {int(p[4] > 0)} {p[2][0]:.3f},{p[2][1]:.3f}")
    return " ".join(out)


def label(page, name, side, d, pts, size, weight, boxes, badges=(), gap=1.9):
    """A stop's name beside its pill, and at a line's end the line's numbers."""
    rows, lead = split(name), size * 1.08
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if side in "lr":
        x = max(xs) + gap if side == "r" else min(xs) - gap
        # a slanted pill: at the height of its end on this side
        end = max(pts) if side == "r" else min(pts)
        if abs(d[0]) > .1 and abs(d[1]) > .1:  # a slanted line: into the open corner beside it
            up = (d[0] * d[1] > 0) == (side == "r")
            y = end[1] - (size * .05 + (len(rows) - 1) * lead) if up else end[1] + size * .6
        else:
            y = sum(ys) / len(ys) + size * .35 - (len(rows) - 1) * lead / 2
        anchor = "start" if side == "r" else "end"
    else:
        x, anchor = sum(xs) / len(xs), "middle"
        y = min(ys) - gap - (len(rows) - 1) * lead if side == "a" else max(ys) + gap + size * .74
    wide = max(text_width(r, size, weight > 500) for r in rows)
    left = {"start": x, "middle": x - wide / 2, "end": x - wide}[anchor]
    for i, r in enumerate(rows):
        page.text(x, y + i * lead, r, size, anchor, weight)
    boxes.append((name, box(left, y - size * .72, left + wide, y + (len(rows) - 1) * lead + size * .18)))
    for i, (line, colour, pitch) in enumerate(badges):
        w, more = max(badge(v, pitch) for v, _, _ in badges) + .6, (badge(line, pitch) - pitch + .1) / 2
        if side in "lr":
            k = (left + wide + 2.2 + more + i * w) if side == "r" else (left - 2.2 - more - i * w)
            at = k, y + (len(rows) - 1) * lead / 2 - size * .35
        else:
            k = x + (i - (len(badges) - 1) / 2) * w
            at = k, (y - size * .72 - 2) if side == "a" else (y + (len(rows) - 1) * lead + 2.4)
        page.number(*at, line, colour, pitch)
        boxes.append((f"{name} [{line}]", box(at[0] - 1.25 - more, at[1] - 1.25, at[0] + 1.25 + more, at[1] + 1.25)))


def arrow(x, y, turn):
    return (f'<path d="M-.75,-.95 L1,0 L-.75,.95 Z" fill="{INK}" stroke="#fff" stroke-width=".25" '
            f'transform="translate({x:.2f},{y:.2f}) rotate({turn:.0f})"/>')


def leaving(page, corridor, layout, boxes):
    """Where lines leave the city: each one's number and "nach …", one below the other."""
    out, st = corridor["exit"], layout["style"]
    _, pts = schema.place(corridor, out["at"], st["pitch"], out["to"])
    rows = [(line, f"nach {to}".split("|")) for line, to in out["to"].items()]
    lead, size, gap = 3.3, st["name"], 2.2
    high = sum(len(words) for _, words in rows) * lead
    xs, ys = [p[0] for p in pts.values()], [p[1] for p in pts.values()]
    wide = max(badge(line, st["pitch"]) + 1 + max(text_width(w, size) for w in words) for line, words in rows)
    if out["side"] in "lr":
        x = max(xs) + gap if out["side"] == "r" else min(xs) - gap - wide
        y = sum(ys) / len(ys) - high / 2
    else:
        x = sum(xs) / len(xs) - wide / 2
        y = min(ys) - gap - high if out["side"] == "a" else max(ys) + gap
    x, y = (v + d for v, d in zip((x, y), out.get("nudge", (0, 0))))
    boxes.append((" ".join(out["to"]) + " out", box(x, y, x + wide, y + high)))
    for line, words in rows:
        b = badge(line, st["pitch"])
        page.number(x + b / 2, y + lead / 2, line, layout["lines"][line]["colour"], st["pitch"])
        for w in words:
            page.text(x + b + 1, y + lead / 2 + size * .35, w, size, extra=' font-style="italic"')
            y += lead


def legend(page, layout):
    p, st = layout["page"], layout["style"]
    x, y = p["legend_at"]

    def line(yy, k, dy=0):
        page.add(f'<path d="M{x},{yy + dy:.2f} h11" stroke="{layout["lines"][k]["colour"]}" stroke-width="{width(layout, k)}"/>')

    top = y
    for (title, lines), (dx, dy) in zip(p["legend"], p["legend_groups"]):
        x, y = p["legend_at"][0] + dx, top + dy
        page.text(x, y, title, 4, weight=700)
        y += 6.5
        for k in lines:
            colour = layout["lines"][k]["colour"]
            line(y, k)
            page.number(x + 5.5, y, k, colour, st["pitch"])
            page.text(x + 14, y + .9, shorten(layout["lines"][k]["words"]), 2.6)
            y += 5
    x, y = p["stops_at"]
    page.text(x, y, "Haltestellen", 4, weight=700)
    a, b = p["examples"]
    half = st["pitch"] / 2
    y += 6.5
    for words in ("Linien halten gemeinsam", "Knoten: Linien wechseln darin die Seite"):
        line(y, a, -half)
        line(y, b, half)
        if "halten" in words:
            page.pill((x + 5.5, y - half), (x + 5.5, y + half))
        else:
            page.add(f'<rect x="{x + 2.5}" y="{y - 3}" width="6" height="6" rx=".9" fill="#fff" fill-opacity=".8" stroke="{INK}" stroke-width=".5"/>')
        page.text(x + 14, y + .9, words, 2.6)
        y += 7
    line(y, a)
    page.pill((x + 4, y), (x + 4, y))
    page.add(arrow(x + 6.6, y, 0))
    page.text(x + 14, y + .9, "Halt oder Strecke nur in Pfeilrichtung", 2.6)


def draw(layout):
    st, page, boxes = layout["style"], Page(layout["page"]["size"]), []
    pitch, lines = st["pitch"], layout["lines"]
    w, h = page.size
    page.add(f'<rect width="{w}" height="{h}" fill="{PAPER}"/>')
    for river in layout["rivers"]:
        page.add(f'<path d="{rounded(river["points"], 9)}" fill="none" stroke="{WATER}" stroke-width="{river["width"]}"/>')
        if "name" in river:
            rx, ry = river["label_at"]
            page.text(rx, ry, river["name"], 3, "middle", 400, "#5b8aa3", f' font-style="italic" transform="rotate({river.get("label_turn", 90)} {rx} {ry})" dy="1"')
    paths = {line: [schema.path(layout, line, w) for w in range(len(schema.routes(layout, line))) if w != 1 or "back" in lines[line]] for line in lines}

    def stroke(line, colour, wider=0):
        page.add(f'<path d="{" ".join(d_of(p) for p in paths[line])}" stroke="{colour}" stroke-width="{width(layout, line) + wider}"/>')

    page.add('<g fill="none" stroke-linecap="round">')  # a line that ends in a hub ends in a semicircle
    for line in under(layout):
        stroke(line, lines[line]["colour"])
    for i, (line, _, p) in enumerate(crossings(layout, paths)):  # a white edge along a tram that crosses over the U-Bahn
        page.add(f'<clipPath id="over-{i}"><circle cx="{p.x:.2f}" cy="{p.y:.2f}" r="3.6"/></clipPath><g clip-path="url(#over-{i})">')
        stroke(line, "#fff", 1.4)
        page.add("</g>")
    for line in lines:
        if line not in under(layout):
            stroke(line, lines[line]["colour"])
    for i, c in enumerate(layout.get("crossings", [])):  # the upper lines once more, with a white edge
        x, y = c["at"]
        page.add(f'<clipPath id="crossing-{i}"><circle cx="{x}" cy="{y}" r="{c["radius"]}"/></clipPath><g clip-path="url(#crossing-{i})">')
        for line in c["over"]:
            stroke(line, "#fff", 2 * (pitch - st["width"]))  # as far as the next line
        for line in c["over"]:
            stroke(line, lines[line]["colour"])
        page.add("</g>")
    page.add("</g>")
    ends = {}
    for line in lines:
        for name in schema.terminals(layout, line):
            ends.setdefault(name, []).append(line)
    stops_drawn, single = [], schema.one_way(layout)
    for c in layout["corridors"].values():
        for at in c.get("numbers", []):
            d, pts = schema.place(c, at, pitch, [v for v in c["lanes"] if v])
            turn = 45 if abs(abs(d[0]) - abs(d[1])) < .01 else 0
            for line, p in pts.items():
                upright = -90 if abs(d[0]) < .01 and len(line) > 2 else 0  # STB along a vertical line
                page.number(*p, line, lines[line]["colour"], pitch, upright or turn * (1 if d[0] * d[1] > 0 else -1))
        for at in c.get("arrows", []):
            for line in c["lanes"]:
                if (c["name"], line) in single:
                    d, pts = schema.place(c, at, pitch, [line])
                    s = single[c["name"], line]
                    page.add(arrow(*pts[line], math.degrees(math.atan2(d[1] * s, d[0] * s))))
        if "exit" in c:
            leaving(page, c, layout, boxes)
        for name, side, at, on, towards in schema.stops(c):
            shown = shorten(layout.get("names", {}).get(name, name))
            d, pts = schema.place(c, at, pitch, on)
            pts = list(pts.values())
            page.pill(pts[0], pts[-1], 1.25 if set(on) & set(under(layout)) else .95)
            stops_drawn.append((name, LineString([pts[0], (pts[-1][0] + .001, pts[-1][1])]).buffer(1.15)))
            last = ends.get(name, [])
            label(page, shown, side, d, pts, st["name"], 700 if last else 400, boxes,
                  [(v, lines[v]["colour"], pitch) for v in last], 2.4 if set(on) & set(under(layout)) else 1.9)
            for line, target in towards.items():  # a stop one way only: an arrow the way its trams go
                way = next(r for w, r in enumerate(schema.routes(layout, line)) if schema.sequence(layout, line, w)[-1][0] == target and c["name"] in [s.lstrip("-") for s in r])
                s = -1 if "-" + c["name"] in way else 1
                a = math.degrees(math.atan2(d[1] * s, d[0] * s))
                x, y = (v + d[k] * s * 2.6 for k, v in enumerate(schema.place(c, at, pitch, [line])[1][line]))
                page.add(arrow(x, y, a))
    for hub in layout["hubs"].values():
        (x, y), (a, b) = hub["at"], hub["size"]
        page.add(f'<rect x="{x - a / 2}" y="{y - b / 2}" width="{a}" height="{b}" rx="2.2" fill="#fff" fill-opacity=".8" stroke="{INK}" stroke-width=".55"/>')
        lx, ly, anchor = hub["label"]
        rows, lead = shorten(hub.get("title", hub["name"])).split("|"), st["hub_name"] * 1.1
        for i, r in enumerate(rows):
            page.text(lx, ly + i * lead, r, st["hub_name"], anchor, 700)
        wide = max(text_width(r, st["hub_name"], True) for r in rows)
        left = {"start": lx, "middle": lx - wide / 2, "end": lx - wide}[anchor]
        boxes.append((hub["name"], box(left, ly - 2.7, left + wide, ly + (len(rows) - 1) * lead + .7)))
        step = max([badge(v, pitch) for v in ends.get(hub["name"], [])], default=0) + .6
        for i, line in enumerate(ends.get(hub["name"], [])):
            if hub.get("beside"):  # no room below the name
                page.number(left + wide + 1.3 + step / 2 + i * step, ly - 1.3, line, lines[line]["colour"], pitch)
                continue
            page.number(left + (i + .5) * step if anchor == "start" else left + wide - (i + .5) * step, ly + (len(rows) - 1) * lead + 3, line, lines[line]["colour"], pitch)
    p = layout["page"]
    page.text(*p["title_at"], p["title"], p["title_size"], weight=700)
    page.text(p["title_at"][0] + .6, p["title_at"][1] + 7, p["subtitle"], 5, fill=GREY)
    legend(page, layout)
    page.text(p["title_at"][0], h - 6, f"Datenstand: {p['data']} · Karte vom {p['made']} · Nicht maßstäblich · {p['credit']}", 2.2, fill=GREY)
    return page, paths, boxes, stops_drawn


def on_top(shape, width):
    """The parts of what two lines share that are too large for a crossing."""
    return [g for g in getattr(shape, "geoms", [shape]) if g.area > 2 * width ** 2]


def check(layout, paths, boxes, stops_drawn):
    out = [f"stops: {v}" for v in schema.compare(layout, ROOT / "assets/lines")]
    shapes, wide = shapes_of(paths), {k: width(layout, k) for k in paths}
    out += [f"line {line} runs one way in {c}, without an arrow" for c, line in schema.one_way(layout)
            if not layout["corridors"][c].get("arrows") and not layout["corridors"][c].get("inside")]
    hubs = hub_boxes(layout)
    out += [f"hubs {a} and {b} touch" for (a, p), (b, q) in combinations(zip(layout["hubs"], hubs), 2) if p.distance(q) < 1]
    numbers = [Point(p) for c in layout["corridors"].values() for at in c.get("numbers", [])
               for p in schema.place(c, at, layout["style"]["pitch"], [v for v in c["lanes"] if v])[1].values()]
    for a, b, p in crossings(layout, paths):  # a tram over the U-Bahn: away from stops, numbers and hubs
        near = [n for n, s in stops_drawn if s.distance(p) < 2] + ["a number" for n in numbers if n.distance(p) < 3]
        near += [n for n, h in zip(layout["hubs"], hubs) if h.distance(p) < 1]
        out += [f"line {a} crosses {b} too near {n} at {p.x:.0f},{p.y:.0f}" for n in near]
        shapes[a, b, p.x] = p.buffer(4)
    passes = {k[:2]: unary_union([s for m, s in shapes.items() if m[:2] == k[:2]]) for k in shapes if isinstance(k, tuple)}
    shapes = {k: s for k, s in shapes.items() if not isinstance(k, tuple)}
    for k, s in shapes.items():
        out += [f"line {k} runs through {n} at {h.centroid.x:.0f},{h.centroid.y:.0f} without stopping" for n, h in zip(layout["hubs"], hubs)
                if s.buffer(wide[k] / 2).intersects(h) and n not in [v[0] for v in schema.sequence(layout, k) + schema.sequence(layout, k, 1)]]
    names = list(shapes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            near = shapes[a].buffer(wide[a] / 2).intersection(shapes[b].buffer(wide[b] / 2))
            for over in (passes.get((a, b)), passes.get((b, a))):
                if over:
                    near = near.difference(over)
            for c in layout.get("crossings", []):
                if len({a, b} & set(c["over"])) == 1 and {a, b} & set(c["under"]):
                    near = near.difference(Point(c["at"]).buffer(c["radius"]))
            for h in hubs:  # in a hub, lines may cross, but not run on top of each other
                out += [f"lines {a} and {b} overlap in a hub at {g.centroid.x:.0f},{g.centroid.y:.0f} ({g.area:.1f} mm²)"
                        for g in on_top(near.intersection(h), max(wide[a], wide[b]))]
                near = near.difference(h)
            for g in getattr(near, "geoms", [near]):
                if g.area > .01:
                    out.append(f"lines {a} and {b} touch outside a hub at {g.centroid.x:.0f},{g.centroid.y:.0f}")
    page = box(5, 5, layout["page"]["size"][0] - 5, layout["page"]["size"][1] - 5)
    for i, (name, b) in enumerate(boxes):
        out += [f"name {name} touches line {k}" for k, s in shapes.items() if b.distance(s) < wide[k] / 2 + .2]
        out += [f"name {name} touches stop {n}" for n, s in stops_drawn if b.distance(s) < .2 and n != name]
        out += [f"name {name} touches name {n}" for n, o in boxes[i + 1:] if b.distance(o) < .5 and not n.startswith(name)
                and n.split(" [")[0] != name.split(" [")[0]]
        out += [f"name {name} touches hub" for h in hubs if b.intersects(h)]
        if not page.contains(b):
            out.append(f"name {name} leaves the page")
    return out


def main():
    layout = schema.load(sys.argv[1] if len(sys.argv) > 1 else ROOT / "layout.toml")
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "output/u-tram-wien-schema-a1.svg"
    page, paths, boxes, stops_drawn = draw(layout)
    page.save(target)
    found = check(layout, paths, boxes, stops_drawn)
    print(f"{target.name}: {len(paths)} lines, {len(stops_drawn) + len(layout['hubs'])} stops")
    print("\n".join(found) if found else "checks: nothing found")
    return bool(found)


if __name__ == "__main__":
    sys.exit(main())
