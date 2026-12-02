import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path

from bench.saved_evidence import read_saved_evidence


RUN_IDENTITY = {
    "case_id": "FEAT-999",
    "run_id": "synthetic-grader-input",
    "bundle_sha256": "a" * 64,
    "grader_tests_sha256": "b" * 64,
    "image": "sha256:" + "c" * 64,
}
VERIFY_IDENTITY = {
    "tests_sha256": RUN_IDENTITY["grader_tests_sha256"],
    "image": RUN_IDENTITY["image"],
}


class SavedEvidenceGraderIdentityTest(unittest.TestCase):
    def check_pair(
        self, verify_fields: Mapping[str, object], *,
        grade: str = "pass", reason: str | None = None,
        run_fields: dict[str, object] | None = None,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            raw_verify = json.dumps({
                "schema_version": 1,
                "status": grade,
                "stdout": "synthetic-verify-output",
                **verify_fields,
            }).encode("utf-8") + b"\r\n"
            verify_digest = hashlib.sha256(raw_verify).hexdigest()
            raw_run = json.dumps({
                "schema_version": 1,
                "status": grade,
                "graded": True,
                "end_utc": "2000-01-01T00:00:00Z",
                "agent": {"name": "synthetic-agent", "argv": [str(run_dir)]},
                "verify": {"status": grade, "record_sha256": verify_digest},
                **RUN_IDENTITY,
                **(run_fields or {}),
            }).encode("utf-8") + b"\n"
            run_digest = hashlib.sha256(raw_run).hexdigest()
            (run_dir / "run.json").write_bytes(raw_run)
            (run_dir / "verify.json").write_bytes(raw_verify)

            for include in (False, True):
                expected = {"status": "held", "reason": reason} if reason else {
                    "status": "verified", **RUN_IDENTITY,
                }
                if include and reason is None:
                    expected.update(
                        run_sha256=run_digest, verify_sha256=verify_digest,
                        run_status=grade, grading_status=grade,
                    )
                args = ["--include-record-evidence"] if include else []
                with self.subTest(entry="API", include_record_evidence=include):
                    self.assertEqual(read_saved_evidence(
                        run_dir, include_record_evidence=include,
                        expected_run_sha256=run_digest, expected_verify_sha256=verify_digest,
                    ), expected)
                with self.subTest(entry="CLI", include_record_evidence=include):
                    result = subprocess.run(
                        [sys.executable, "-m", "bench.saved_evidence", "--run-dir", directory,
                         "--expected-run-sha256", run_digest, "--expected-verify-sha256", verify_digest,
                         *args],
                        check=False, capture_output=True, text=True, timeout=5,
                    )
                    self.assertEqual(result.stderr, "")
                    self.assertEqual(json.loads(result.stdout), expected)
                    self.assertEqual(result.returncode, 1 if reason else 0)
                    self.assertNotIn("synthetic-verify-output", result.stdout)
                    self.assertNotIn(directory, result.stdout)

    def test_matching_inputs_preserve_pass_and_task_fail_responses(self) -> None:
        for grade in ("pass", "task_fail"):
            with self.subTest(grade=grade):
                self.check_pair(VERIFY_IDENTITY, grade=grade)

    def test_each_mismatch_is_held_with_all_digests_matching(self) -> None:
        for field, value, reason in (
            ("tests_sha256", "d" * 64, "grader_tests_mismatch"),
            ("image", "sha256:" + "d" * 64, "grader_image_mismatch"),
        ):
            with self.subTest(field=field):
                self.check_pair({**VERIFY_IDENTITY, field: value}, reason=reason)

    def test_each_non_string_or_null_is_held(self) -> None:
        invalid_values: tuple[object, ...] = (False, 123, [], {}, None)
        for field in VERIFY_IDENTITY:
            for invalid in invalid_values:
                with self.subTest(field=field, invalid=invalid):
                    self.check_pair(
                        {**VERIFY_IDENTITY, field: invalid}, reason="invalid_verify_identity",
                    )
        self.check_pair({"tests_sha256": None, "image": None}, reason="invalid_verify_identity")

    def test_each_partial_identity_is_held(self) -> None:
        for field, value in VERIFY_IDENTITY.items():
            with self.subTest(present=field):
                self.check_pair({field: value}, reason="invalid_verify_identity")

    def test_legacy_identity_absence_preserves_response(self) -> None:
        for grade in ("pass", "task_fail"):
            with self.subTest(grade=grade):
                self.check_pair({}, grade=grade)

    def test_existing_run_diagnostics_take_precedence(self) -> None:
        self.check_pair(
            {"tests_sha256": "d" * 64},
            run_fields={"status": "task_fail"}, reason="run_status_mismatch",
        )
        for field in ("grader_tests_sha256", "image"):
            with self.subTest(field=field):
                self.check_pair(
                    VERIFY_IDENTITY, run_fields={field: None}, reason="invalid_run_identity",
                )
