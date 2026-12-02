import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bench.saved_evidence import read_saved_evidence


REQUIRED = (("grader.Dispatch", "starts"), ("grader.Telemetry", "emits"))
IDENTITY = {
    "case_id": "FEAT-999", "run_id": "synthetic-required-cases",
    "bundle_sha256": "a" * 64, "grader_tests_sha256": "b" * 64,
    "image": "sha256:" + "c" * 64,
}
VERIFIED = {"status": "verified", **IDENTITY}


def row(suite, name, status="pass"):
    return {"name": name, "status": status, "suite": suite}


def held(reason):
    return {"status": "held", "reason": reason}


class SavedEvidenceRequiredCasesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def save_records(self, grading, *, record_sha256=None):
        verify_raw = json.dumps({"schema_version": 1, **grading}).encode("utf-8") + b"\r\n"
        verify_sha256 = hashlib.sha256(verify_raw).hexdigest()
        run_raw = json.dumps({
            "schema_version": 1, "status": grading["status"], "graded": True,
            "end_utc": "2000-01-01T00:00:00Z", "agent": {"name": "synthetic"},
            "verify": {
                "status": grading["status"],
                "record_sha256": verify_sha256 if record_sha256 is None else record_sha256,
            },
            **IDENTITY,
        }).encode("utf-8") + b"\r\n"
        (self.root / "verify.json").write_bytes(verify_raw)
        (self.root / "run.json").write_bytes(run_raw)
        return {
            "expected_run_sha256": hashlib.sha256(run_raw).hexdigest(),
            "expected_verify_sha256": verify_sha256,
        }

    def check_cli(self, expected_exit, expected, *flags, digests=None):
        digest_flags = []
        for name, value in (digests or {}).items():
            digest_flags.extend(("--" + name.replace("_", "-"), value))
        command = [sys.executable, "-m", "bench.saved_evidence", "--run-dir", str(self.root)]
        result = subprocess.run(
            [*command, *digest_flags, *flags], check=False, capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, expected_exit, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), expected)

    def test_exact_pairs_pass_in_any_order_and_ignore_unrelated_statuses(self):
        tests = [row(*REQUIRED[1]), row(*REQUIRED[0]), row("aux.grader.Telemetry", "emits", "skip")]
        digests = self.save_records({"status": "pass", "phase": "test", "tests": tests})
        self.assertEqual(read_saved_evidence(self.root, required_cases=REQUIRED, **digests), VERIFIED)
        self.check_cli(0, VERIFIED, "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[1], digests=digests)
        self.check_cli(0, VERIFIED)

    def test_saved_rows_distinguish_absence_duplicate_skip_and_fail(self):
        target = REQUIRED[1]
        for rows, reason in (
            ([], "required_case_missing"),
            ([row("aux.grader.Telemetry", target[1])], "required_case_missing"),
            ([row(target[0], "reports")], "required_case_missing"),
            ([row(*target), row(*target)], "required_case_duplicate"),
            ([row(*target), row(*target, "skip")], "required_case_duplicate"),
            ([row(*target, "skip"), row(*target)], "required_case_duplicate"),
            ([row(*target, "skip")], "required_case_skipped"),
            ([row(*target, "fail")], "required_case_failed"),
        ):
            with self.subTest(rows=rows, reason=reason):
                digests = self.save_records({
                    "status": "pass", "phase": "test", "tests": [row(*REQUIRED[0]), *rows],
                })
                self.assertEqual(read_saved_evidence(self.root, required_cases=REQUIRED, **digests), held(reason))

        digests = self.save_records({
            "status": "pass", "phase": "test", "tests": [row(*target), row(*target, "skip")],
        })
        self.check_cli(1, held("required_case_duplicate"), "--require-case", *target, digests=digests)
        digests = self.save_records({
            "status": "task_fail", "phase": "test", "tests": [row(*target, "fail")],
        })
        self.check_cli(1, held("required_case_failed"), "--require-case", *target, digests=digests)

    def test_explicit_arguments_must_be_valid_before_reading_records(self):
        digests = self.save_records({"status": "pass"})
        cases = (
            ((), digests),
            ((REQUIRED[0], REQUIRED[0]), digests),
            ((("", "starts"),), digests),
            ((("grader.Dispatch", " "),), digests),
            ((("grader.Dispatch",),), digests),
            (("ab",), digests),
            (REQUIRED, {}),
            (REQUIRED, {"expected_run_sha256": digests["expected_run_sha256"]}),
            (REQUIRED, {"expected_verify_sha256": digests["expected_verify_sha256"]}),
            (REQUIRED, {**digests, "expected_verify_sha256": "not-a-sha256"}),
        )
        for required_cases, supplied in cases:
            with self.subTest(required_cases=required_cases, supplied=supplied), patch.object(Path, "read_bytes") as read:
                self.assertEqual(
                    read_saved_evidence(self.root, required_cases=required_cases, **supplied), held("invalid_arguments"),
                )
                read.assert_not_called()
        self.check_cli(2, held("invalid_arguments"), "--require-case", *REQUIRED[0])
        self.check_cli(2, held("invalid_arguments"), "--require-case", REQUIRED[0][0], digests=digests)
        self.check_cli(
            2, held("invalid_arguments"), "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[0], digests=digests,
        )

    def test_existing_digest_and_grader_identity_hold_reasons_take_precedence(self):
        digests = self.save_records({"status": "pass"}, record_sha256="d" * 64)
        for supplied, reason in (
            ({**digests, "expected_run_sha256": "0" * 64}, "expected_run_digest_mismatch"),
            ({**digests, "expected_verify_sha256": "0" * 64}, "expected_verify_digest_mismatch"),
            (digests, "digest_mismatch"),
        ):
            with self.subTest(reason=reason):
                self.assertEqual(read_saved_evidence(self.root, required_cases=REQUIRED, **supplied), held(reason))

        digests = self.save_records({"status": "pass", "tests_sha256": "d" * 64, "image": IDENTITY["image"]})
        self.assertEqual(
            read_saved_evidence(self.root, required_cases=REQUIRED, **digests), held("grader_tests_mismatch"),
        )

    def test_missing_or_invalid_results_are_held_only_in_explicit_mode(self):
        digests = self.save_records({"status": "pass"})
        self.assertEqual(
            read_saved_evidence(self.root, required_cases=REQUIRED, **digests), held("missing_test_results"),
        )
        self.check_cli(0, VERIFIED, digests=digests)
        for invalid in (None, {}, "tests", [{"suite": "aux", "name": "case"}], [None], [
            row("aux", "case", []),
        ], [row([], "case")], [row("aux", "")]):
            with self.subTest(invalid=invalid):
                digests = self.save_records({
                    "status": "pass", "phase": "test", "tests": invalid,
                })
                self.assertEqual(
                    read_saved_evidence(self.root, required_cases=REQUIRED, **digests), held("invalid_test_results"),
                )
                self.assertEqual(read_saved_evidence(self.root), VERIFIED)

    def test_only_a_successful_test_phase_can_pass_the_diagnostic(self):
        tests = [row(*pair) for pair in REQUIRED]
        for fields in (
            {"status": "task_fail", "phase": "test"},
            {"status": "pass", "phase": "build"},
            {"status": "pass"},
        ):
            with self.subTest(fields=fields):
                digests = self.save_records({**fields, "tests": tests})
                self.assertEqual(
                    read_saved_evidence(self.root, required_cases=REQUIRED, **digests), held("unsuccessful_test_phase"),
                )
                self.assertEqual(read_saved_evidence(self.root, **digests), VERIFIED)
        self.check_cli(0, VERIFIED)
        self.check_cli(2, held("invalid_arguments"), "--expected-run-sha256", "a" * 64)
