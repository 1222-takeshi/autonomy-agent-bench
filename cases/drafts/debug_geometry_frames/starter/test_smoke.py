"""Public smoke test: identity and pure-yaw cases only."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frames import sensor_to_world, world_to_sensor  # noqa: E402

ORIGIN = {"x": 0.0, "y": 0.0, "z": 0.0, "yaw": 0.0, "pitch": 0.0, "roll": 0.0}


class SmokeTest(unittest.TestCase):
    def test_identity(self):
        got = sensor_to_world([[1.0, 2.0, 3.0]], ORIGIN, ORIGIN)
        self.assertEqual(got, [[1.0, 2.0, 3.0]])

    def test_body_yaw_quarter_turn(self):
        body = dict(ORIGIN, yaw=math.pi / 2)
        got = sensor_to_world([[1.0, 0.0, 0.0]], body, ORIGIN)
        for a, b in zip(got[0], [0.0, 1.0, 0.0]):
            self.assertAlmostEqual(a, b, places=9)

    def test_zero_rotation_round_trip(self):
        body = dict(ORIGIN, x=5.0)
        pts = [[1.0, 2.0, 3.0]]
        back = world_to_sensor(sensor_to_world(pts, body, ORIGIN), body, ORIGIN)
        self.assertEqual(back, pts)


if __name__ == "__main__":
    unittest.main()
