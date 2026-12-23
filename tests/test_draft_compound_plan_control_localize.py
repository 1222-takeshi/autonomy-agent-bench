"""Integrity of the public compound_plan_control_localize draft (no grading checks)."""
import hashlib
import importlib.util
import json
import math
import random
import subprocess
import sys
import unittest
from pathlib import Path

CASE = Path(__file__).resolve().parents[1] / "cases" / "drafts" / "compound_plan_control_localize"
META = json.loads((CASE / "meta" / "meta.json").read_text(encoding="utf-8"))


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, CASE / relative)
    module = importlib.util.module_from_spec(spec)
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


GEN = _load("compound_generate", "generator/generate.py")
SIM = _load("compound_sim2d", "starter/sim2d.py")


def _constant(v, omega, done=False):
    """Navigator that repeats one command (exercises the step contract only)."""
    class Constant:
        def __init__(self, config):
            self.estimate = tuple(config["start_pose"])

        def step(self, observation):
            return {"v": v, "omega": omega, "estimate": self.estimate, "done": done}
    return Constant


class CompoundDraftTest(unittest.TestCase):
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

    def test_endpoints_are_free_and_straight_line_is_blocked(self):
        scenarios = [GEN.make_scenario(seed) for seed in range(50)]
        scenarios += [GEN.make_edge("narrow_gap", seed) for seed in range(50)]
        for scenario in scenarios:
            config = scenario["config"]
            (x0, y0, _), (x1, y1) = config["start_pose"], config["goal"]
            self.assertFalse(SIM.in_collision(x0, y0, config))
            self.assertFalse(SIM.in_collision(x1, y1, config))
            self.assertTrue(any(SIM.in_collision(x0 + (x1 - x0) * i / 400,
                                                 y0 + (y1 - y0) * i / 400, config)
                                for i in range(401)), scenario["name"])

    def test_edge_scenarios_are_deterministic_and_unknown_is_rejected(self):
        for name in GEN.EDGE_NAMES:
            with self.subTest(name):
                self.assertEqual(GEN.render(GEN.make_edge(name, 3)),
                                 GEN.render(GEN.make_edge(name, 3)))
        with self.assertRaises(ValueError):
            GEN.make_edge("unknown")

    def test_collision_includes_touching_and_boundary(self):
        config = {"bounds": [0, 0, 10, 10], "obstacles": [[4, 4, 6, 6]], "robot_radius": 0.5}
        self.assertTrue(SIM.in_collision(3.5, 5.0, config))
        self.assertFalse(SIM.in_collision(3.4, 5.0, config))
        self.assertTrue(SIM.in_collision(0.5, 5.0, config))

    def test_observation_respects_range_and_left_is_positive(self):
        config = {"landmarks": [[0.0, 2.0], [20.0, 0.0]], "sensor_range": 8.0}
        seen = SIM.observe((0.0, 0.0, 0.0), config, random.Random(0))
        self.assertEqual([m["id"] for m in seen], [0])
        self.assertAlmostEqual(seen[0]["bearing"], math.pi / 2, delta=0.1)
        self.assertAlmostEqual(seen[0]["range"], 2.0, delta=0.3)

    def test_episode_outcomes(self):
        scenario = GEN.make_scenario(0)
        idle = SIM.run_episode(_constant(0.0, 0.0), scenario)
        self.assertEqual((idle["steps"], idle["path_length_m"], idle["reached"]), (800, 0.0, False))
        crash = SIM.run_episode(_constant(1.0, 0.0), scenario)
        self.assertTrue(crash["collided"])
        early = SIM.run_episode(_constant(0.0, 0.0, done=True), scenario)
        self.assertEqual((early["done"], early["reached"]), (True, False))
        near = SIM.run_episode(_constant(0.0, 0.0, done=True), GEN.make_edge("start_at_goal"))
        self.assertTrue(near["reached"])

    def test_non_finite_output_is_rejected(self):
        with self.assertRaises(ValueError):
            SIM.run_episode(_constant(math.nan, 0.0), GEN.make_scenario(0))

    def test_public_smoke_test_passes_on_starter(self):
        done = subprocess.run([sys.executable, "-B", "test_smoke.py"], cwd=CASE / "starter",
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
