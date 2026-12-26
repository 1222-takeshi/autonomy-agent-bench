"""v3高難度Python draftの公開素材だけを検査する。"""
import ast
from fractions import Fraction
import functools
import hashlib
import importlib.util
import json
import operator
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
ABSOLUTE_PATH = re.compile(r"(?<![\w:/])/(?:[\w.-]+/)+[\w.-]*|(?<![\w])[A-Za-z]:[\\/]")

TOPICS = {
    "se2_delayed_ekf_fusion": "ALG-007",
    "spatiotemporal_corridor_planner": "FEAT-004",
    "mrm_failsafe_supervisor": "INT-006",
    "deterministic_dag_runtime": "INT-007",
    "articulated_clearance_profiler": "ALG-006",
}


class V3HardDraftTests(unittest.TestCase):
    def test_layout_metadata_and_readonly_hashes(self):
        for topic, identifier in TOPICS.items():
            with self.subTest(topic=topic):
                case = ROOT / "cases/drafts" / topic
                self.assertTrue((case / "README.md").is_file())
                for directory in ("starter", "generator", "samples", "meta"):
                    self.assertTrue((case / directory).is_dir())
                meta = json.loads((case / "meta/meta.json").read_text(encoding="utf-8"))
                self.assertEqual(meta["id"], topic)
                self.assertEqual(meta["proposed_v3_id"], identifier)
                self.assertEqual(meta["status"], "draft_prototype")
                self.assertEqual(meta["source"]["kind"], "candidate")
                self.assertEqual(meta["source_kind"], "candidate")
                self.assertEqual(meta["dependencies"], [])
                self.assertGreaterEqual(len(meta["editable_paths"]), 3)
                self.assertTrue(set(meta["editable_paths"]).isdisjoint(meta["readonly_paths"]))
                for relative in meta["editable_paths"] + meta["readonly_paths"]:
                    self.assertFalse(PurePosixPath(relative).is_absolute())
                    self.assertNotIn("..", PurePosixPath(relative).parts)
                    self.assertTrue((case / relative).is_file(), relative)
                for relative, expected in meta["file_sha256"].items():
                    self.assertEqual(hashlib.sha256((case / relative).read_bytes()).hexdigest(), expected)

    def test_planner_accel_cost_does_not_depend_on_summation_order(self):
        path = ROOT / "cases/drafts/spatiotemporal_corridor_planner/starter/checks.py"
        spec = importlib.util.spec_from_file_location("corridor_checks", path)
        checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checks)

        speeds = [0.0, 0.1, 0.3, 0.8]
        steps = [b - a for a, b in zip(speeds, speeds[1:])]
        self.assertNotEqual(functools.reduce(operator.add, steps), functools.reduce(operator.add, steps[::-1]))
        self.assertEqual(checks.accel_cost(speeds, 1.0), Fraction(0.8))
        self.assertEqual(checks.accel_cost(speeds, 1.0), checks.accel_cost([0.0, 0.8], 1.0))
        self.assertEqual(checks.accel_cost([2, 0, 1], 0.5), 6)
        self.assertEqual(checks.accel_cost([1.5], 1.0), 0)

    def test_public_samples_regenerate_byte_identically(self):
        for topic in TOPICS:
            case = ROOT / "cases/drafts" / topic
            meta = json.loads((case / "meta/meta.json").read_text(encoding="utf-8"))
            self.assertEqual({sample["seed"] for sample in meta["samples"]}, set(meta["public_seeds"]))
            for sample in meta["samples"]:
                with self.subTest(topic=topic, seed=sample["seed"]):
                    recorded = (case / sample["path"]).read_bytes()
                    self.assertEqual(hashlib.sha256(recorded).hexdigest(), sample["sha256"])
                    for _ in range(2):
                        generated = subprocess.run(
                            [sys.executable, "-B", "generator/generate.py", "--seed", str(sample["seed"])],
                            cwd=case, capture_output=True, timeout=10, check=True).stdout
                        self.assertEqual(generated, recorded)
                    data = json.loads(recorded)
                    self.assertEqual(data["generator_version"], meta["generator"]["version"])
                    self.assertEqual(data["seed"], sample["seed"])
                    self.assertTrue(data["scenarios"])

    def test_unsolved_starters_pass_interface_smoke(self):
        for topic in TOPICS:
            with self.subTest(topic=topic):
                result = subprocess.run(
                    [sys.executable, "-B", "starter/test_smoke.py"],
                    cwd=ROOT / "cases/drafts" / topic,
                    capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_absolute_path_pattern_regression(self):
        for text in ('`/example/account/file.txt`', '# read /example/data/input.json',
                     r'[file](C:\example\file.txt)', '# read D:/example/file.txt'):
            with self.subTest(text=text):
                self.assertIsNotNone(ABSOLUTE_PATH.search(text))
        for text in ('1/2', '## 見出し', '[docs](https://example.org/docs/page)',
                     'starter/runtime.py', 'raw=True/False', 'https://example.org/a/b'):
            with self.subTest(text=text):
                self.assertIsNone(ABSOLUTE_PATH.search(text))

    def test_public_files_do_not_embed_absolute_paths_or_hidden_leaks(self):
        absolute_path = ABSOLUTE_PATH
        forbidden_names = {"reference", "wrong", "verify"}
        for topic in TOPICS:
            for path in sorted((ROOT / "cases/drafts" / topic).rglob("*")):
                if not path.is_file() or "__pycache__" in path.parts:
                    continue
                with self.subTest(path=path.relative_to(ROOT)):
                    self.assertFalse(any(part in forbidden_names for part in path.relative_to(ROOT / "cases/drafts" / topic).parts))
                    text = path.read_text(encoding="utf-8")
                    self.assertIsNone(absolute_path.search(text))
                    if path.suffix == ".py":
                        for node in ast.walk(ast.parse(text)):
                            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                                self.assertFalse(PurePosixPath(node.value).is_absolute())
                                self.assertFalse(PureWindowsPath(node.value).is_absolute())


if __name__ == "__main__":
    unittest.main()
