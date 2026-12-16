"""own_tracks() on only the given lines (from the input capture.py saved): their
stretches, the sides each line recorded, and where they cross.
Usage: python3 -I scripts/tools/own/pair.py 5 O [--at x y radius] [--dbg]"""
import importlib.util, inspect, pickle, sys


def patch(src, old, new):
    assert old in src, f"own_tracks() changed; update this patch: {old[:60]!r}"
    return src.replace(old, new)


from itertools import combinations
spec = importlib.util.spec_from_file_location("bm", "scripts/build_map.py"); bm = importlib.util.module_from_spec(spec); spec.loader.exec_module(bm)
own = inspect.getmodule(bm.own_tracks)  # transit.own: the patched copy runs with its names
own.S.PX_PER_M *= bm.POSTERS["A1"][1]  # as main() sets it for the poster
src = patch(inspect.getsource(bm.own_tracks),
    "    return moved, new_flags, beside, together, stop_points, twice",
    "    return moved, new_flags, beside, together, stop_points, twice, runs")
src = patch(src, """        da, db = leaving(a, b, v, ahead), leaving(b, a, v, ahead)  # one of them ends here""", """        if {a, b} == DBG:
            print("DBG", a, "sees", b, "at", XY[v].round(), "piece", owner[v][1], "pos", round(CUM[v]), "ahead", ahead.round(2),
                  "lat", round(near[v][b][4], 1), "b piece", near[v][b][0],
                  "leave a", leaving(a, b, v, ahead), "leave b", leaving(b, a, v, ahead))
        da, db = leaving(a, b, v, ahead), leaving(b, a, v, ahead)  # one of them ends here""")
ns = dict(vars(own)); ns["DBG"] = set(sys.argv[1:3]) if "--dbg" in sys.argv else set()
exec(src, ns)
tram_lines, tram_flags, order, metros = pickle.load(open("work/own/own_input.pkl", "rb"))
lines = [n for n in order if n in sys.argv[1:]]
moved, _, _, _, _, twice, runs = ns["own_tracks"]({n: tram_lines[n] for n in lines}, {n: tram_flags[n] for n in lines},
                                                 lines, metros)
for a, b in combinations(lines, 2):
    pts = []
    for _, ga in moved[a]:
        for _, gb in moved[b]:
            x = ga.intersection(gb)
            pts += [] if x.is_empty else [(round(c.x), round(c.y)) for c in getattr(x, "geoms", [x])]
    print(f"{a}/{b} cross at {pts}")
    for key in ((a, b), (b, a)):
        print("  runs", key, [(k, round(p0), round(p1), s0, s1, round(sw)) for k, p0, p1, s0, s1, sw in runs.get(key, [])])
print("cross twice:", twice or "none")

# A quick picture of the moved lines around a point: pair.py 5 O --at x y radius
if "--at" in sys.argv:
    i = sys.argv.index("--at")
    cx, cy, r = map(float, sys.argv[i + 1:i + 4])
    colours = ["#e15759", "#4e79a7", "#59a14f", "#f28e2b", "#b07aa1"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="900" viewBox="{cx - r} {-cy - r} {2 * r} {2 * r}">'
           f'<rect x="{cx - r}" y="{-cy - r}" width="{2 * r}" height="{2 * r}" fill="#fff"/>']
    for n, c in zip(lines, colours):
        for _, g in moved[n]:
            pts = " ".join(f"{x:.1f},{-y:.1f}" for x, y in g.coords)
            out.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="{r / 120:.2f}"/>')
        out.append(f'<text x="{cx - r + r * 0.05}" y="{-cy - r + r * 0.1 * (1 + lines.index(n))}" font-size="{r / 12:.1f}" fill="{c}">{n}</text>')
    open("work/own/pair.svg", "w").write("\n".join(out) + "</svg>")
