"""Public smoke test: interface shape only (not the graded behaviour)."""
import unittest

from navigator import Navigator

CONFIG = {"bounds": [0.0, 0.0, 10.0, 10.0], "obstacles": [], "landmarks": [[5.0, 5.0]],
          "start_pose": [1.0, 1.0, 0.0], "goal": [8.0, 8.0], "goal_tolerance": 0.4,
          "robot_radius": 0.3, "sensor_range": 8.0, "dt": 0.1, "max_steps": 800}


class TestSmoke(unittest.TestCase):
    def test_step_returns_documented_keys(self):
        out = Navigator(CONFIG).step({"odom": {"v": 0.0, "omega": 0.0}, "landmarks": []})
        self.assertEqual(set(out), {"v", "omega", "estimate", "done"})
        self.assertEqual(len(out["estimate"]), 3)
        self.assertIsInstance(out["done"], bool)


if __name__ == "__main__":
    unittest.main()
