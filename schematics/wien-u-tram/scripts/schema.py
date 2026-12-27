"""The geometry of a transit diagram: corridors with lanes in, each line's path out.

A corridor's lane is an endless straight line beside each piece of the corridor's middle. A line's path
is the list of lanes it runs in, and its bends are where one lane cuts the next: so bundles split,
join and turn without any case of their own. Only where a line changes its lane on the same straight
(allowed in hubs) is a diagonal put in between."""
import json
import math
import tomllib
from pathlib import Path

EPS = 1e-6


def load(path):
    with open(path, "rb") as f:
        layout = tomllib.load(f)
    layout["corridors"] = {c["name"]: c for c in layout["corridors"]}
    layout["hubs"] = {h["name"]: h for h in layout["hubs"]}
    for c in layout["corridors"].values():
        for a, b in zip(c["points"], c["points"][1:]):
            dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
            if min(dx, dy) > EPS and abs(dx - dy) > EPS:
                raise ValueError(f"{c['name']}: {a} to {b} isn't at 0, 45 or 90 degrees")
    return layout


def unit(a, b):
    d = math.dist(a, b)
    return (b[0] - a[0]) / d, (b[1] - a[1]) / d


def right(d):
    """The direction to the right of d (y points down)."""
    return -d[1], d[0]


def lane(corridor, line, pitch):
    """How far to the right of the corridor's middle the line runs."""
    lanes = corridor["lanes"]
    return (lanes.index(line) - (len(lanes) - 1) / 2) * pitch


def place(corridor, at, pitch, lines):
    """For a point on the corridor's middle: the direction there and each line's point beside it."""
    pts = corridor["points"]
    best = None
    for a, b in zip(pts, pts[1:]):
        d = unit(a, b)
        t = (at[0] - a[0]) * d[0] + (at[1] - a[1]) * d[1]
        off = abs((at[0] - a[0]) * d[1] - (at[1] - a[1]) * d[0])
        if -EPS <= t <= math.dist(a, b) + EPS and (best is None or off < best[0]):
            best = off, d
    if best is None or best[0] > .01:
        raise ValueError(f"{corridor['name']}: {at} isn't on its middle")
    d, r = best[1], right(best[1])
    out = {}
    for line in lines:
        o = lane(corridor, line, pitch)
        out[line] = (at[0] + r[0] * o, at[1] + r[1] * o)
    return d, out


def stops(corridor):
    """The corridor's stops along its points: (name, label side, point, lines, {line: only towards})."""
    for row in corridor.get("stops", []):
        n = len(row["names"])
        for i, (name, side) in enumerate(row["names"]):
            t = i / (n - 1) if n > 1 else 0
            at = [row["from"][k] + t * (row["to"][k] - row["from"][k]) for k in (0, 1)]
            lines = row.get("only") or [v for v in corridor["lanes"] if v]
            yield name, side, at, lines, row.get("towards", {})


def terminals(layout, line):
    """The line's first and last stops, of each of its parts, without those from which it goes on out of the city."""
    out = []
    for route, seq in zip(routes(layout, line)[::2], (sequence(layout, line, w) for w in (0, 2))):
        for step, stop, leaves in ((route[0], seq[0], "-"), (route[-1], seq[-1], "")):
            if step[0] == "@" or line not in layout["corridors"][step.lstrip("-")].get("exit", {}).get("to", {}) or step.startswith("-") != bool(leaves):
                out.append(stop[0])
    return out


def back(route):
    """A route the other way round."""
    return [s if s[0] == "@" else s[1:] if s[0] == "-" else "-" + s for s in reversed(route)]


def routes(layout, line):
    """The line's way there and its way back: the same one the other way round, unless "back" gives it.
    A line with a second route ("second", "second_back") has four ways."""
    v = layout["lines"][line]
    out = [v["route"], v.get("back") or back(v["route"])]
    if "second" in v:
        out += [v["second"], v.get("second_back") or back(v["second"])]
    return out


def sequence(layout, line, way=0):
    """The line's stops in order, there (0) or back (1): (name, only towards), hubs included."""
    out = []
    for step in routes(layout, line)[way]:
        if step[0] == "@":
            out.append((step[1:], None))
            continue
        found = [(s[0], s[4].get(line)) for s in stops(layout["corridors"][step.lstrip("-")]) if line in s[3]]
        out += found[::-1] if step[0] == "-" else found
    return out


def lanes_of(layout, line, way=0):
    """The lanes a line runs in: (point, direction, how far right of the middle), where a lane change on
    the same straight happens (the hub's middle, and how far right of or below it), and which straight it is."""
    pitch, out, hub = layout["style"]["pitch"], [], None
    for step in routes(layout, line)[way]:
        if step[0] == "@":
            h = layout["hubs"][step[1:]]
            hub = (*h["at"], h.get("change", {}).get(line, 0), (h.get("radius"), h.get("bend", {}).get(line)))
            continue
        c = layout["corridors"][step.lstrip("-")]
        pts, o = c["points"], lane(c, line, pitch)
        if step[0] == "-":
            pts, o = pts[::-1], -o
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            d = unit(a, b)
            r = right(d)
            straight = c["name"], i if step[0] != "-" else len(pts) - 2 - i
            out.append(((a[0] + r[0] * o, a[1] + r[1] * o), d, o, hub, straight))
            hub = None
    return out


def cut(p, d, q, e):
    """Where the straight through p along d cuts the one through q along e."""
    det = d[0] * e[1] - d[1] * e[0]
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / det
    return p[0] + d[0] * t, p[1] + d[1] * t


def corners(layout, line, way=0):
    """The line's bends, without its two ends: (point, lane before, lane after, the two straights, the hub's radius and the line's own there)."""
    out, last = [], None
    for p, d, o, hub, now in lanes_of(layout, line, way):
        if last is not None:
            q, e, u, before = last
            if abs(d[0] * e[1] - d[1] * e[0]) > EPS:
                out.append((cut(q, e, p, d), u, o, frozenset((before, now)), hub and hub[3]))
            else:
                r = right(d)
                shift = (p[0] - q[0]) * r[0] + (p[1] - q[1]) * r[1]
                if d[0] * e[0] + d[1] * e[1] < 0:
                    raise ValueError(f"line {line} turns back on itself at {p}")
                if abs(shift) < .01:
                    last = p, d, o, now
                    continue
                if hub is None:
                    raise ValueError(f"line {line} changes its lane by {shift:.1f} mm at {p}, outside a hub")
                at = (hub[0] - p[0]) * d[0] + (hub[1] - p[1]) * d[1] + hub[2] * (1 if d[0] + d[1] > 0 else -1)  # the diagonal's middle
                for s, side in ((-1, 0), (1, 1)):
                    k = at + s * abs(shift) / 2
                    out.append(((p[0] + d[0] * k - r[0] * shift * (1 - side), p[1] + d[1] * k - r[1] * shift * (1 - side)), None, None, None, None))
        last = p, d, o, now
    return out


def ends(layout, line, way=0):
    """Where the line starts and stops: beside its first and last stop."""
    out = []
    route = routes(layout, line)[way]
    for step, i in ((route[0], 0), (route[-1], -1)):
        if step[0] == "@":  # it starts in the hub: from the hub's middle (or "start" after it), in the next corridor's lane
            next_ = route[1 if i == 0 else -2]
            step_ = next_.lstrip("-")
            c = layout["corridors"][step_]
            h = layout["hubs"][step[1:]]
            at = h["at"]
            a, b = c["points"][:2] if (next_[0] == "-") == (i == -1) else c["points"][:-3:-1]  # the corridor's end at the hub
            d, r = unit(a, b), right(unit(a, b))
            o = lane(c, line, layout["style"]["pitch"]) * (1 if a == c["points"][0] else -1)
            t = (at[0] - a[0]) * d[0] + (at[1] - a[1]) * d[1] + h.get("start", {}).get(f"{line} {step_}", 0)
            out.append((a[0] + d[0] * t + r[0] * o, a[1] + d[1] * t + r[1] * o))
            continue
        c = layout["corridors"][step.lstrip("-")]
        if line in c.get("exit", {}).get("to", {}) and (step[0] == "-") == (i == 0):  # it leaves the city there, at the end of the corridor's points
            out.append(place(c, c["exit"]["at"], layout["style"]["pitch"], [line])[1][line])
            continue
        on = [s for s in stops(c) if line in s[3]]
        at = on[0 if (step[0] == "-") == (i == -1) else -1][2]
        out.append(place(c, at, layout["style"]["pitch"], [line])[1][line])
    return out


def turn(d, e):
    return math.atan2(d[0] * e[1] - d[1] * e[0], d[0] * e[0] + d[1] * e[1])


def ranks(layout):
    """For each bend (its two straights) the lines that take it, from the inside to the outside."""
    found = {}
    for line in layout["lines"]:
        for way in range(len(routes(layout, line))):
            straights = {v[4]: v[1] for v in lanes_of(layout, line, way)}
            for _, before, after, key, _ in corners(layout, line, way):
                if key:
                    a, b = sorted(key, key=list(straights).index)
                    inside = math.copysign(1, turn(straights[a], straights[b])) * (before + after) / 2
                    found.setdefault(key, {})[line] = inside
    return {k: sorted(v, key=v.get, reverse=True) for k, v in found.items()}


def path(layout, line, way=0):
    """The line as pieces: ("L", end) and ("A", start, end, radius, sweep). Lines that take a bend together
    share its centre: the innermost has the style's radius, each further one a lane more."""
    style = layout["style"]
    if "ranks" not in layout:
        layout["ranks"] = ranks(layout)
    start, end = ends(layout, line, way)
    bends = corners(layout, line, way)
    pts = [start] + [b[0] for b in bends] + [end]
    out = [("M", start)]
    half = [0] * len(pts)
    want = []
    for i in range(1, len(pts) - 1):
        d, e = unit(pts[i - 1], pts[i]), unit(pts[i], pts[i + 1])
        angle = turn(d, e)
        *_, key, hub = bends[i - 1]
        tight, own = hub or (None, None)
        r = own or (tight or style["radius"]) + (layout["ranks"][key].index(line) * style["pitch"] if key else 0)
        want.append((i, d, e, angle, r * math.tan(abs(angle) / 2)))
        half[i] = want[-1][4]
    for i, d, e, angle, t in want:  # no more than the room to the next bend
        for j in (i - 1, i + 1):
            room = math.dist(pts[i], pts[j])
            if half[i] + half[j] > room:
                t = min(t, room * half[i] / (half[i] + half[j]))
        a = pts[i][0] - d[0] * t, pts[i][1] - d[1] * t
        b = pts[i][0] + e[0] * t, pts[i][1] + e[1] * t
        out += [("L", a), ("A", a, b, t / math.tan(abs(angle) / 2), angle)]
    return out + [("L", end)]


def outline(pieces, step=.1):
    """The path as many short straight pieces, for the checks."""
    out = []
    for p in pieces:
        if p[0] in "ML":
            out.append(p[1])
            continue
        _, a, b, r, angle = p
        mx, my, c = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, math.dist(a, b)
        if c < EPS:
            continue
        n = right(unit(a, b))
        h = math.copysign(math.sqrt(max(r * r - c * c / 4, 0)), angle)
        cx, cy = mx + n[0] * h, my + n[1] * h
        t0 = math.atan2(a[1] - cy, a[0] - cx)
        k = max(2, int(abs(angle) / step))
        out += [(cx + r * math.cos(t0 + angle * i / k), cy + r * math.sin(t0 + angle * i / k)) for i in range(1, k + 1)]
    return out


def one_way(layout):
    """Where lines run in one direction only: {(corridor, line): 1 along its points, -1 against them}."""
    used = {}
    for line in layout["lines"]:
        for route in routes(layout, line):
            for s in route:
                if s[0] != "@":
                    used.setdefault((s.lstrip("-"), line), set()).add(-1 if s[0] == "-" else 1)
    return {k: v.pop() for k, v in used.items() if len(v) == 1}


def compare(layout, folder):
    """Each line's stops against OSM's, both ways: a list of differences (empty: the same).
    Stops in the layout's osm_lacks are left out of the layout's side, and those in osm_swapped are
    turned round on OSM's."""
    out = []
    for line in layout["lines"]:
        data = json.loads((Path(folder) / f"{line}.json").read_text())["directions"]
        ways = [sequence(layout, line, w) for w in range(len(routes(layout, line)))]
        met, longer = [], set()
        for v in layout.get("osm_lacks", []):
            if v["line"] == line:
                ways = [[s for s in w if s[0] != v["stop"]] if v.get("towards", w[-1][0]) == w[-1][0] else w for w in ways]
        for d in data.values():
            names = [layout.get("alias", {}).get(line, {}).get(s["name"], s["name"]) for s in d["stops"]]
            names = [n for i, n in enumerate(names) if i == 0 or n != names[i - 1]]  # an end with two platforms
            for v in layout.get("osm_shorter", []):
                if v["line"] == line and v["end"] in (names[0], names[-1]):
                    names = names + v["on"] if names[-1] == v["end"] else v["on"][::-1] + names
                    longer.add(v["end"])
            for v in layout.get("osm_swapped", []):
                if (v["line"], v["towards"]) == (line, names[-1]):
                    i = names.index(v["stops"][0])
                    if names[i:i + 2] != v["stops"]:
                        out.append(f"line {line} to {names[-1]}: OSM no longer has {v['stops']} swapped")
                    else:
                        names[i:i + 2] = v["stops"][::-1]
            same = [[n for n, towards in w if towards in (None, names[-1])] for w in ways if (w[0][0], w[-1][0]) == (names[0], names[-1])]
            if not same:
                out.append(f"line {line}: no way from {names[0]} to {names[-1]}")
                continue
            mine = min(same, key=lambda w: (w != names, len(set(w) ^ set(names))))  # of two routes, the one meant
            met.append(mine)
            if mine != names:
                out.append(f"line {line} to {names[-1]}: missing {[n for n in names if n not in mine]}, "
                           f"too many {[n for n in mine if n not in names]}" + (", other order" if set(mine) == set(names) else ""))
        out += [f"line {line}: OSM no longer has {v['end']} as an end" for v in layout.get("osm_shorter", [])
                if v["line"] == line and v["end"] not in longer]
        for w in ways:
            if [n for n, towards in w if towards in (None, w[-1][0])] not in met:
                out.append(f"line {line}: OSM has no way from {w[0][0]} to {w[-1][0]}")
    return out
