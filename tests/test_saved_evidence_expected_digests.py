import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bench.saved_evidence import read_saved_evidence


class SavedEvidenceExpectedDigestsTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def save_pair(
        self, run_id: str, status: str = "pass", *, run_status: str | None = None,
    ) -> tuple[Path, dict[str, str], dict[str, str]]:
        run_dir = self.root / run_id
        run_dir.mkdir()
        identity = {
            "case_id": "FEAT-999", "run_id": run_id, "bundle_sha256": "a" * 64,
            "grader_tests_sha256": "b" * 64, "image": "sha256:" + "c" * 64,
        }
        verify_raw = json.dumps({
            "schema_version": 1, "status": status, "stdout": f"synthetic grade for {run_id}",
        }).encode("utf-8") + b"\r\n\t"
        run_raw = json.dumps({
            "schema_version": 1, "status": status if run_status is None else run_status,
            "graded": True, "end_utc": "2000-01-01T00:00:00Z",
            "agent": {"name": "synthetic-agent"},
            "verify": {"status": status, "record_sha256": hashlib.sha256(verify_raw).hexdigest()},
            **identity,
        }).encode("utf-8") + b"\r\n "
        (run_dir / "run.json").write_bytes(run_raw)
        (run_dir / "verify.json").write_bytes(verify_raw)
        return run_dir, {"status": "verified", **identity}, {
            "run_sha256": hashlib.sha256(run_raw).hexdigest(),
            "verify_sha256": hashlib.sha256(verify_raw).hexdigest(),
        }

    def check_cli(
        self, run_dir: Path, exit_code: int, expected: dict[str, str], *flags: str,
    ) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "bench.saved_evidence", "--run-dir", str(run_dir), *flags],
            check=False, capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), expected)

    def test_expected_pair_accepts_both_grades_and_reuses_the_original_bytes(self) -> None:
        for status in ("pass", "task_fail"):
            with self.subTest(status=status):
                run_dir, identity, digests = self.save_pair(status, status)
                expected = {**identity, **digests, "run_status": status, "grading_status": status}
                with patch.object(Path, "open", autospec=True, side_effect=Path.open) as open_file:
                    result = read_saved_evidence(
                        run_dir, include_record_evidence=True,
                        expected_run_sha256=digests["run_sha256"],
                        expected_verify_sha256=digests["verify_sha256"],
                    )
                self.assertEqual(result, expected)
                self.assertEqual([call.args[0] for call in open_file.call_args_list], [
                    run_dir / "run.json", run_dir / "verify.json",
                ])
                flags = (
                    "--expected-run-sha256", digests["run_sha256"],
                    "--expected-verify-sha256", digests["verify_sha256"],
                )
                self.check_cli(run_dir, 0, expected, *flags, "--include-record-evidence")
                self.check_cli(run_dir, 0, identity, *flags)
                self.check_cli(run_dir, 0, expected, "--include-record-evidence")
                self.check_cli(run_dir, 0, identity)

    def test_other_consistent_pair_and_individual_mismatches_are_held(self) -> None:
        _, _, registered = self.save_pair("registered")
        run_dir, identity, other = self.save_pair("other")
        self.assertEqual(read_saved_evidence(run_dir), identity)
        for expected_run, expected_verify, reason in (
            (registered["run_sha256"], registered["verify_sha256"], "expected_run_digest_mismatch"),
            (registered["run_sha256"], other["verify_sha256"], "expected_run_digest_mismatch"),
            (other["run_sha256"], registered["verify_sha256"], "expected_verify_digest_mismatch"),
        ):
            with self.subTest(reason=reason, expected_verify=expected_verify):
                held = {"status": "held", "reason": reason}
                self.assertEqual(read_saved_evidence(
                    run_dir, include_record_evidence=True,
                    expected_run_sha256=expected_run, expected_verify_sha256=expected_verify,
                ), held)
                self.check_cli(
                    run_dir, 1, held, "--include-record-evidence", "--expected-run-sha256",
                    expected_run, "--expected-verify-sha256", expected_verify,
                )

    def test_invalid_pair_is_rejected_before_reading_records(self) -> None:
        missing = self.root / "missing"
        valid = "a" * 64
        held = {"status": "held", "reason": "invalid_arguments"}
        for invalid in (None, "", "a" * 63, "a" * 65, "A" * 64, "g" * 64, valid + "\n"):
            for expected_run, expected_verify in ((invalid, valid), (valid, invalid)):
                with self.subTest(expected_run=expected_run, expected_verify=expected_verify):
                    with patch.object(Path, "read_bytes") as read_bytes:
                        self.assertEqual(read_saved_evidence(
                            missing, expected_run_sha256=expected_run, expected_verify_sha256=expected_verify,
                        ), held)
                    read_bytes.assert_not_called()
        self.check_cli(missing, 2, held, "--expected-run-sha256", valid)
        self.check_cli(missing, 2, held, "--expected-verify-sha256", valid)
        self.check_cli(missing, 2, held, "--expected-run-sha256", valid, "--expected-verify-sha256", "A" * 64)

    def test_matching_expected_digests_still_require_consistent_grading(self) -> None:
        run_dir, _, digests = self.save_pair("inconsistent", run_status="task_fail")
        self.check_cli(
            run_dir, 1, {"status": "held", "reason": "run_status_mismatch"},
            "--include-record-evidence", "--expected-run-sha256", digests["run_sha256"],
            "--expected-verify-sha256", digests["verify_sha256"],
        )
