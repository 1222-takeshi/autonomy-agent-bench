import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_saved_evidence import IDENTITY
from test_saved_evidence_strict_json import record_bytes


class SavedEvidenceFloatRangeTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.run_dir = Path(directory.name)

    def save_pair(
        self, *, status: str = "pass", run_member: str = "", verify_member: str = "",
    ) -> tuple[str, str]:
        verify_raw = record_bytes({"schema_version": 1, "status": status}, verify_member)
        verify_digest = hashlib.sha256(verify_raw).hexdigest()
        run_raw = record_bytes({
            "schema_version": 1,
            "status": status,
            "graded": True,
            "end_utc": "2000-01-01T00:00:00Z",
            "agent": {"name": "合成エージェント"},
            "verify": {"status": status, "record_sha256": verify_digest},
            **IDENTITY,
        }, run_member)
        (self.run_dir / "run.json").write_bytes(run_raw)
        (self.run_dir / "verify.json").write_bytes(verify_raw)
        return hashlib.sha256(run_raw).hexdigest(), verify_digest

    def check_cli(
        self, exit_code: int, expected: dict[str, str], digests: tuple[str, str],
    ) -> None:
        run_digest, verify_digest = digests
        result = subprocess.run(
            [sys.executable, "-m", "bench.saved_evidence", "--run-dir", str(self.run_dir),
             "--include-record-evidence", "--expected-run-sha256", run_digest,
             "--expected-verify-sha256", verify_digest],
            check=False, capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), expected)

    def test_overflow_in_run_is_held_even_with_matching_digests(self) -> None:
        for number in ("1e309", "-1e309"):
            with self.subTest(number=number):
                digests = self.save_pair(run_member=f'"details": [{{"metric": {number}}}]')
                self.check_cli(1, {"status": "held", "reason": "invalid_run_json"}, digests)

    def test_overflow_in_verify_is_held_even_with_matching_digests(self) -> None:
        for number in ("1e309", "-1e309"):
            with self.subTest(number=number):
                digests = self.save_pair(verify_member=f'"details": [{{"metric": {number}}}]')
                self.check_cli(1, {"status": "held", "reason": "invalid_verify_json"}, digests)

    def test_finite_numbers_and_exponent_spellings_in_strings_are_verified(self) -> None:
        member = '"details": [{"values": [1.7976931348623157e308, -2E+3, 1.25, 42, "1e309", "-1e309"]}]'
        for status in ("pass", "task_fail"):
            with self.subTest(status=status):
                digests = self.save_pair(status=status, run_member=member, verify_member=member)
                run_digest, verify_digest = digests
                self.check_cli(0, {
                    "status": "verified", **IDENTITY,
                    "run_sha256": run_digest, "verify_sha256": verify_digest,
                    "run_status": status, "grading_status": status,
                }, digests)
