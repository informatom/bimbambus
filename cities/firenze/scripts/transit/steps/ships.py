"""Step for the ships on the lake (Gmunden's Traunsee, user 2026-12-25)."""
from html import escape
from types import SimpleNamespace

import numpy as np
from shapely.geometry import LineString, MultiLineString, Point, box
from shapely.ops import linemerge, unary_union

from transit import settings as S
from transit.colours import darker
from transit.geometry import smooth
from transit.labels import font
from transit.osm import area, load, metres, way
from transit.settings import BASE, EXIT_SIZE, STEP


def ship_routes(ways, south):
    """The ship lines as OSM has them, joined where they share a stretch and smoothed, and only north of south
    (y in metres), where the sheet ends."""
    joined = unary_union([LineString(w) for w in ways])
    joined = linemerge(joined) if joined.geom_type == "MultiLineString" else joined
    out = []
    for g in getattr(joined, "geoms", [joined]):
        n = max(2, round(g.length / STEP) + 1)
        g = smooth([g.interpolate(t).coords[0] for t in np.linspace(0, g.length, n)], S.SHIP_SMOOTH)
        x0, _, x1, y1 = g.bounds
        kept = g.intersection(box(x0 - 1, south, x1 + 1, max(y1, south) + 1))
        out += [p for p in getattr(kept, "geoms", [kept]) if p.geom_type == "LineString" and not p.is_empty]
    return out


def draw_ships(ctx):
    """The ship lines, dashed on the water, under all other lines, with the landing stages in S.SHIP_STOPS.
    Where they leave the sheet (Spec.ships: a latitude), they say where to, like a line that leaves the city."""
    if not ctx.spec.ships:
        return SimpleNamespace(lines=[], stops=[], labels=[])
    elements = load(ctx.osm, "ferry")
    (_, south), = metres([(13.8, ctx.spec.ships)])
    ways = {e["id"]: way(e) for e in elements if e["type"] == "way" and e["id"] in S.SHIP_WAYS}
    lines = ship_routes(ways.values(), south)
    stops = [(S.SHIP_STOPS[e["id"]], Point(metres([(e["lon"], e["lat"])])[0])) for e in elements
             if e["type"] == "node" and e["id"] in S.SHIP_STOPS]
    if set(ways) != set(S.SHIP_WAYS) or len(stops) != len(S.SHIP_STOPS):
        raise SystemExit("ferry.json lacks a way in SHIP_WAYS or a landing stage in SHIP_STOPS")
    # The piers, in the land's colour: without them, Grünbergseilbahn's stop seemed to float (user, 2026-12-25)
    piers = unary_union([area(e) for e in elements if e["id"] in S.SHIP_PIERS])
    ctx.svg.append(f'<path id="piers" d="{ctx.path(piers)}" fill="{BASE}" stroke="{BASE}" stroke-width="{S.SHIP_PIER_W}" '
                   'stroke-linejoin="round"/>')
    d = ctx.path(MultiLineString(lines))
    ctx.svg.append(f'<g id="ships" fill="none" stroke="{S.SHIP_COLOR}" stroke-linejoin="round">'
                   f'<path d="{d}" stroke-width="{S.SHIP_W}" stroke-dasharray="{S.SHIP_DASH}"/>'
                   + "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{S.SHIP_STOP_R}" fill="#fff" stroke-width="1.5"/>'
                             for x, y in (ctx.px((q.x, q.y)) for _, q in stops)) + "</g>")
    # Where they leave: a label below the ends of the ways to a destination
    boxes, texts, size = [], [], EXIT_SIZE
    for dest, ids, anchor in S.SHIP_EXIT:
        tips = [min(((unary_union([LineString(ways[i])]).distance(Point(p)), p) for g in lines
                     for p in (g.coords[0], g.coords[-1]) if abs(p[1] - south) < 1))[1] for i in ids]
        x, y = np.mean([ctx.px(p) for p in tips], axis=0)
        w = (font(size, True).getlength("Schiff") + font(size, False).getlength(f" nach {dest}")) / 10
        left = x - w * {"start": 0, "middle": 0.5, "end": 1}[anchor]
        boxes.append(box(left, y + 5, left + w, y + 5 + size))
        texts.append(f'<text x="{x:.1f}" y="{y + 5 + 0.86 * size:.1f}" text-anchor="{anchor}"><tspan font-weight="700" '
                     f'fill="{darker(S.SHIP_COLOR, 0.8)}">Schiff</tspan> nach {escape(dest)}</text>')
    ctx.svg.append(f'<g id="ship-exits" font-size="{size}" stroke="#fff" stroke-width="3" stroke-linejoin="round" '
                   'paint-order="stroke">' + "".join(texts) + "</g>")
    ctx.report.append(f"ships: {len(lines)} stretches, {sum(g.length for g in lines):.0f} m, stops {[s for s, _ in stops]}")
    return SimpleNamespace(lines=lines, stops=stops, labels=boxes)
