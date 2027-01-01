"""Public materials of the extrinsic_calibration draft stay consistent."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

CASE = Path(__file__).resolve().parents[1] / "cases/drafts/extrinsic_calibration"


def run(*args):
    return subprocess.run([sys.executable, "-B", *args], cwd=CASE,
                          capture_output=True, timeout=60)


class ExtrinsicCalibrationDraftTest(unittest.TestCase):
    def setUp(self):
        self.meta = json.loads((CASE / "meta/meta.json").read_text(encoding="utf-8"))

    def test_recorded_hashes_match(self):
        recorded = dict(self.meta["file_sha256"])
        recorded.update({s["path"]: s["sha256"] for s in self.meta["samples"]})
        for path, digest in recorded.items():
            self.assertEqual(hashlib.sha256((CASE / path).read_bytes()).hexdigest(), digest, path)

    def test_samples_regenerate_byte_for_byte(self):
        for sample in self.meta["samples"]:
            result = run(self.meta["generator"]["path"], "--seed", str(sample["seed"]))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, (CASE / sample["path"]).read_bytes())

    def test_generator_requires_a_seed(self):
        self.assertEqual(run(self.meta["generator"]["path"]).returncode, 2)

    def test_smoke_passes_on_starter(self):
        result = run("starter/test_smoke.py")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
