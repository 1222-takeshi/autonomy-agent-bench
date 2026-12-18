"""Public smoke test: interface shape only (not the graded behaviour)."""
import unittest

from mpc import SamplingMPC
from sim2d import Pose


class TestSmoke(unittest.TestCase):
    def test_compute_returns_triple(self):
        mpc = SamplingMPC([(0.0, 0.0), (10.0, 0.0)], obstacles=[(5.0, 1.0, 0.4)])
        speed, steer, reached = mpc.compute(Pose(0.0, 0.0, 0.0), 0.0)
        self.assertIsInstance(float(speed), float)
        self.assertIsInstance(float(steer), float)
        self.assertIsInstance(bool(reached), bool)

    def test_constructor_accepts_documented_arguments(self):
        SamplingMPC([(0.0, 0.0), (1.0, 0.0)], (), wheelbase=2.0, dt=0.1, horizon=8,
                    max_speed=2.0, max_steer=0.5, max_steer_rate=1.0,
                    goal_tolerance=0.3, robot_radius=0.3)


if __name__ == "__main__":
    unittest.main()
