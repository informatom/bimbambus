"""Fingerprints of every step of a map build (see build() in scripts/build_map.py), to find which
step a change touched without comparing whole maps.

After each step it records a hash of each field of the step's result, of the context's fields, and
of the SVG so far. tests/data/steps-<map>.json holds the fingerprints of the last approved build;
test_steps.py compares a new build with them.

    python3 -I tests/steps.py check [MAP ...]    # compare, and say which step and field changed first
    python3 -I tests/steps.py update [MAP ...]   # save new fingerprints, after a change you meant

MAP is a name from MAPS in build_map.py, trams-a3 (Vienna's A3 tram test map, a leftover here) or
places-a1 (the bus map's rules with some of its buses, at the places of its rules; see PLACES_BUSES).
Without MAP: the quick ones (QUICK). The maps are written to work/test-<map>.svg, never to output/.
"""
import contextlib
import dataclasses
import hashlib
import importlib.util
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import shapely  # noqa: E402

OSM = "assets/osm/graz-2026-12-19"
OSM_OF = {}  # maps with another OSM folder (none: Vienna has its own folder, ../wien, since 2026-12-20)
QUICK = ["s-graz-a4", "s-tram-graz-a2", "places-a1"]  # about 5 s, 12 s and (to be measured) places-a1

# places-a1 (user, 2026-12-20): the quick maps have no buses, so the rules found on the bus map were
# only checked by its slow build. This map has the bus map's rules (A1 portrait, extra height below,
# line numbers, legend, cropped page), all trams and the buses at the places of those rules:
# Jakominiplatz as a hub for bus ends (32, 33, 34, 40), exits only sharing a label within one kind
# (32 nach Seiersberg, 78 nach Gedersberg), buses over the tram tunnel east of Hauptbahnhof and a
# badge row there (52, 52Z), a bus tunnel from OSM (62 at Schwarzer Weg) and level crossings, S-Bahn
# on top (31, 65, 74). It isn't a real map: its fingerprints only show that something changed there.
PLACES_TRAMS = tuple("1 3 4 5 6 7 16 17 23".split())
PLACES_BUSES = ("31", "32", "33", "34", "40", "52", "52Z", "62", "65", "74", "78")
DATA = ROOT / "tests" / "data"


def build_map():
    spec = importlib.util.spec_from_file_location("build_map", ROOT / "scripts" / "build_map.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plain(v, seen=None):
    """A value as plain data that hashes the same in every run: geometries as WKB, numbers as
    they are, sets sorted, functions and spatial indexes by their kind only."""
    seen = seen if seen is not None else set()
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, np.generic):
        return plain(v.item(), seen)
    if isinstance(v, np.ndarray):
        return ["ndarray", str(v.dtype), list(v.shape), hashlib.sha256(np.ascontiguousarray(v).tobytes()).hexdigest()]
    if isinstance(v, shapely.Geometry):
        return ["geom", hashlib.sha256(shapely.to_wkb(v, hex=False)).hexdigest()]
    if isinstance(v, dict):
        return ["dict"] + [[plain(k, seen), plain(x, seen)] for k, x in v.items()]
    if isinstance(v, (list, tuple)):
        return [type(v).__name__] + [plain(x, seen) for x in v]
    if isinstance(v, (set, frozenset)):
        return ["set"] + sorted((plain(x, seen) for x in v), key=lambda x: json.dumps(x, sort_keys=True))
    if callable(v) and not hasattr(v, "__dict__") or type(v).__name__ in ("function", "method", "builtin_function_or_method"):
        return ["function", getattr(v, "__name__", type(v).__name__)]
    if id(v) in seen:
        return ["seen", type(v).__name__]
    seen.add(id(v))
    if type(v).__name__ in ("cKDTree", "STRtree", "Transformer"):  # built from data recorded elsewhere
        return [type(v).__name__]
    if hasattr(v, "__dict__"):
        return [type(v).__name__] + [[k, plain(x, seen)] for k, x in sorted(vars(v).items())]
    return [type(v).__name__, repr(v)]


def digest(v):
    return hashlib.sha256(json.dumps(plain(v), sort_keys=True).encode()).hexdigest()[:16]


def spec_of(bm, name):
    if name == "trams-a3":
        spec, osm = bm.parse_args(["U1,U3,U2,U4,U6", OSM, "parallel", "1,2,71,D"])
    elif name == "places-a1":
        spec, osm = bm.Spec(city="graz", metro=(), trams=PLACES_TRAMS, sbahn=True, poster="A1-hoch",
                            buses=PLACES_BUSES, hints=True, full_legend=True, crop=True, paper_down=True), Path(OSM)
    else:
        spec, osm = bm.MAPS[name], Path(OSM_OF.get(name, OSM))
    return dataclasses.replace(spec, out=f"work/test-{name}.svg"), osm


def record(name):
    """Build the map and return {step: {"svg": hash, "ctx": {field: hash}, "result": {field: hash}}}."""
    bm = build_map()
    from transit import settings as S
    saved = {k: getattr(S, k) for k in S.PER_MAP}  # setup() scales them for posters
    steps = {}

    def after(step, result, ctx):
        steps[step] = {"svg": digest(ctx.svg),
                       "ctx": {k: digest(dataclasses.replace(v, out=None) if k == "spec" else v)  # not where it's written
                               for k, v in sorted(vars(ctx).items()) if k != "svg"},
                       "result": {k: digest(v) for k, v in sorted(vars(result).items())} if result is not None else {}}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            bm.build(*spec_of(bm, name), after=after)
    finally:
        for k, v in saved.items():
            setattr(S, k, v)
    return steps


def compare(name, steps):
    """The differences from the saved fingerprints, first step first; [] if none."""
    path = DATA / f"steps-{name}.json"
    if not path.exists():
        return [f"no saved fingerprints for {name}: run python3 -I tests/steps.py update {name}"]
    old = json.loads(path.read_text())
    out = []
    for step in list(old) + [s for s in steps if s not in old]:
        a, b = old.get(step), steps.get(step)
        if a is None or b is None:
            out.append(f"{step}: {'new step' if a is None else 'missing'}")
            continue
        fields = [f"result.{k}" for k in sorted(set(a["result"]) | set(b["result"])) if a["result"].get(k) != b["result"].get(k)]
        fields += [f"ctx.{k}" for k in sorted(set(a["ctx"]) | set(b["ctx"])) if a["ctx"].get(k) != b["ctx"].get(k)]
        if a["svg"] != b["svg"]:
            fields.append("svg")
        if fields:
            out.append(f"{step}: {', '.join(fields)}")
    return out


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("check", "update"):
        sys.exit(__doc__)
    names = sys.argv[2:] or QUICK
    failed = False
    for name in names:
        steps = record(name)
        if sys.argv[1] == "update":
            DATA.mkdir(exist_ok=True)
            (DATA / f"steps-{name}.json").write_text(json.dumps(steps, indent=1) + "\n")
            print(f"{name}: saved {len(steps)} steps")
        else:
            diff = compare(name, steps)
            failed |= bool(diff)
            print(f"{name}: " + ("same in all steps" if not diff else "changed\n  " + "\n  ".join(diff)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
