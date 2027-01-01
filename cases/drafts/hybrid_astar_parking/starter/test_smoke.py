"""Public smoke test: interface shape only (not the graded behaviour)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from planner import plan  # noqa: E402

SCENARIO = {
    "grid": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
    "cell_size_m": 0.5,
    "start": [0.5, 0.5, 0.0],
    "goal": [1.0, 1.0, 0.0],
    "vehicle_length_m": 1.0,
    "vehicle_width_m": 0.5,
    "wheelbase_m": 0.8,
    "step_m": 0.25,
    "steering_angles_rad": [-0.4, 0.0, 0.4],
    "goal_tolerance_m": 0.2,
    "goal_heading_tolerance_rad": 0.1,
    "max_expansions": 100,
}


class TestSmoke(unittest.TestCase):
    def test_plan_returns_list_or_none(self):
        result = plan(dict(SCENARIO))
        self.assertTrue(result is None or isinstance(result, list))

    def test_accepts_documented_scenario_fields(self):
        data = dict(SCENARIO)
        data["max_expansions"] = 0
        result = plan(data)
        self.assertTrue(result is None or isinstance(result, list))


if __name__ == "__main__":
    unittest.main()
