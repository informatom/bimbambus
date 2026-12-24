"""Every step of the quick maps (tests/steps.py, QUICK) against the saved fingerprints.

A failure names the first step that changed and its fields. If the change was meant, look at the
map, then save the new fingerprints: python3 -I tests/steps.py update."""
import unittest

from tests import steps


class Steps(unittest.TestCase):
    def test_quick_maps(self):
        for name in steps.QUICK:
            with self.subTest(name):
                diff = steps.compare(name, steps.record(name))
                self.assertEqual(diff, [], f"{name} changed:\n  " + "\n  ".join(diff))


if __name__ == "__main__":
    unittest.main()
