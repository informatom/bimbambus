"""Every step of the quick maps (tests/steps.py, QUICK) against the saved fingerprints. About 80 s (places-a1 alone 57 s).

A failure names the first step that changed and its fields. If the change was meant, look at the
map, then save the new fingerprints: python3 -I tests/steps.py update."""
import unittest

from tests import steps


class Steps(unittest.TestCase):
    def check(self, name):
        diff = steps.compare(name, steps.record(name))
        self.assertEqual(diff, [], f"{name} changed:\n  " + "\n  ".join(diff))

    def test_ubahn(self):
        self.check("ubahn")

    def test_trams_a3(self):
        self.check("trams-a3")

    def test_places_a1(self):
        """The red A1 poster's rules, with buses, where the Graz rules broke Vienna (steps.PLACES_TRAMS)."""
        self.check("places-a1")


if __name__ == "__main__":
    unittest.main()
