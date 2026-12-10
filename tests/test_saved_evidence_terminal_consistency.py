import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path


IDENTITY = {
    "case_id": "FEAT-999",
    "run_id": "terminal-consistency",
    "bundle_sha256": "a" * 64,
    "grader_tests_sha256": "b" * 64,
    "image": "sha256:" + "c" * 64,
}


class SavedEvidenceTerminalConsistencyTest(unittest.TestCase):
    def check_cli(
        self, run_status: str, grade_status: str, graded_fields: Mapping[str, object],
        exit_code: int, expected: dict[str, str],
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            verify_bytes = json.dumps({
                "schema_version": 1,
                "status": grade_status,
                "stdout": "synthetic-grader-output",
            }).encode("utf-8")
            manifest = {
                "schema_version": 1,
                "status": run_status,
                "end_utc": "2000-01-01T00:00:00Z",
                "agent": {
                    "name": "synthetic-agent",
                    "argv": ["synthetic-argv", str(run_dir)],
                    "env": {"SYNTHETIC_ENV": "synthetic-environment-value"},
                },
                "verify": {
                    "status": grade_status,
                    "record_sha256": hashlib.sha256(verify_bytes).hexdigest(),
                },
                **IDENTITY,
                **graded_fields,
            }
            (run_dir / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
            (run_dir / "verify.json").write_bytes(verify_bytes)
            result = subprocess.run(
                [sys.executable, "-m", "bench.saved_evidence", "--run-dir", directory],
                check=False, capture_output=True, text=True, timeout=5,
            )
        self.assertEqual(result.returncode, exit_code, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), expected)

    def test_requires_json_true_to_verify(self) -> None:
        for label, fields in (("false", {"graded": False}), ("missing", {}), ("number", {"graded": 1})):
            with self.subTest(graded=label):
                self.check_cli("pass", "pass", fields, 1, {"status": "held", "reason": "run_not_graded"})

    def test_run_terminal_status_must_match_verified_grade(self) -> None:
        self.check_cli(
            "task_fail", "pass", {"graded": True}, 1,
            {"status": "held", "reason": "run_status_mismatch"},
        )

    def test_matching_pass_and_task_fail_return_only_pinned_identity(self) -> None:
        for status in ("pass", "task_fail"):
            with self.subTest(status=status):
                self.check_cli(status, status, {"graded": True}, 0, {"status": "verified", **IDENTITY})
