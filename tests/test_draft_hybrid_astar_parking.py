"""Public-material integrity checks for the hybrid_astar_parking draft (not grading)."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

CASE = Path(__file__).resolve().parents[1] / "cases" / "drafts" / "hybrid_astar_parking"


def run(*args):
    return subprocess.run([sys.executable, "-I", "-B", *args], cwd=CASE,
                          capture_output=True, check=True, timeout=60).stdout


class HybridAstarParkingDraftTest(unittest.TestCase):
    def setUp(self):
        self.meta = json.loads((CASE / "meta" / "meta.json").read_text())

    def test_status_stays_draft_without_pass_line(self):
        self.assertEqual(self.meta["status"], "draft_prototype")
        self.assertEqual(self.meta["source_kind"], "candidate")
        self.assertIsNone(self.meta["pass_lines"])

    def test_recorded_hashes_match_files(self):
        recorded = dict(self.meta["file_sha256"])
        recorded.update({s["path"]: s["sha256"] for s in self.meta["samples"]})
        for name, digest in recorded.items():
            self.assertEqual(hashlib.sha256((CASE / name).read_bytes()).hexdigest(), digest, name)

    def test_public_samples_regenerate_byte_for_byte(self):
        for sample in self.meta["samples"]:
            output = run("generator/generate.py", "--seed", str(sample["seed"]))
            self.assertEqual(output, (CASE / sample["path"]).read_bytes(), sample["path"])

    def test_every_named_edge_generates(self):
        source = (CASE / "generator" / "generate.py").read_text()
        names = next(ast.literal_eval(node.value) for node in ast.parse(source).body
                     if isinstance(node, ast.Assign) and node.targets[0].id == "EDGE_NAMES")
        for name in names:
            self.assertEqual(json.loads(run("generator/generate.py", "--edge", name))["name"], name)

    def test_smoke_runs_on_unsolved_starter(self):
        run("starter/test_smoke.py")


if __name__ == "__main__":
    unittest.main()
