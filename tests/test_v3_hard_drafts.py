"""v3 prototypeの公開境界・入力再現性を検査する。実採点とは別の静的検査。"""
import hashlib
import json
import re
import shutil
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

    def test_projection_segment_formula_is_normative(self):
        case = ROOT / "cases/drafts/exact_path_projection_perf"
        readme = (case / "README.md").read_text(encoding="utf-8")
        source = (case / "starter/src/path_projector.cpp").read_text(encoding="utf-8")
        formula = re.search(r"```cpp\n(.*?)```", readme, re.DOTALL)
        self.assertIsNotNone(formula, "README must state the per-segment formula")
        self.assertIn(" ".join(formula.group(1).split()), " ".join(source.split()))
        self.assertIn("-ffp-contract=off", (case / "starter/CMakeLists.txt").read_text())

    @unittest.skipUnless(shutil.which("g++"), "g++ is not installed")
    def test_projection_shared_vertex_follows_computed_distance(self):
        """共有頂点では丸めで小さい側のsegが決まり、最小segとは限らない。"""
        def distance2(a, b, q):
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = min(max(((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / (dx * dx + dy * dy), 0.0), 1.0)
            ex, ey = q[0] - (a[0] + t * dx), q[1] - (a[1] + t * dy)
            return ex * ex + ey * ey

        case = ROOT / "cases/drafts/exact_path_projection_perf"
        vertex_cases = [  # (path, query, expected seg)
            (((-5.4, -2.5), (4.2, 6.1), (7.5, -6.0)), (3.1, 8.4), 1),
            (((0.6, 6.6), (-5.4, -3.7), (7.4, 1.6)), (-4.9, -6.7), 0),
        ]
        calls = []
        for path, query, expected in vertex_cases:
            distances = [distance2(path[i], path[i + 1], query) for i in (0, 1)]
            self.assertNotEqual(distances[0], distances[1])
            self.assertEqual(distances.index(min(distances)), expected)
            points = ",".join("{%r,%r}" % point for point in path)
            calls.append("p.set_path({%s}); std::printf(\"%%zu\\n\", p.project(%r,%r).seg);"
                         % (points, *query))
        with tempfile.TemporaryDirectory() as directory:
            main = Path(directory) / "main.cpp"
            main.write_text('#include <cstdio>\n#include "path_projector.hpp"\n'
                            "int main() { exact_path::ExactPathProjector p; %s }\n" % " ".join(calls))
            binary = Path(directory) / "vertex"
            subprocess.run(["g++", "-std=c++17", "-ffp-contract=off", "-I", str(case / "starter/include"),
                            str(main), str(case / "starter/src/path_projector.cpp"), "-o", str(binary)],
                           check=True, capture_output=True, timeout=60)
            output = subprocess.run([str(binary)], check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(output.stdout.split(), [str(expected) for _, _, expected in vertex_cases])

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
