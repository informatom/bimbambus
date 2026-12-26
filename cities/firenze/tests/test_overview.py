"""Sheet 0, the overview: what a look at the picture may miss."""
import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_overview as overview  # noqa: E402
from transit.settings import TO_M  # noqa: E402

DATA = json.loads((ROOT / "assets/walks/0.json").read_text())
OSM = ROOT / DATA["osm"]


class Overview(unittest.TestCase):
    def test_only_shared_paths_are_striped(self):
        a = LineString([(0, 0), (40, 0)])
        self.assertTrue(overview.shared(LineString([(20, -10), (20, 10)]), a).is_empty)  # a crossing
        along = overview.shared(LineString([(10, 10), (10, .1), (30, .1), (30, 10)]), a)
        self.assertAlmostEqual(along.length, 20, delta=1.5)

    def test_no_tram_stop_under_a_panel_or_off_the_map(self):
        svg = (ROOT / "output/firenze-0-a4.svg").read_text()
        import re
        panels = [tuple(map(float, m)) for m in re.findall(r'<g id="(?:legend|region)"><rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)]
        self.assertEqual(len(panels), 2)
        k, (cx, cy) = 1000 / DATA["scale"], TO_M.transform(*DATA["centre"])
        stops = overview.stops_of(OSM, "tram_routes", DATA["trams"])
        self.assertGreater(len(stops), 35)
        for name, at in stops.items():
            x, y = np.mean(at, axis=0)
            x, y = 148.5 + (x - cx) * k, 86.5 - (y - cy) * k
            self.assertTrue(9 < x < 288 and 9 < y < 164, name)
            self.assertFalse(any(a - 1 < x < a + w + 1 and b - 1 < y < b + h + 1 for a, b, w, h in panels), name)

    def test_the_trains_of_the_day_trips_pass_their_towns(self):
        towns = {n: Point(TO_M.transform(lon, lat)) for n, lat, lon in DATA["region"]["names"]}
        hub = DATA["region"]["hub"]
        for trip, names in zip(DATA["region"]["trips"], (("Prato", "Pistoia", "Serravalle", "Montecatini"), ("Empoli", "Pisa", "Livorno"))):
            places = [hub[1:], *trip["via"], trip["to"], trip["end"]]
            line = overview.railway(OSM, [TO_M.transform(lon, lat) for lat, lon in places])
            for n in names:
                self.assertLess(line.distance(towns[n]), 1000, n)
            direct = math.dist(*(TO_M.transform(p[1], p[0]) for p in (places[0], places[-1])))
            self.assertLess(line.length, 1.6 * direct)


if __name__ == "__main__":
    unittest.main()
