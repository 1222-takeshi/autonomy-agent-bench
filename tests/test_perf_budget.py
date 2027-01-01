import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bench.perf_budget import evaluate


class PerfBudgetTests(unittest.TestCase):
    def test_pass_and_inclusive_boundary(self):
        result = evaluate({"correctness": True, "cpu_time_s": 2, "calibration_time_s": 1,
                           "p95_s": 1, "p99_s": 2, "max_s": 3, "peak_rss_kib": 100},
                          {"calibrated_cpu_ratio": 2, "p95_s": 1, "p99_s": 2,
                           "max_s": 3, "peak_rss_kib": 100})
        self.assertEqual(result["status"], "pass")

    def test_correctness_failure_cannot_be_overridden(self):
        self.assertEqual(evaluate({"correctness": False, "cpu_time_s": 1},
                                  {"cpu_time_s": 10})["status"], "fail")

    def test_each_budget_fails(self):
        for name in ("cpu_time_s", "p95_s", "p99_s", "max_s", "peak_rss_kib"):
            with self.subTest(name=name):
                result = evaluate({"correctness": True, name: 3}, {name: 2})
                self.assertEqual(result["status"], "fail")
                self.assertEqual(result["metrics"][name]["status"], "fail")

    def test_calibration_cancels_common_slowdown(self):
        for scale in (0.1, 1, 100):
            result = evaluate({"correctness": True, "cpu_time_s": 2 * scale,
                               "calibration_time_s": scale}, {"calibrated_cpu_ratio": 3})
            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["metrics"]["calibrated_cpu_ratio"]["value"], 2)

    def test_invalid_numbers(self):
        for value in (0, -1, True, None, "1", math.inf, -math.inf, math.nan, 10**1000):
            for side in ("metrics", "budgets"):
                with self.subTest(value=str(value), side=side):
                    metrics = {"correctness": True, "cpu_time_s": 1}
                    budgets = {"cpu_time_s": 1}
                    (metrics if side == "metrics" else budgets)["cpu_time_s"] = value
                    self.assertEqual(evaluate(metrics, budgets)["status"], "invalid_metric")

    def test_schema_and_missing_measurements(self):
        for metrics, budgets in (([], {}), ({}, {"cpu_time_s": 1}),
                                 ({"correctness": 1}, {"cpu_time_s": 1}),
                                 ({"correctness": True}, {}),
                                 ({"correctness": True, "unknown": 2}, {"cpu_time_s": 1}),
                                 ({"correctness": True}, {"unknown": 1}),
                                 ({"correctness": True}, {"cpu_time_s": 1}),
                                 ({"correctness": True, "cpu_time_s": 1},
                                  {"calibrated_cpu_ratio": 1})):
            with self.subTest(metrics=metrics, budgets=budgets):
                self.assertEqual(evaluate(metrics, budgets)["status"], "invalid_metric")

    def test_latency_order_and_overflow(self):
        self.assertEqual(evaluate({"correctness": True, "p95_s": 3, "p99_s": 2},
                                  {"p99_s": 4})["status"], "invalid_metric")
        self.assertEqual(evaluate({"correctness": True, "cpu_time_s": 1e308,
                                   "calibration_time_s": 1e-308},
                                  {"calibrated_cpu_ratio": 2})["status"], "invalid_metric")

    def test_cli_output_and_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            metrics, budgets, out = (root / name for name in ("metrics.json", "budgets.json", "out.json"))
            metrics.write_text('{"correctness":true,"cpu_time_s":1}')
            budgets.write_text('{"cpu_time_s":2}')
            argv = [sys.executable, "-m", "bench.perf_budget", "--metrics", str(metrics),
                    "--budgets", str(budgets), "--out", str(out)]
            self.assertEqual(subprocess.run(argv, capture_output=True).returncode, 0)
            self.assertEqual(json.loads(out.read_text())["status"], "pass")
            for text in ('{"correctness":true,"cpu_time_s":NaN}',
                         '{"correctness":true,"cpu_time_s":1,"cpu_time_s":2}', 'invalid'):
                metrics.write_text(text)
                self.assertEqual(subprocess.run(argv, capture_output=True).returncode, 2)
                self.assertEqual(json.loads(out.read_text())["status"], "invalid_metric")

    def test_cli_output_write_failure_prints_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            metrics, budgets = root / "metrics.json", root / "budgets.json"
            metrics.write_text('{"correctness":true,"cpu_time_s":1}')
            budgets.write_text('{"cpu_time_s":2}')
            for out in (root / "missing" / "out.json", root):
                with self.subTest(out=out):
                    process = subprocess.run([sys.executable, "-m", "bench.perf_budget",
                        "--metrics", str(metrics), "--budgets", str(budgets),
                        "--out", str(out)], capture_output=True, text=True)
                    self.assertEqual(process.returncode, 3)
                    self.assertEqual(json.loads(process.stdout), evaluate(
                        json.loads(metrics.read_text()), json.loads(budgets.read_text())))
                    self.assertIn("could not write", process.stderr)
                    self.assertNotIn("Traceback", process.stderr)
