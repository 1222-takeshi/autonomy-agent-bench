"""Public smoke test: interface shape only (not the graded behaviour)."""
import unittest

from pure_pursuit import PurePursuit
from sim2d import Pose


class TestSmoke(unittest.TestCase):
    def test_command_returns_triple(self):
        tracker = PurePursuit([(0.0, 0.0), (5.0, 0.0)])
        v, omega, reached = tracker.command(Pose(0.0, 0.0, 0.0))
        self.assertIsInstance(float(v), float)
        self.assertIsInstance(float(omega), float)
        self.assertIsInstance(bool(reached), bool)

    def test_constructor_accepts_documented_arguments(self):
        PurePursuit([(0.0, 0.0), (1.0, 1.0)], lookahead=0.8, speed=1.0,
                    max_omega=1.2, goal_tolerance=0.2)


if __name__ == "__main__":
    unittest.main()
