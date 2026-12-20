"""Run build_map.py for the colour poster up to own_tracks() and save its arguments to
work/own/own_input.pkl, for pair.py and twice.py (about 1.5 min, once).
Usage: python3 -I scripts/tools/own/capture.py"""
import importlib.util
import pickle
import sys

spec = importlib.util.spec_from_file_location("bm", "scripts/build_map.py")
bm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bm)


def grab(*args):
    pickle.dump(args, open("work/own/own_input.pkl", "wb"))
    sys.exit(0)


sys.modules["transit.steps.trams"].own_tracks = grab  # tram_routes() calls it there
sys.argv = ["build_map.py", "u-s-tram-wien-a1-farben", "assets/osm/2026-12-01"]
bm.main()
