"""Public smoke test: interface and a trivial flat-terrain case only."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slope_occlusion import visible_cells  # noqa: E402


class SmokeTest(unittest.TestCase):
    def test_flat_terrain_range_limited(self):
        flat = [[0.0] * 3 for _ in range(3)]
        got = visible_cells(flat, 1.0, (0, 0), 1.0, 0.0, 1.0)
        self.assertEqual(got, [(0, 0), (0, 1), (1, 0)])

    def test_returns_list_of_tuples(self):
        got = visible_cells([[0.0]], 1.0, (0, 0), 0.0, 0.0, 0.0)
        self.assertEqual(got, [(0, 0)])


if __name__ == "__main__":
    unittest.main()
