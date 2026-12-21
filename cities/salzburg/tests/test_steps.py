"""Every step of the quick maps (tests/steps.py, QUICK) against the saved fingerprints. About 40 s (places-a1 alone 19 s).

A failure names the first step that changed and its fields. If the change was meant, look at the
map, then save the new fingerprints: python3 -I tests/steps.py update."""
import unittest

from tests import steps


class Steps(unittest.TestCase):
    def check(self, name):
        diff = steps.compare(name, steps.record(name))
        self.assertEqual(diff, [], f"{name} changed:\n  " + "\n  ".join(diff))

    def test_s_graz(self):  # Graz: another city, from the same code (2026-12-19)
        self.check("s-graz-a4")

    def test_s_tram_graz(self):  # Graz trams: from OSM, green, with line numbers, portrait A2 (2026-12-19)
        self.check("s-tram-graz-a2")

    def test_places_a1(self):
        """The bus map's rules with some of its buses, at the places of its rules (steps.PLACES_BUSES)."""
        self.check("places-a1")


if __name__ == "__main__":
    unittest.main()
