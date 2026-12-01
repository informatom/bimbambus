#!/usr/bin/env python3
"""Draw output/<line>.svg on an OSM background clipped to the city limits.

Usage (from the project folder):
  python3 -I scripts/build_map.py U4 assets/osm/<YYYY-MM-DD>

Needs work/lines/<line>.json from extract_line.py.
"""
import json
import math
import sys
from html import escape
from pathlib import Path

from PIL import ImageFont
from pyproj import Transformer
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import linemerge, polygonize, substring, unary_union

PX_PER_M = 0.13          # 130 px per km; the Stuttgart map has roughly 125
MARGIN = 60              # px around the city
STEP = 10                # m between samples of the line
SMOOTH = 30              # m, sigma of the smoothing along the line
TUNNEL_MATCH = 30        # m, how close an OSM track must be
MIN_RUN = 100            # m, shorter tunnel or open sections are absorbed
FONT = "Ubuntu Sans"
FONT_FILE = "assets/fonts/UbuntuSans[wdth,wght].ttf"
LINE_W, CASING_W = 9, 12
BASE, OUTSIDE, GREEN, WATER = "#f2efe9", "#fafafa", "#d5e5cc", "#a9c8d6"
ROADS = [("secondary", 2.2), ("primary", 3.2), ("trunk", 4.2), ("motorway", 4.2)]

TO_M = Transformer.from_crs(4326, 31256, always_xy=True)


def metres(points):
    return [TO_M.transform(x, y) for x, y in points]


def load(osm, name):
    return json.loads((osm / f"{name}.json").read_text())["elements"]


def way(element):
    # Overpass uses null for points outside the query area.
    return metres((p["lon"], p["lat"]) for p in element.get("geometry") or [] if p)


def area(element):
    if element["type"] == "way":
        pts = way(element)
        return Polygon(pts).buffer(0) if len(pts) >= 4 and pts[0] == pts[-1] else Polygon()
    rings = {"outer": [], "inner": []}
    for m in element.get("members", []):
        if m["type"] == "way":
            pts = way(m)
            if len(pts) >= 2:
                rings["inner" if m.get("role") == "inner" else "outer"].append(LineString(pts))
    outer, inner = (unary_union(list(polygonize(unary_union(rings[k])))) if rings[k] else Polygon()
                    for k in ("outer", "inner"))
    return outer.difference(inner)


def background_area(osm, name, city, min_area, tolerance):
    merged = unary_union([a for a in map(area, load(osm, name)) if not a.is_empty])
    merged = merged.intersection(city)
    parts = [p for p in getattr(merged, "geoms", [merged]) if p.geom_type == "Polygon" and p.area >= min_area]
    return unary_union(parts).simplify(tolerance)


def centreline(data):
    """Average both directions, then smooth. Both ends stay where they are."""
    d0, d1 = (LineString(metres(data["directions"][d]["shape"])) for d in ("0", "1"))
    n = round(d0.length / STEP)
    pts = []
    for i in range(n + 1):
        p = d0.interpolate(i / n, normalized=True)
        q = d1.interpolate(d1.project(p))
        pts.append(((p.x + q.x) / 2, (p.y + q.y) / 2))
    r = round(3 * SMOOTH / STEP)
    out = []
    for i in range(len(pts)):
        k = min(r, i, len(pts) - 1 - i)  # symmetric window, so ends don't move
        w = [math.exp(-0.5 * (j * STEP / SMOOTH) ** 2) for j in range(-k, k + 1)]
        out.append(tuple(sum(a * pts[i + j][c] for a, j in zip(w, range(-k, k + 1))) / sum(w) for c in (0, 1)))
    return LineString(out), max(Point(p).distance(LineString(out)) for p in pts)


def stations(data, line):
    by_name = {}
    for d in data["directions"].values():
        for s in d["stops"]:
            by_name.setdefault(s["name"], []).append(metres([(s["lon"], s["lat"])])[0])
    result = []
    for name, pts in by_name.items():
        p = Point(sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))
        result.append((line.project(p), name, p.distance(line)))
    return sorted(result)


def tunnel_runs(osm, name, line):
    """(start, end, in_tunnel) along the line, from the nearest OSM track of this line."""
    tracks = [(LineString(way(e)), e["tags"].get("tunnel") == "yes")
              for e in load(osm, "subway")
              if name in (e["tags"].get("ref"), e["tags"].get("name")) and len(way(e)) >= 2]
    n, flags, unmatched = round(line.length / STEP), [], 0
    for i in range(n):
        p = line.interpolate((i + 0.5) / n, normalized=True)
        dist, tunnel = min((g.distance(p), t) for g, t in tracks)
        if dist > TUNNEL_MATCH:
            unmatched += 1
            tunnel = flags[-1] if flags else False
        flags.append(tunnel)
    step = line.length / n
    runs = []
    for i, f in enumerate(flags):
        if runs and runs[-1][2] == f:
            runs[-1][1] = (i + 1) * step
        else:
            runs.append([i * step, (i + 1) * step, f])
    while len(runs) > 1 and min(b - a for a, b, _ in runs) < MIN_RUN:
        k = min(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
        runs[k][2] = not runs[k][2]
        joined = []
        for run in runs:
            if joined and joined[-1][2] == run[2]:
                joined[-1][1] = run[1]
            else:
                joined.append(run)
        runs = joined
    return runs, unmatched * step


def font(size, bold):
    f = ImageFont.truetype(FONT_FILE, size * 10)  # 10x for accurate widths
    f.set_variation_by_name("Bold" if bold else "Regular")
    return f


def split_name(name):
    name = name.replace("straße", "str.").replace("Straße", "Str.")
    if len(name) <= 13:
        return [name]
    cuts = [i + 1 for i, c in enumerate(name) if c in " -"]
    if not cuts:
        return [name]
    cut = min(cuts, key=lambda c: abs(c - len(name) / 2))
    return [name[:cut].strip(), name[cut:].strip()]


def place_label(x, y, lines, size, bold, radius, route, taken, frame):
    """Try eight positions around the dot; return the one with the least overlap."""
    f = font(size, bold)
    w = max(f.getlength(t) for t in lines) / 10 + 4
    h = len(lines) * size * 1.1
    g, c = radius + 5, (radius + 5) * 0.75
    options = [("start", x + g, y - h / 2), ("end", x - g, y - h / 2),
               ("start", x + c, y - c - h), ("start", x + c, y + c),
               ("end", x - c, y - c - h), ("end", x - c, y + c),
               ("middle", x, y - g - h), ("middle", x, y + g)]
    best = None
    for rank, (anchor, ax, top) in enumerate(options):
        left = {"start": ax, "end": ax - w, "middle": ax - w / 2}[anchor]
        b = box(left, top, left + w, top + h)
        cost = b.intersection(route).area + sum(b.intersection(t).area for t in taken) + b.difference(frame).area
        if best is None or cost < best[0] - 0.01:
            best = (cost, rank, anchor, ax, top, b)
    return best


def main():
    name, osm = sys.argv[1], Path(sys.argv[2])
    data = json.loads(Path(f"work/lines/{name}.json").read_text())
    color = data["color"]
    tint = "#" + "".join(f"{round(int(color[i:i + 2], 16) * .5 + 255 * .5):02x}" for i in (1, 3, 5))

    city = area(load(osm, "boundary")[0])
    if city.is_empty:
        sys.exit("The city boundary is not closed")
    x0, y0, x1, y1 = city.bounds
    width, height = (round((b - a) * PX_PER_M + 2 * MARGIN) for a, b in ((x0, x1), (y0, y1)))

    def px(p):
        return (p[0] - x0) * PX_PER_M + MARGIN, (y1 - p[1]) * PX_PER_M + MARGIN

    def path(geom):
        out = []
        for g in getattr(geom, "geoms", [geom]):
            if g.is_empty:
                continue
            rings = [g.exterior, *g.interiors] if g.geom_type == "Polygon" else [g]
            for r in rings:
                pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in map(px, r.coords))
                out.append("M" + pts + ("Z" if g.geom_type == "Polygon" else ""))
        return "".join(out)

    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" font-family="\'{FONT}\', Ubuntu, sans-serif">',
           f'<rect width="100%" height="100%" fill="{OUTSIDE}"/>',
           '<g id="background" fill-rule="evenodd" stroke-linejoin="round" stroke-linecap="round">',
           f'<path d="{path(city.simplify(5))}" fill="{BASE}"/>']
    svg.append(f'<path d="{path(background_area(osm, "green", city, 20000, 8))}" fill="{GREEN}"/>')
    svg.append(f'<path d="{path(background_area(osm, "water", city, 5000, 5))}" fill="{WATER}"/>')
    by_class = {}
    for e in load(osm, "roads"):
        if len(way(e)) >= 2 and e["tags"].get("tunnel") != "yes":
            by_class.setdefault(e["tags"]["highway"], []).append(LineString(way(e)))
    drawn = []
    for cls, w in ROADS:
        merged = unary_union(by_class.get(cls, [])).intersection(city)
        parts = [g for g in getattr(merged, "geoms", [merged]) if g.geom_type == "LineString"]
        drawn.append((path(linemerge(MultiLineString(parts)).simplify(5)), w))
    for d, w in drawn:
        svg.append(f'<path d="{d}" fill="none" stroke="#d9d4cc" stroke-width="{w + 1:.1f}"/>')
    for d, w in drawn:
        svg.append(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="{w}"/>')
    svg.append(f'<path d="{path(city.simplify(5))}" fill="none" stroke="#b48ad0" stroke-width="2.5"/></g>')

    line, shift = centreline(data)
    stops = stations(data, line)
    runs, unmatched = tunnel_runs(osm, name, line)
    svg.append(f'<g id="{name}" fill="none" stroke-linejoin="round">')
    svg.append(f'<path d="{path(line)}" stroke="#1d3d26" stroke-width="{CASING_W}" stroke-linecap="round"/>')
    svg.append(f'<path d="{path(line)}" stroke="{color}" stroke-width="{LINE_W}" stroke-linecap="round"/>')
    for a, b, tunnel in runs:
        if tunnel:
            svg.append(f'<path d="{path(substring(line, a, b))}" stroke="{tint}" stroke-width="{LINE_W}"/>')
    svg.append("</g>")

    # Labels. Termini are placed first because they are larger.
    route = LineString([px(p) for p in line.coords]).buffer(CASING_W / 2 + 1)
    frame = box(0, 0, width, height)
    info = []
    for i, (pos, stop, off) in enumerate(stops):
        end = i in (0, len(stops) - 1)
        x, y = px(line.interpolate(pos).coords[0])
        info.append((x, y, stop, end, 8.5 if end else 4.8))
    taken = [Point(x, y).buffer(r + 2) for x, y, _, _, r in info]
    dots, labels, problems = [], [], []
    for x, y, stop, end, r in sorted(info, key=lambda s: not s[3]):
        size = 25 if end else 17
        lines = split_name(stop)
        cost, rank, anchor, ax, top, b = place_label(x, y, lines, size, end, r, route, taken, frame)
        if cost > 0.01:
            problems.append(f"{stop} ({cost:.0f} px²)")
        taken.append(b)
        spans = "".join(f'<tspan x="{ax:.1f}" y="{top + size * (0.86 + 1.1 * k):.1f}">{escape(t)}</tspan>'
                        for k, t in enumerate(lines))
        labels.append(f'<text font-size="{size}" font-weight="{700 if end else 400}" '
                      f'text-anchor="{anchor}">{spans}</text>')
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" stroke-width="{3 if end else 2}"/>')
        if end:
            bx, by = b.centroid.x - 22, b.bounds[1] - 34
            badge = box(bx, by, bx + 44, by + 30)
            if badge.intersection(route).area + sum(badge.intersection(t).area for t in taken) > 0.01:
                by = b.bounds[3] + 4
                badge = box(bx, by, bx + 44, by + 30)
                if badge.intersection(route).area + sum(badge.intersection(t).area for t in taken) > 0.01:
                    problems.append(f"badge at {stop}")
            taken.append(badge)
            labels.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="44" height="30" fill="{color}" stroke="none"/>'
                          f'<text x="{bx + 22:.1f}" y="{by + 22.5:.1f}" font-size="22" font-weight="700" '
                          f'text-anchor="middle" fill="#fff" stroke="none">{name}</text>')
    svg.append('<g id="stations" fill="#fff" stroke="#000">' + "".join(dots) + "</g>")
    svg.append('<g id="labels" fill="#000" stroke="#fff" stroke-width="3.5" stroke-linejoin="round" '
               'paint-order="stroke">' + "".join(labels) + "</g>")

    svg.append(f'<g id="legend"><rect x="50" y="50" width="640" height="330" rx="24" fill="#fff"/>'
               '<text x="370" y="150" font-size="90" font-weight="700" text-anchor="middle">Wien</text>'
               f'<text x="370" y="205" font-size="36" text-anchor="middle">U-Bahn-Linie {name}</text>'
               '<path d="M90 232H650" stroke="#000" stroke-width="1.5"/>')
    for yy, c, text in ((280, color, "oberirdisch oder im Einschnitt"), (330, tint, "im Tunnel")):
        svg.append(f'<path d="M95 {yy}h70" stroke="#1d3d26" stroke-width="{CASING_W}"/>'
                   f'<path d="M95 {yy}h70" stroke="{c}" stroke-width="{LINE_W}"/>'
                   f'<text x="185" y="{yy + 9}" font-size="26">{text}</text>')
    svg.append("</g>")
    km = 1000 * PX_PER_M
    sx, sy = width - 60 - 5 * km, height - 70
    svg.append('<g id="scale" font-size="24" font-weight="700" text-anchor="middle">')
    for k in range(5):
        svg.append(f'<rect x="{sx + k * km:.1f}" y="{sy}" width="{km:.1f}" height="12" '
                   f'fill="{"#000" if k % 2 == 0 else "#fff"}" stroke="#000"/>')
    svg.append(f'<text x="{sx:.1f}" y="{sy - 10}">0</text><text x="{sx + 2.5 * km:.1f}" y="{sy - 10}">Kilometer</text>'
               f'<text x="{sx + 5 * km:.1f}" y="{sy - 10}">5</text></g>')
    svg.append(f'<text id="credits" x="50" y="{height - 25}" font-size="20" fill="#333">'
               'Hintergrund und Tunnel: © OpenStreetMap contributors (ODbL) · '
               'Linie und Stationen: Wiener Linien (GTFS, data.gv.at)</text></svg>')

    out = Path("output") / f"{name.lower()}.svg"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(svg))
    print(f"{out}: {width} x {height} px, {out.stat().st_size / 1e6:.1f} MB")
    print(f"line {line.length:.0f} m, smoothing moved it by up to {shift:.1f} m")
    print(f"{len(stops)} stations, up to {max(s[2] for s in stops):.1f} m from the line")
    print("order:", " – ".join(s[1] for s in stops))
    print("tunnels:", [(round(a), round(b)) for a, b, t in runs if t], f"unmatched {unmatched:.0f} m")
    print("overlaps:", problems or "none")


if __name__ == "__main__":
    main()
