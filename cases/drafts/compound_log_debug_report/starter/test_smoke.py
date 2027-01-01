"""Public smoke test: command-line shape on a healthy two-line log only."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ANALYZE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "analyze.py")


class SmokeTest(unittest.TestCase):
    def test_healthy_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log, out = os.path.join(tmp, "in.log"), os.path.join(tmp, "report.json")
            with open(log, "w", encoding="utf-8") as handle:
                handle.write("t=1000 node=lidar level=INFO event=hb seq=1\n"
                             "t=1100 node=lidar level=INFO event=hb seq=2\n")
            done = subprocess.run([sys.executable, "-B", ANALYZE, log, "--output", out])
            self.assertEqual(done.returncode, 0)
            with open(out, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle), {
                    "schema_version": 1, "rejected_lines": 0,
                    "duplicate_lines": 0, "incidents": []})


if __name__ == "__main__":
    unittest.main()
