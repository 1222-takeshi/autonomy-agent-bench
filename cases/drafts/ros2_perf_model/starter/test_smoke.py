"""Public smoke test: one lightly loaded callback; no queueing involved."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pipeline_model import simulate  # noqa: E402

SPEC = {
    "duration_us": 300,
    "sources": [{"topic": "raw", "period_us": 100}],
    "callbacks": [{"name": "a", "topic": "raw", "depth": 1, "cost_us": 30, "publishes": None}],
}


class SmokeTest(unittest.TestCase):
    def test_light_load(self):
        got = simulate(SPEC)
        self.assertEqual(got["published_count"], 3)
        self.assertEqual(got["completed_count"], 3)
        self.assertEqual(got["dropped_count"], 0)
        self.assertAlmostEqual(got["latency_mean_ms"], 0.03)
        self.assertAlmostEqual(got["cpu_utilization_ratio"], 0.3)


if __name__ == "__main__":
    unittest.main()
