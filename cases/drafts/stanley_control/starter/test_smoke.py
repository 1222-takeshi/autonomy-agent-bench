"""Public smoke test: interface shape only (not the graded behaviour)."""
import unittest

from sim2d import Pose
from stanley import StanleyController


class TestSmoke(unittest.TestCase):
    def test_command_returns_triple(self):
        controller = StanleyController([(0.0, 0.0), (5.0, 0.0)])
        speed, steer, reached = controller.command(Pose(0.0, 0.0, 0.0), 0.0)
        self.assertIsInstance(float(speed), float)
        self.assertIsInstance(float(steer), float)
        self.assertIsInstance(bool(reached), bool)

    def test_constructor_accepts_documented_arguments(self):
        StanleyController([(0.0, 0.0), (1.0, 1.0)], wheelbase=2.0, gain=0.8, softening=0.2,
                          speed=1.0, max_steer=0.4, goal_tolerance=0.2)


if __name__ == "__main__":
    unittest.main()
