"""Public-material checks for the compound_log_debug_report draft (no grading logic)."""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CASE = Path(__file__).resolve().parents[1] / "cases" / "drafts" / "compound_log_debug_report"
RECORD = re.compile(r"t=\d+ node=(lidar|localization|planner|control) level=(INFO|WARN|ERROR) event=[a-z_]+( [a-z_]+=-?\d+)*")


def run(*args):
    return subprocess.run([sys.executable, "-B", *map(str, args)], capture_output=True)


def generate(seed):
    done = run(CASE / "generator" / "generate.py", "--seed", seed)
    assert done.returncode == 0, done.stderr
    return done.stdout


class CompoundLogDraftTest(unittest.TestCase):
    def setUp(self):
        self.meta = json.loads((CASE / "meta" / "meta.json").read_text(encoding="utf-8"))

    def test_metadata_hashes_and_draft_status(self):
        self.assertEqual(self.meta["status"], "draft_prototype")
        self.assertEqual(self.meta["source_kind"], "candidate")
        hashes = dict(self.meta["file_sha256"])
        hashes.update((s["path"], s["sha256"]) for s in self.meta["samples"])
        for path, expected in hashes.items():
            self.assertEqual(hashlib.sha256((CASE / path).read_bytes()).hexdigest(), expected, path)

    def test_sample_regenerates_and_seeds_differ(self):
        sample = (CASE / "samples" / "practice_seed_1.log").read_bytes()
        self.assertEqual(generate(1), sample)
        self.assertNotEqual(generate(2), sample)

    def test_generated_logs_contain_the_advertised_noise(self):
        for seed in range(20):
            lines = generate(seed).decode("ascii").splitlines()
            valid = [line for line in lines if RECORD.fullmatch(line)]
            self.assertEqual(len(lines) - len(valid), 3, seed)
            self.assertLess(len(set(valid)), len(valid), seed)
            self.assertEqual(sum(" event=clock " in line for line in set(valid)), 4, seed)

    def test_starter_smoke_passes(self):
        done = run(CASE / "starter" / "test_smoke.py")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_unreadable_log_exits_2_without_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad, out = Path(tmp, "bad.log"), Path(tmp, "report.json")
            bad.write_bytes(b"\xff\n")
            for log in (bad, Path(tmp, "missing.log")):
                done = run(CASE / "starter" / "analyze.py", log, "--output", out)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
