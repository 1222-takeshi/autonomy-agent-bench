"""v3 prototypeの公開境界・入力再現性を検査する。実採点とは別の静的検査。"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
CASES = {"trajectory_msg_migration": "INT-004", "bag_rewind_localization_stall": "INT-005",
         "exact_path_projection_perf": "ALG-005"}
ABSOLUTE = re.compile(r"(?<![A-Za-z0-9_])/(?:home|mnt|media|tmp|opt|usr|var|Users|root)/|[A-Za-z]:[\\/]")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def covers(parent, child):
    return child == parent or parent in child.parents


class V3HardDraftTests(unittest.TestCase):
    def test_layout_metadata_and_hashes(self):
        for name, identifier in CASES.items():
            with self.subTest(case=name):
                case = ROOT / "cases/drafts" / name
                for relative in ("README.md", "starter", "generator/generate.py", "samples", "meta/meta.json"):
                    self.assertTrue((case / relative).exists(), relative)
                required = {
                    "trajectory_msg_migration": ["starter/src/" + package + "/" + filename
                        for package in ("traj_v2_msgs", "traj_adapter", "traj_sampler", "traj_controller")
                        for filename in ("CMakeLists.txt", "package.xml")],
                    "bag_rewind_localization_stall": ["starter/src/rewind_localizer/" + filename
                        for filename in ("CMakeLists.txt", "package.xml", "include", "src", "test")],
                    "exact_path_projection_perf": ["starter/" + filename for filename in
                        ("CMakeLists.txt", "include/path_projector.hpp", "src/path_projector.cpp", "test/test_smoke.cpp")],
                }
                for relative in required[name]:
                    self.assertTrue((case / relative).exists(), relative)
                meta = json.loads((case / "meta/meta.json").read_text())
                self.assertEqual(meta["id"], name)
                self.assertEqual(meta["proposed_v3_id"], identifier)
                self.assertEqual(meta["status"], "draft_prototype")
                self.assertEqual(meta["source"]["kind"], "candidate")
                self.assertEqual(meta["source_kind"], "candidate")
                self.assertEqual(meta["public_seeds"], [7, 19])
                for field in ("tolerance_policy", "harness_requirements"):
                    self.assertTrue(meta[field])
                self.assertTrue(meta["generator"]["version"])
                editable, readonly = [], []
                for field, result in (("editable_paths", editable), ("readonly_paths", readonly)):
                    self.assertTrue(meta[field])
                    for value in meta[field]:
                        path = PurePosixPath(value)
                        self.assertFalse(path.is_absolute())
                        self.assertNotIn("..", path.parts)
                        self.assertTrue((case / path).exists(), value)
                        result.append(path)
                for edit in editable:
                    for read in readonly:
                        self.assertFalse(covers(edit, read) or covers(read, edit), (edit, read))
                files = {str(path.relative_to(case)): sha256(path) for path in case.rglob("*")
                         if path.is_file() and path != case / "meta/meta.json"}
                self.assertEqual(meta["file_sha256"], files)
                self.assertEqual({sample["seed"] for sample in meta["samples"]}, {7, 19})
                for sample in meta["samples"]:
                    self.assertEqual(sha256(case / sample["path"]), sample["sha256"])

    def test_samples_regenerate_byte_identically(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in CASES:
                case = ROOT / "cases/drafts" / name
                for seed in (7, 19):
                    for repetition in (0, 1):
                        output = Path(directory) / f"{name}_{seed}_{repetition}.json"
                        subprocess.run([sys.executable, "-B", str(case / "generator/generate.py"),
                                        "--seed", str(seed), "--output", str(output)], check=True,
                                       capture_output=True, timeout=10)
                        self.assertEqual(output.read_bytes(),
                                         (case / f"samples/practice_seed_{seed}.json").read_bytes())

    def test_no_absolute_paths_or_solution_artifacts(self):
        forbidden_names = re.compile(r"(?:^|[_./-])(reference|grader|hidden|wrong_patch|solution)(?:[_./-]|$)")
        def check_input(value):
            if isinstance(value, dict):
                self.assertFalse(set(value) & {"expected", "answer", "ground_truth", "solution", "outputs"})
                for child in value.values():
                    check_input(child)
            elif isinstance(value, list):
                for child in value:
                    check_input(child)
        for name in CASES:
            case = ROOT / "cases/drafts" / name
            for path in case.rglob("*"):
                self.assertFalse(path.is_symlink(), str(path.relative_to(case)))
                if path.is_file():
                    relative = str(path.relative_to(case))
                    self.assertIsNone(forbidden_names.search(relative), relative)
                    text = path.read_text(encoding="utf-8")
                    self.assertIsNone(ABSOLUTE.search(text), relative)
                    self.assertNotIn("-----BEGIN PRIVATE KEY", text)
                    if relative.startswith("samples/"):
                        check_input(json.loads(text))
