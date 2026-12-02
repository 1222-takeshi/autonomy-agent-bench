import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bench.saved_evidence import read_saved_evidence
from test_saved_evidence import IDENTITY


def record_bytes(record: dict[str, object], first_member: str = "") -> bytes:
    text = json.dumps(record, ensure_ascii=False, indent=2)
    if first_member:
        text = "{\n  " + first_member + "," + text[1:]
    return text.replace("\n", "\r\n").encode("utf-8") + b"\r\n \t"


class SavedEvidenceStrictJsonTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.run_dir = Path(directory.name)

    def save_pair(
        self, *, status: str = "pass", run_member: str = "", verify_member: str = "",
    ) -> tuple[str, str]:
        verify_raw = record_bytes({
            "schema_version": 1, "status": status, "stdout": "合成ログ NaN Infinity -Infinity",
        }, verify_member)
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

    def check_cli(self, exit_code: int, expected: dict[str, str], *flags: str) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "bench.saved_evidence", "--run-dir", str(self.run_dir), *flags],
            check=False, capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), expected)

    def check_invalid_json(self, reason: str, digests: tuple[str, str]) -> None:
        held = {"status": "held", "reason": reason}
        self.assertEqual(read_saved_evidence(self.run_dir), held)
        self.assertEqual(read_saved_evidence(
            self.run_dir, include_record_evidence=True,
            expected_run_sha256=digests[0], expected_verify_sha256=digests[1],
        ), held)
        self.check_cli(1, held)
        self.check_cli(
            1, held, "--include-record-evidence",
            "--expected-run-sha256", digests[0], "--expected-verify-sha256", digests[1],
        )

    def test_duplicate_members_are_held_even_when_the_values_match(self) -> None:
        cases = (
            ("invalid_run_json", '"status": "pass"', ""),
            ("invalid_verify_json", "", r'"details": [{"name": "値", "\u006eame": "値"}]'),
        )
        for reason, run_member, verify_member in cases:
            with self.subTest(reason=reason):
                digests = self.save_pair(run_member=run_member, verify_member=verify_member)
                self.check_invalid_json(reason, digests)

    def test_nonfinite_constants_are_held_in_either_record(self) -> None:
        for constant in ("NaN", "Infinity", "-Infinity"):
            member = f'"details": [{{"metric": {constant}}}]'
            for reason, run_member, verify_member in (
                ("invalid_run_json", member, ""),
                ("invalid_verify_json", "", member),
            ):
                with self.subTest(reason=reason, constant=constant):
                    digests = self.save_pair(run_member=run_member, verify_member=verify_member)
                    self.check_invalid_json(reason, digests)

    def test_legacy_utf8_crlf_and_constant_spellings_in_strings_are_verified(self) -> None:
        member = '"details": {"NaN": "NaN", "Infinity": "Infinity", "-Infinity": "-Infinity"}'
        for status in ("pass", "task_fail"):
            with self.subTest(status=status):
                run_digest, verify_digest = self.save_pair(
                    status=status, run_member=member, verify_member=member,
                )
                identity = {"status": "verified", **IDENTITY}
                self.check_cli(0, identity)
                self.check_cli(
                    0, {**identity, "run_sha256": run_digest, "verify_sha256": verify_digest,
                        "run_status": status, "grading_status": status},
                    "--include-record-evidence",
                    "--expected-run-sha256", run_digest, "--expected-verify-sha256", verify_digest,
                )
