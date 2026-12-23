"""Integrity of the public stanley_control draft materials (no grading checks)."""
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

CASE = Path(__file__).resolve().parents[1] / "cases" / "drafts" / "stanley_control"
META = json.loads((CASE / "meta" / "meta.json").read_text(encoding="utf-8"))


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, CASE / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up by name
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


GEN = _load("stanley_generate", "generator/generate.py")
SIM = _load("stanley_sim2d", "starter/sim2d.py")


class StanleyDraftTest(unittest.TestCase):
    def test_recorded_hashes_match(self):
        recorded = dict(META["file_sha256"])
        recorded.update({s["path"]: s["sha256"] for s in META["samples"]})
        for relative, digest in recorded.items():
            with self.subTest(relative):
                self.assertEqual(hashlib.sha256((CASE / relative).read_bytes()).hexdigest(), digest)

    def test_samples_regenerate_byte_for_byte(self):
        for sample in META["samples"]:
            with self.subTest(sample["seed"]):
                text = GEN.render(GEN.make_scenario(sample["seed"]))
                self.assertEqual(text.encode(), (CASE / sample["path"]).read_bytes())

    def test_edge_scenarios_are_deterministic_and_unknown_is_rejected(self):
        for name in GEN.EDGE_NAMES:
            with self.subTest(name):
                self.assertEqual(GEN.render(GEN.make_edge(name, 3)), GEN.render(GEN.make_edge(name, 3)))
        with self.assertRaises(ValueError):
            GEN.make_edge("unknown")

    def test_simulator_limits_speed_and_steering(self):
        car = SIM.Bicycle()
        car.step(10.0, 10.0)
        self.assertEqual(car.speed, car.max_speed)
        self.assertAlmostEqual(car.steer, car.max_steer_rate * car.dt)
        for _ in range(100):
            car.step(-1.0, 10.0)
        self.assertEqual(car.speed, 0.0)
        self.assertAlmostEqual(car.steer, car.max_steer)

    def test_simulator_positive_steer_turns_left(self):
        car = SIM.Bicycle()
        for _ in range(20):
            pose = car.step(2.0, 0.3)
        self.assertGreater(pose.y, 0.0)
        self.assertGreater(pose.theta, 0.0)
        self.assertTrue(-math.pi <= pose.theta < math.pi)

    def test_public_smoke_test_passes_on_starter(self):
        done = subprocess.run([sys.executable, "-B", "test_smoke.py"], cwd=CASE / "starter",
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
