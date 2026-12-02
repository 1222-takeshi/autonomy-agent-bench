import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bench.saved_evidence import read_saved_evidence


IDENTITY = {
    "case_id": "FEAT-999",
    "run_id": "synthetic-record-refs",
    "bundle_sha256": "a" * 64,
    "grader_tests_sha256": "b" * 64,
    "image": "sha256:" + "c" * 64,
}


def record_bytes(record: dict[str, object]) -> bytes:
    return json.dumps(record, indent=2).replace("\n", "\r\n").encode("utf-8") + b"\r\n \t"


def records_for(status: str, *, run_status: str | None = None) -> dict[str, bytes]:
    grading = record_bytes({"schema_version": 1, "status": status, "stdout": "synthetic-grade-log"})
    manifest = record_bytes({
        "schema_version": 1,
        "status": status if run_status is None else run_status,
        "graded": True,
        "end_utc": "2000-01-01T00:00:00Z",
        "agent": {"name": "synthetic-agent", "argv": ["synthetic-agent-argument"]},
        "verify": {"status": status, "record_sha256": hashlib.sha256(grading).hexdigest()},
        **IDENTITY,
    })
    return {"run.json": manifest, "verify.json": grading}


class SavedEvidenceRecordRefsTest(unittest.TestCase):
    def save_pair(self, directory: Path, records: dict[str, bytes]) -> None:
        for name, raw in records.items():
            (directory / name).write_bytes(raw)

    def check_cli(
        self, directory: Path, exit_code: int, expected: dict[str, str], *extra_args: str,
    ) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "bench.saved_evidence", "--run-dir", str(directory), *extra_args],
            check=False, capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), expected)
        for private_value in ("synthetic-grade-log", "synthetic-agent-argument", str(directory)):
            self.assertNotIn(private_value, result.stdout)

    def test_cli_adds_only_requested_evidence_for_pass_and_task_fail(self) -> None:
        for status in ("pass", "task_fail"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                run_dir = Path(directory)
                records = records_for(status)
                self.save_pair(run_dir, records)
                identity = {"status": "verified", **IDENTITY}
                self.check_cli(run_dir, 0, {
                    **identity,
                    "run_sha256": hashlib.sha256(records["run.json"]).hexdigest(),
                    "verify_sha256": hashlib.sha256(records["verify.json"]).hexdigest(),
                    "run_status": status,
                    "grading_status": status,
                }, "--include-record-evidence")
                self.check_cli(run_dir, 0, identity)

    def test_reader_hashes_both_records_without_reopening_either_file(self) -> None:
        records = records_for("pass")
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            self.save_pair(run_dir, records)
            with patch.object(Path, "open", autospec=True, side_effect=Path.open) as open_file:
                result = read_saved_evidence(run_dir, include_record_evidence=True)
            self.assertEqual([call.args[0] for call in open_file.call_args_list], [
                run_dir / "run.json", run_dir / "verify.json",
            ])
        self.assertEqual(result["run_sha256"], hashlib.sha256(records["run.json"]).hexdigest())
        self.assertEqual(result["verify_sha256"], hashlib.sha256(records["verify.json"]).hexdigest())

    def test_cli_hold_reasons_and_exit_values_with_option_on_or_off(self) -> None:
        records = records_for("pass")
        held_records = {
            "incomplete_run": {"verify.json": records["verify.json"]},
            "missing_verify": {"run.json": records["run.json"]},
            "invalid_run_json": {**records, "run.json": b"\xff"},
            "invalid_verify_json": {**records, "verify.json": b"{"},
            "digest_mismatch": {**records, "verify.json": records["verify.json"] + b" "},
            "run_status_mismatch": records_for("pass", run_status="task_fail"),
        }
        for reason, pair in held_records.items():
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as directory:
                run_dir = Path(directory)
                self.save_pair(run_dir, pair)
                expected = {"status": "held", "reason": reason}
                self.check_cli(run_dir, 1, expected, "--include-record-evidence")
                self.check_cli(run_dir, 1, expected)
