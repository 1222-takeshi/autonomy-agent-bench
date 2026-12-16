"""Public smoke test: ordered inserts and a mid-interval lookup only."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from time_tf import PoseBuffer, stamp_to_ns  # noqa: E402


class SmokeTest(unittest.TestCase):
    def test_small_stamp(self):
        self.assertEqual(stamp_to_ns(2, 500), 2_000_000_500)

    def test_midpoint_interpolation(self):
        buf = PoseBuffer(10**9)
        buf.insert(0, 0.0, 0.0, 0.0)
        buf.insert(100, 2.0, 4.0, 0.5)
        x, y, yaw = buf.lookup(50)
        self.assertAlmostEqual(x, 1.0)
        self.assertAlmostEqual(y, 2.0)
        self.assertAlmostEqual(yaw, 0.25)

    def test_outside_raises(self):
        buf = PoseBuffer(10**9)
        buf.insert(10, 0.0, 0.0, 0.0)
        buf.insert(20, 0.0, 0.0, 0.0)
        with self.assertRaises(LookupError):
            buf.lookup(5)


if __name__ == "__main__":
    unittest.main()
