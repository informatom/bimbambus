#!/usr/bin/env python3
"""Draw Innsbruck's tram diagram from layout.toml, then check it.

Usage (from schematics/innsbruck): python3 -I scripts/build.py [layout.toml] [output.svg]

Lists names that touch a line, a stop or another name, lines that cross outside a hub, and
differences between the layout's stops and OSM's (assets/lines/)."""
import math
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from PIL import ImageFont  # noqa: E402
from shapely.geometry import LineString, MultiLineString, Point, box  # noqa: E402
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
    """How wide a line's number is: a square, wider for STB and HBB."""
    return max(pitch - .1, text_width(line, 1.9, True) + .9)


def order(line):
    """Lines by number, then those without one."""
    return (0, int(line), "") if line.isdigit() else (1, 0, line)


def ink_on(colour):
    r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return INK if .299 * r + .587 * g + .114 * b > .55 else "#ffffff"


def split(name):
    """A long name on two lines: where the layout says ("|"), after "/", else at the space nearest the
    middle, else at the hyphen nearest it."""
    if "|" in name:
        return name.split("|")
    if "/" in name:
        i = name.index("/") + 1
        return [name[:i].strip(), name[i:].strip()] if len(name) > 14 else [name]
    if len(name) > 19:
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


def label(page, name, side, d, pts, size, weight, boxes, badges=()):
    """A stop's name beside its pill, and at a line's end the line's numbers."""
    rows, lead, gap = split(name), size * 1.08, 1.9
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
        w, more = pitch + .5, (badge(line, pitch) - pitch + .1) / 2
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


def legend(page, layout, boxes):
    p, st = layout["page"], layout["style"]
    x, y = p["legend_at"]
    page.text(x, y, "Linien", 4, weight=700)
    for i, line in enumerate(sorted(layout["lines"], key=order)):
        seq, colour, yy = schema.sequence(layout, line), layout["lines"][line]["colour"], y + 6.5 + i * 5
        page.add(f'<path d="M{x},{yy} H{x + 11}" stroke="{colour}" stroke-width="{st["width"]}"/>')
        page.number(x + 5.5, yy, line, colour, st["pitch"])
        page.text(x + 14, yy + .9, f"{seq[0][0]} – {seq[-1][0]}", 2.6)
    yy = y + 13 + 5 * len(layout["lines"])
    page.text(x, yy, "Haltestellen", 4, weight=700)
    c = [layout["lines"][k]["colour"] for k in ("3", "5")]
    for k, words in enumerate(("Linien halten gemeinsam", "nur die markierte Linie hält", "Knoten: Linien wechseln darin die Seite")):
        top = yy + 6.5 + k * 7
        for j, col in enumerate(c):
            page.add(f'<path d="M{x},{top + (j - .5) * st["pitch"]:.2f} h11" stroke="{col}" stroke-width="{st["width"]}"/>')
        if k < 2:
            page.pill((x + 5.5, top - st["pitch"] / 2), (x + 5.5, top + (st["pitch"] / 2 if k == 0 else -st["pitch"] / 2)))
        else:
            page.add(f'<rect x="{x + 2.5}" y="{top - 3}" width="6" height="6" rx=".9" fill="#fff" fill-opacity=".8" stroke="{INK}" stroke-width=".5"/>')
        page.text(x + 14, top + .9, words, 2.6)
    yy += 27.5
    page.add(f'<path d="M{x},{yy} h11" stroke="{layout["lines"]["1"]["colour"]}" stroke-width="{st["width"]}"/>')
    page.pill((x + 4.5, yy), (x + 4.5, yy))
    page.add(arrow(x + 7.1, yy, 0))
    page.text(x + 14, yy + .9, "Halt nur in dieser Richtung", 2.6)
    yy += 6
    page.add(f'<path d="M{x},{yy} h11" stroke="{layout["lines"]["3"]["colour"]}" stroke-width="{st["width"]}"/>')
    page.add(arrow(x + 5.5, yy, 0))
    page.text(x + 14, yy + .9, "Linie fährt hier nur in dieser Richtung", 2.6)


def draw(layout):
    st, page, boxes = layout["style"], Page(layout["page"]["size"]), []
    pitch, lines = st["pitch"], layout["lines"]
    w, h = page.size
    page.add(f'<rect width="{w}" height="{h}" fill="{PAPER}"/>')
    river = layout["river"]
    page.add(f'<path d="{rounded(river["points"], 9)}" fill="none" stroke="{WATER}" stroke-width="5.5"/>')
    rx, ry = river["label_at"]
    page.text(rx, ry, river["name"], 3, "middle", 400, "#5b8aa3", f' font-style="italic" transform="rotate({river.get("label_turn", 90)} {rx} {ry})" dy="1"')
    paths = {line: [schema.path(layout, line, w) for w in ((0, 1) if "back" in lines[line] else (0,))] for line in lines}

    def stroke(line, colour, wider=0):
        page.add(f'<path d="{" ".join(d_of(p) for p in paths[line])}" stroke="{colour}" stroke-width="{st["width"] + wider}"/>')

    page.add('<g fill="none">')
    for line in lines:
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
        seq = schema.sequence(layout, line)
        for name in (seq[0][0], seq[-1][0]):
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
        for name, side, at, on, towards in schema.stops(c):
            shown = layout.get("names", {}).get(name, name)
            d, pts = schema.place(c, at, pitch, on)
            pts = list(pts.values())
            page.pill(pts[0], pts[-1])
            stops_drawn.append((name, LineString([pts[0], (pts[-1][0] + .001, pts[-1][1])]).buffer(1.15)))
            last = ends.get(name, [])
            label(page, shown, side, d, pts, st["name"], 700 if last else 400, boxes,
                  [(v, lines[v]["colour"], pitch) for v in last])
            for line, target in towards.items():  # a stop one way only: an arrow the way its trams go
                way = next(r for w, r in enumerate(schema.routes(layout, line)) if schema.sequence(layout, line, w)[-1][0] == target)
                s = -1 if "-" + c["name"] in way else 1
                a = math.degrees(math.atan2(d[1] * s, d[0] * s))
                x, y = (v + d[k] * s * 2.6 for k, v in enumerate(schema.place(c, at, pitch, [line])[1][line]))
                page.add(arrow(x, y, a))
    for hub in layout["hubs"].values():
        (x, y), (a, b) = hub["at"], hub["size"]
        page.add(f'<rect x="{x - a / 2}" y="{y - b / 2}" width="{a}" height="{b}" rx="2.2" fill="#fff" fill-opacity=".8" stroke="{INK}" stroke-width=".55"/>')
        lx, ly, anchor = hub["label"]
        page.text(lx, ly, hub["name"], st["hub_name"], anchor, 700)
        wide = text_width(hub["name"], st["hub_name"], True)
        left = {"start": lx, "middle": lx - wide / 2, "end": lx - wide}[anchor]
        boxes.append((hub["name"], box(left, ly - 2.7, left + wide, ly + .7)))
        for i, line in enumerate(ends.get(hub["name"], [])):
            page.number(lx if anchor == "middle" else left + wide - 1.3 - i * 3.1, ly + 3, line, lines[line]["colour"], pitch)
    p = layout["page"]
    page.text(*p["title_at"], p["title"], 15, weight=700)
    page.text(p["title_at"][0] + .6, p["title_at"][1] + 7, p["subtitle"], 5, fill=GREY)
    legend(page, layout, boxes)
    page.text(p["title_at"][0], h - 6, f"Datenstand: {p['data']} · Karte vom {p['made']} · Nicht maßstäblich · © OpenStreetMap contributors (ODbL), openstreetmap.org/copyright", 2.2, fill=GREY)
    return page, paths, boxes, stops_drawn


def check(layout, paths, boxes, stops_drawn):
    out = [f"OSM: {v}" for v in schema.compare(layout, ROOT / "assets/lines")]
    shapes = {k: MultiLineString([schema.outline(p) for p in v]) for k, v in paths.items()}
    out += [f"line {line} runs one way in {c}, without an arrow" for c, line in schema.one_way(layout)
            if not layout["corridors"][c].get("arrows")]
    hubs = [box(h["at"][0] - h["size"][0] / 2, h["at"][1] - h["size"][1] / 2, h["at"][0] + h["size"][0] / 2, h["at"][1] + h["size"][1] / 2)
            for h in layout["hubs"].values()]
    names = list(shapes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            near = shapes[a].buffer(layout["style"]["width"] / 2).intersection(shapes[b].buffer(layout["style"]["width"] / 2))
            for c in layout.get("crossings", []):
                if len({a, b} & set(c["over"])) == 1 and {a, b} & set(c["under"]):
                    near = near.difference(Point(c["at"]).buffer(c["radius"]))
            for h in hubs:  # in a hub, lines may cross, but not run on top of each other
                over = near.intersection(h)
                for g in getattr(over, "geoms", [over]):
                    if g.area > 2 * layout["style"]["width"] ** 2:
                        out.append(f"lines {a} and {b} overlap in a hub at {g.centroid.x:.0f},{g.centroid.y:.0f} ({g.area:.1f} mm²)")
                near = near.difference(h)
            for g in getattr(near, "geoms", [near]):
                if g.area > .01:
                    out.append(f"lines {a} and {b} touch outside a hub at {g.centroid.x:.0f},{g.centroid.y:.0f}")
    page = box(5, 5, layout["page"]["size"][0] - 5, layout["page"]["size"][1] - 5)
    for i, (name, b) in enumerate(boxes):
        out += [f"name {name} touches line {k}" for k, s in shapes.items() if b.distance(s) < layout["style"]["width"] / 2 + .2]
        out += [f"name {name} touches stop {n}" for n, s in stops_drawn if b.distance(s) < .2 and n != name]
        out += [f"name {name} touches name {n}" for n, o in boxes[i + 1:] if b.distance(o) < .5 and not n.startswith(name)
                and n.split(" [")[0] != name.split(" [")[0]]
        out += [f"name {name} touches hub" for h in hubs if b.intersects(h)]
        if not page.contains(b):
            out.append(f"name {name} leaves the page")
    return out


def main():
    layout = schema.load(sys.argv[1] if len(sys.argv) > 1 else ROOT / "layout.toml")
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "output/tram-innsbruck-schema-a3.svg"
    page, paths, boxes, stops_drawn = draw(layout)
    page.save(target)
    found = check(layout, paths, boxes, stops_drawn)
    print(f"{target.name}: {len(paths)} lines, {len(stops_drawn) + len(layout['hubs'])} stops")
    print("\n".join(found) if found else "checks: nothing found")
    return bool(found)


if __name__ == "__main__":
    sys.exit(main())
