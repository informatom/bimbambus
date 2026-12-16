"""Run only own_tracks() on the saved input (capture.py) and list pairs of lines that
cross twice: where, and the sides each line recorded for their stretches (about 30 s).
Usage: python3 -I scripts/tools/own/twice.py [lines to show, e.g. 9 44]"""
import importlib.util, inspect, pickle, sys


def patch(src, old, new):
    assert old in src, f"own_tracks() changed; update this patch: {old[:60]!r}"
    return src.replace(old, new)


from itertools import combinations
import numpy as np
spec = importlib.util.spec_from_file_location("bm", "scripts/build_map.py"); bm = importlib.util.module_from_spec(spec); spec.loader.exec_module(bm)
own = inspect.getmodule(bm.own_tracks)  # transit.own: the patched copy runs with its names
own.S.PX_PER_M *= bm.POSTERS["A1"][1]  # as main() sets it for the poster
src = inspect.getsource(bm.own_tracks)
src = patch(src, "    return moved, new_flags, beside, together, stop_points, twice",
                  "    return moved, new_flags, beside, together, stop_points, twice, runs")
ns = dict(vars(own))
exec(src, ns)
args = pickle.load(open("work/own/own_input.pkl", "rb"))
moved, flags, beside, together, stop_points, twice, runs = ns["own_tracks"](*args)
only = set(sys.argv[1:])
print(len(twice), "pairs:", twice)
for item in twice:
    a, b = item.split(" ")[0].split("/")
    if only and not ({a, b} & only):
        continue
    pts = []
    for ka, (_, ga) in enumerate(moved[a]):
        for kb, (_, gb) in enumerate(moved[b]):
            x = ga.intersection(gb)
            for c in [] if x.is_empty else [c.centroid for c in getattr(x, "geoms", [x])]:
                pts.append((ka, round(ga.project(c)), kb, round(gb.project(c)), round(c.x), round(c.y)))
    print(f"{a}/{b}: crossings (piece, pos on {a}, piece, pos on {b}, x, y): {pts}")
    for key in ((a, b), (b, a)):
        print("   runs", key, [(k, round(p0), round(p1), s0, s1, round(sw)) for k, p0, p1, s0, s1, sw in runs.get(key, [])])
