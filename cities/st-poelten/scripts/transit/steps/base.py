"""The page that every step draws on (Context, setup), and the last step (finish)."""
import json
import re
import sys
from html import escape
from pathlib import Path
from types import SimpleNamespace

import shapely.affinity
from shapely.geometry import LineString, MultiLineString
from shapely.ops import linemerge, unary_union

from transit import settings as S
from transit.labels import font
from transit.osm import drawn_rails, all_buses, area, background_area, load, way
from transit.page import district_numbers, inset_panel, window_box
from transit.settings import *  # noqa: F403


class Context(SimpleNamespace):
    """What every step shares: the map's settings and page, px() and path() from metres to
    the page, the list of SVG elements (in drawing order) and the report printed at the end.
    Fields: buses, city (the towns on the map), land (with those drawn as background only), color, colored, data, districts, frame_scale, height, mode, names,
    numbers_at, osm, page_mm, path, poster, px, rapid, report, sbahn, spec, svg, tint, trams,
    width. Steps change colored (tram_routes), width and height (crop), and add to color."""



def setup(spec, osm):
    """The page and its background: the settings for this map, the city, px() and path(), the OSM
    background and the district lines. Returns the context that all other steps share."""
    for k, v in S.CITIES[spec.city].items():  # what makes this city different (before anything reads it)
        setattr(S, k, v)
    names, mode, trams = list(spec.metro), spec.mode, list(spec.trams)
    buses = all_buses() if spec.buses == ("all",) else list(spec.buses)
    rapid, sbahn, poster = spec.rapid, spec.sbahn, spec.poster is not None
    if rapid:
        S.TRAM_W, S.TRAM_CASING_W = RAPID_BB_W, RAPID_BB_CASING_W
        S.SHORT_GASSE = S.SHORT_PLATZ = True
    # Colours are chosen once the lines are on their own tracks (spread_colours).
    colored = {n: None for n in FINAL_TRAMS if n != "BB"} if spec.colored else {}
    page_mm, zoom, frame_scale = POSTERS[spec.poster] if poster else (None, 1, 1)
    if spec.window:  # the page's shape doesn't matter: crop() cuts the window out
        zoom *= spec.window[4]
    if colored:  # every line on its own track, so they're thinner
        S.TRAM_W, S.TRAM_CASING_W = OWN_W, OWN_CASING_W
    if poster:
        S.TRAM_END_SIZE, S.TRAM_NAME_SIZE, S.TRAM_NUMBER_SIZE = POSTER_TRAM_SIZES
        S.SHORT_GASSE = True
    # A larger map needs less smoothing, and lines have to be closer to overlap.
    S.PX_PER_M, S.SMOOTH, S.BESIDE_DIST = S.PX_PER_M * zoom, S.SMOOTH / zoom, S.BESIDE_DIST / zoom
    if len(names) > 1 and mode not in ("stripes", "parallel"):
        sys.exit("Several lines need a last argument: stripes or parallel")
    data = {n: json.loads(Path(S.LINES_DIR, f"{n}.json").read_text()) for n in names}
    color = {n: data[n]["color"] for n in names}
    tint = {n: "#" + "".join(f"{round(int(c[i:i + 2], 16) * .5 + 255 * .5):02x}" for i in (1, 3, 5))
            for n, c in color.items()}

    bounds_ = load(osm, "boundary")
    city = unary_union([area(e) for e in bounds_ if e["id"] not in S.BACKGROUND_ONLY])
    land = unary_union([area(e) for e in bounds_])  # the background: with BACKGROUND_ONLY
    if city.is_empty:
        sys.exit("The city boundary is not closed")
    x0, y0, x1, y1 = city.bounds
    width, height = (round((b - a) * S.PX_PER_M + 2 * MARGIN) for a, b in ((x0, x1), (y0, y1)))

    left, upper_edge, paper = MARGIN, MARGIN, f'width="{width}" height="{height}"'
    page_mm = page_mm or spec.paper
    if page_mm:  # centre the city on the page
        page = max(width / page_mm[0], height / page_mm[1])  # px per mm
        page_w, page_h = (round(page * mm) for mm in page_mm)
        left, upper_edge = left + (page_w - width) / 2, upper_edge + (page_h - height) / 2
        width, height, paper = page_w, page_h, f'width="{page_mm[0]}mm" height="{page_mm[1]}mm"'

    def px(p):
        return (p[0] - x0) * S.PX_PER_M + left, (y1 - p[1]) * S.PX_PER_M + upper_edge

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

    whole, whole_land = city, land
    if spec.window:  # only the window's background, and a bit around it, so that its cut edge doesn't show
        city = city.intersection(window_box(spec.window, S.PX_PER_M).buffer(100))
        land = land.intersection(window_box(spec.window, S.PX_PER_M).buffer(100))
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" {paper} '
           f'viewBox="0 0 {width} {height}" font-family="\'{FONT}\', Ubuntu, sans-serif">',
           f'<rect width="100%" height="100%" fill="{OUTSIDE}"/>',
           '<g id="background" fill-rule="evenodd" stroke-linejoin="round" stroke-linecap="round">',
           f'<path d="{path(land.simplify(5 / zoom))}" fill="{BASE}"/>']
    svg.append(f'<path d="{path(background_area(osm, "green", land, 20000 / zoom**2, 8 / zoom))}" fill="{GREEN}"/>')
    svg.append(f'<path d="{path(background_area(osm, "water", land, 5000 / zoom**2, 5 / zoom))}" fill="{WATER}"/>')
    by_class = {}
    for e in load(osm, "roads"):
        if len(way(e)) >= 2 and e["tags"].get("tunnel") != "yes":
            by_class.setdefault(e["tags"]["highway"], []).append(LineString(way(e)))
    drawn = []
    for cls, w in ROADS:
        merged = unary_union(by_class.get(cls, [])).intersection(land)
        parts = [g for g in getattr(merged, "geoms", [merged]) if g.geom_type == "LineString" and not g.is_empty]
        drawn.append((path(linemerge(MultiLineString(parts)).simplify(5 / zoom)), w))
    for d, w in drawn:
        svg.append(f'<path d="{d}" fill="none" stroke="#d9d4cc" stroke-width="{w + 1:.1f}"/>')
    for d, w in drawn:
        svg.append(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="{w}"/>')
    districts = []
    if spec.districts:  # the lines between districts, thinner than the city's (user, 2026-12-16)
        districts = [(int(e["tags"].get("ref") or S.DISTRICT_NUMBERS[e["tags"]["name"]]), area(e).intersection(city))
                     for e in load(osm, "districts")]
        inner = unary_union([d.boundary for _, d in districts]).difference(city.boundary.buffer(1))
        svg.append(f'<path d="{path(inner.simplify(5 / zoom))}" fill="none" stroke="{DISTRICT_COLOR}" '
                   f'stroke-width="{DISTRICT_W}" stroke-linejoin="round"/>')
    if len(bounds_) > 1:  # each town's border, thin like a district's (user, 2026-12-22: "draw city borders between
        # the three"); the city's own edge, where lines leave it, stays thick
        towns = unary_union([area(e).boundary for e in bounds_])
        if spec.window:
            towns = towns.intersection(land.buffer(1))
        svg.append(f'<path d="{path(towns.simplify(5 / zoom))}" fill="none" stroke="#b48ad0" stroke-width="{DISTRICT_W}"/>')
    svg.append(f'<path d="{path(city.simplify(5 / zoom))}" fill="none" stroke="#b48ad0" stroke-width="2.5"/>')
    rails, in_tunnel = drawn_rails(osm), drawn_rails(osm, True)
    if in_tunnel:
        svg.append(f'<path id="rail-tunnel" d="{path(MultiLineString(in_tunnel))}" fill="none" stroke="{S.RAIL_TUNNEL}" '
                   f'stroke-width="{S.RAIL_W}"/>')
    if rails:  # not clipped to the town: the station is at its border, which the track crosses (Gmunden)
        track = linemerge(MultiLineString(rails)) if len(rails) > 1 else rails[0]
        svg.append(f'<path id="rail" d="{path(track.simplify(5 / zoom))}" fill="none" stroke="{S.RAIL_COLOR}" '
                   f'stroke-width="{S.RAIL_W}"/>')
    svg.append('</g>')
    city, land = whole, whole_land
    numbers_at = len(svg)  # district numbers go here, under the lines, once these are drawn
    report = []
    return Context(spec=spec, osm=osm, buses=buses, city=city, land=land, color=color, colored=colored, data=data, districts=districts, frame_scale=frame_scale, height=height, mode=mode, names=names, numbers_at=numbers_at, page_mm=page_mm, path=path, poster=poster, px=px, rapid=rapid, sbahn=sbahn, svg=svg, tint=tint, trams=trams, width=width, report=report)



def finish(ctx, page, tram_text, station_set, legend, metro, metro_names, insets=()):
    """District numbers, legend, scale bar and credits; writes the map and prints the report."""
    districts, svg, numbers_at, px, report, spec, frame_scale, sbahn, colored, width, height, trams, rapid, names, mode, poster, buses, page_mm = ctx.districts, ctx.svg, ctx.numbers_at, ctx.px, ctx.report, ctx.spec, ctx.frame_scale, ctx.sbahn, ctx.colored, ctx.width, ctx.height, ctx.trams, ctx.rapid, ctx.names, ctx.mode, ctx.poster, ctx.buses, ctx.page_mm
    reach, frame, ox, oy = page.reach, page.frame, page.ox, page.oy
    taken, name_boxes = tram_text.taken, tram_text.name_boxes
    places, merged = station_set.places, station_set.merged
    legend_svg, legend_h, title_size, title, rows, listed = legend.legend_svg, legend.legend_h, legend.title_size, legend.title, legend.rows, legend.listed
    shared, redrawn = metro.shared, metro.redrawn
    problems, close = metro_names.problems, metro_names.close
    if districts:  # last, in the room that lines, stops and names leave
        svg.insert(numbers_at, district_numbers([(n, shapely.ops.transform(lambda x, y: px((x, y)), d)) for n, d in districts],
                                                reach, taken + name_boxes + [v["label"][-1] for v in places.values() if "label" in v],
                                                frame, report))
    if spec.window:  # a part for another map: nothing around it
        svg[0] = re.sub(r'width="[^"]*" height="[^"]*" viewBox="[^"]*"', f'width="{width}" height="{height}" '
                        f'viewBox="{ox:.1f} {oy:.1f} {width} {height}"', svg[0])
        svg[1] = f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{width}" height="{height}" fill="{OUTSIDE}"/>'
        svg.append("</svg>")
        Path(spec.out).write_text("\n".join(svg))
        # In a file too: when it's built as a part of the big map, nobody sees what it prints.
        text = "\n".join([f"{spec.out}: {width} x {height} px", *report, f"overlaps: {problems or 'none'}",
                          f"labels close to another station: {close or 'none'}"])
        Path(spec.out).with_suffix(".txt").write_text(text + "\n")
        print(text)
        return
    for s, panel, shown in zip(insets, page.panels, page.shown):
        key = Path(s.out).stem.split("-")[-1]
        mark, svg_ = inset_panel(key, Path(s.out).read_text(), s.inset_title, s.window[4], panel, shown)
        svg.insert(numbers_at, mark)
        svg.append(svg_)
        under = [g for g in reach if g.intersects(panel)]
        report.append(f"cut-out {s.inset_title}: {'covers ' + str(len(under)) + ' lines or stops' if under else 'covers nothing'}")
    lf = frame_scale * spec.legend_scale
    enlarge = " ".join(([f"translate({page.legend_x:.1f},{page.legend_y:.1f})"] if spec.crop else []) + ([f"scale({lf:.4g})"] if lf != 1 else []))
    enlarge = f' transform="{enlarge}"' if enlarge else ""
    if spec.full_legend:
        svg.append(f'<g id="legend"{enlarge}>{legend_svg}')
        rows, sbahn_row = [], False
    else:
        sbahn_row = sbahn
        svg.append(f'<g id="legend"{enlarge}><rect x="50" y="50" width="640" height="{legend_h}" '
                   'rx="24" fill="#fff"/>'
                   f'<text x="370" y="150" font-size="90" font-weight="700" text-anchor="middle">{S.CITY_TITLE or S.CITY_NAME}</text>'
                   f'<text x="370" y="205" font-size="{title_size:.3g}" text-anchor="middle">{title}</text>'
                   '<path d="M90 232H650" stroke="#000" stroke-width="1.5"/>')
    for k, row in enumerate(rows):
        yy = 280 + 50 * k
        # A row has a sample and a text, and with many tram colours a second pair beside it.
        for dx, (fills, casings, text) in zip((0, 300), [row[:3]] + list(row[3:])):
            if fills:
                w = 70 / len(fills)
                outer, inner = (S.TRAM_CASING_W, S.TRAM_W) if fills in ([S.TRAM_COLOR], [BB_COLOR]) or set(fills) <= set(colored.values()) else (CASING_W, LINE_W)
                if fills == [BUS_COLOR]:
                    outer, inner = BUS_CASING_W, BUS_W
                if frame_scale > 1:
                    outer, inner = outer / frame_scale, inner / frame_scale
                for j, (fill, casing) in enumerate(zip(fills, casings)):
                    svg.append(f'<path d="M{95 + dx + j * w:.1f} {yy}h{w:.1f}" stroke="{casing}" stroke-width="{outer}"/>'
                               f'<path d="M{95 + dx + j * w:.1f} {yy}h{w:.1f}" stroke="{fill}" stroke-width="{inner}"/>')
            svg.append(f'<text x="{185 + dx if fills else 95}" y="{yy + 9}" font-size="26">{escape(text)}</text>')
    if sbahn_row:
        yy = 280 + 50 * len(rows)
        d = f"M95 {yy}h70"
        svg.append(f'<path d="{d}" stroke="#000" stroke-width="{CASING_W}"/><path d="{d}" stroke="{CLOSED_FILL}" '
                   f'stroke-width="{LINE_W}"/><path d="{d}" stroke="#000" stroke-width="{LINE_W}" '
                   f'stroke-dasharray="{CLOSED_DASH}"/><text x="185" y="{yy + 9}" font-size="26">gesperrt (Bauarbeiten)</text>')
    svg.append("</g>")
    km = 200 * S.SCALE_KM * S.PX_PER_M  # a fifth of the bar
    sx, sy = ox + width - 60 * frame_scale - 5 * km, oy + height - 70 * frame_scale
    svg.append('<g id="scale" font-size="' + str(24 * frame_scale) + '" font-weight="700" text-anchor="middle">')
    for k in range(5):
        svg.append(f'<rect x="{sx + k * km:.1f}" y="{sy}" width="{km:.1f}" height="{12 * frame_scale}" '
                   f'fill="{"#000" if k % 2 == 0 else "#fff"}" stroke="#000"/>')
    svg.append(f'<text x="{sx:.1f}" y="{sy - 10 * frame_scale}">0</text><text x="{sx + 2.5 * km:.1f}" y="{sy - 10 * frame_scale}">Kilometer</text>'
               f'<text x="{sx + 5 * km:.1f}" y="{sy - 10 * frame_scale}">{S.SCALE_KM}</text></g>')
    if S.OSM_ONLY or not (names or trams or buses or rapid):  # all from OSM (Graz, 2026-12-19)
        credits = (('Hintergrund, Linien und Haltestellen' if trams and set(trams) <= set(S.NO_LOOPS) else  # Gmunden
                    'Hintergrund, Linien, Haltestellen, Tunnel und Wendeschleifen' if trams else
                    'Hintergrund, Linien, Stationen und Tunnel') +
                   ': © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright')
        # At most as wide as the page (Salzburg on A4 portrait, 2026-12-21: it ran off the edge)
        size = min(20 * frame_scale, (width - 100 * frame_scale) / (font(100, False).getlength(credits) / 1000))
        svg.append(f'<text id="credits" x="{ox + 50 * frame_scale:.6g}" y="{oy + height - 25 * frame_scale:.6g}" '
                   f'font-size="{size:.4g}" fill="#333">{credits}</text></svg>')
    else:
        svg.append(f'<text id="credits" x="{ox + 50 * frame_scale:.6g}" y="{oy + height - 25 * frame_scale:.6g}" font-size="{20 * frame_scale}" fill="#333">'
               + ('Hintergrund, Tunnel, Wendeschleifen und S-Bahn' if trams and sbahn else
                  'Hintergrund, Tunnel und Wendeschleifen' if trams else
                  'Hintergrund, Tunnel, S-Bahn und Wendeschleife' if rapid else 'Hintergrund und Tunnel') +
               ': © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright · '
               + ('U-Bahn und Badner Bahn' if rapid else 'Linien und Stationen') +
               ': Datenquelle: Stadt Wien - https://data.wien.gv.at '
               '(Wiener Linien – Fahrplandaten GTFS Wien), bearbeitet, '
               'CC BY 4.0, https://creativecommons.org/licenses/by/4.0/deed.de</text></svg>')

    if spec.out:
        out = Path(spec.out)
    else:  # a test map
        suffix = f"-{mode}" if len(names) > 1 else ""
        suffix += (f"-tram-{'-'.join(trams)}" if len(trams) < 10 else "-tram-many") if trams else ""
        suffix += "-schnell" if rapid else ""
        suffix += f"-{spec.poster.lower()}" if poster else ""
        suffix += "-farben" if spec.colored else ""
        suffix += (f"-bus-{'-'.join(buses)}" if len(buses) < 10 else "-bus-many") if buses else ""
        suffix += "-hints" if spec.hints else ""
        out = Path("work") / ("-".join(listed).lower() + suffix + ".svg")
    if spec.crop:
        paper = f'width="{page_mm[0]}mm" height="{page_mm[1]}mm"' if page_mm else f'width="{width:.0f}" height="{height:.0f}"'
        svg[0] = re.sub(r'width="[^"]*" height="[^"]*" viewBox="[^"]*"',
                        f'{paper} viewBox="{ox:.1f} {oy:.1f} {width:.1f} {height:.1f}"', svg[0])
        svg[1] = f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{width:.1f}" height="{height:.1f}" fill="{OUTSIDE}"/>'
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(svg))
    print(f"{out}: {width} x {height} px, {out.stat().st_size / 1e6:.1f} MB")
    print("\n".join(report))
    print("shared:", [{k: (round(s), round(e)) for k, (s, e) in r.items()} for r in shared] or "none")
    print("drawn again on top:", redrawn or "none")
    print("several lines:", {s: v["lines"] for s, v in places.items() if len(v["lines"]) > 1} or "none")
    print("overlaps:", problems or "none")
    print("labels close to another station:", close or "none")
    if sbahn:
        print("stations merged with a U-Bahn station of another name:", merged or "none")
