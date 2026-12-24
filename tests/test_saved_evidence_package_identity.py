import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import TypedDict

from bench.saved_evidence import read_saved_evidence


RUN_IDENTITY = {
    "case_id": "FEAT-999",
    "run_id": "synthetic-package-identity",
    "bundle_sha256": "a" * 64,
    "grader_tests_sha256": "b" * 64,
    "image": "sha256:" + "c" * 64,
}
PACKAGE = "synthetic_primary"
OTHER_PACKAGE = "synthetic_secondary"
MISSING = object()


class ExpectedDigests(TypedDict):
    expected_run_sha256: str
    expected_verify_sha256: str


class SavedEvidencePackageIdentityTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = directory.name

    def write_pair(
        self, run_package: object, verify_package: object, *, grade: str = "pass",
        run_fields: dict[str, object] | None = None,
        verify_fields: dict[str, object] | None = None, grader_identity: bool = True,
    ) -> tuple[Path, ExpectedDigests]:
        run_dir = Path(tempfile.mkdtemp(dir=self.root))
        grading: dict[str, object] = {
            "schema_version": 1,
            "status": grade,
            "tests_sha256": RUN_IDENTITY["grader_tests_sha256"],
            "image": RUN_IDENTITY["image"],
            **(verify_fields or {}),
        }
        if not grader_identity:
            del grading["tests_sha256"], grading["image"]
        if verify_package is not MISSING:
            grading["package"] = verify_package
        raw_verify = (json.dumps(grading) + "\r\n").encode("utf-8")
        verify_digest = hashlib.sha256(raw_verify).hexdigest()
        manifest: dict[str, object] = {
            "schema_version": 1,
            "status": grade,
            "graded": True,
            "end_utc": "2000-01-01T00:00:00Z",
            "agent": {"name": "synthetic-agent", "argv": [str(run_dir)]},
            "verify": {"status": grade, "record_sha256": verify_digest},
            **RUN_IDENTITY,
            **(run_fields or {}),
        }
        if run_package is not MISSING:
            manifest["package"] = run_package
        raw_run = (json.dumps(manifest) + "\n").encode("utf-8")
        (run_dir / "run.json").write_bytes(raw_run)
        (run_dir / "verify.json").write_bytes(raw_verify)
        return run_dir, {
            "expected_run_sha256": hashlib.sha256(raw_run).hexdigest(),
            "expected_verify_sha256": verify_digest,
        }

    def test_package_mismatch_with_correct_digests_is_held_in_api_and_cli(self) -> None:
        run_dir, digests = self.write_pair(PACKAGE, OTHER_PACKAGE)
        expected = {"status": "held", "reason": "package_mismatch"}
        with self.subTest(entry="API", expected_digests=False):
            self.assertEqual(read_saved_evidence(run_dir), expected)
        for include in (False, True):
            with self.subTest(entry="API", include_record_evidence=include):
                self.assertEqual(
                    read_saved_evidence(run_dir, include_record_evidence=include, **digests),
                    expected,
                )
            with self.subTest(entry="CLI", include_record_evidence=include):
                args = ["--include-record-evidence"] if include else []
                result = subprocess.run(
                    [sys.executable, "-m", "bench.saved_evidence", "--run-dir", str(run_dir),
                     "--expected-run-sha256", digests["expected_run_sha256"],
                     "--expected-verify-sha256", digests["expected_verify_sha256"], *args],
                    capture_output=True, text=True, check=False, timeout=5,
                )
                self.assertEqual((result.returncode, json.loads(result.stdout), result.stderr),
                                 (1, expected, ""))

    def test_package_hold_does_not_depend_on_grade_or_grader_identity(self) -> None:
        for grade in ("pass", "task_fail", "infra_error", "invalid_submission"):
            for grader_identity in (True, False):
                for verify_package, reason in ((OTHER_PACKAGE, "package_mismatch"), ("", "invalid_package_identity")):
                    with self.subTest(grade=grade, grader_identity=grader_identity, reason=reason):
                        run_dir, digests = self.write_pair(
                            PACKAGE, verify_package, grade=grade, grader_identity=grader_identity,
                        )
                        self.assertEqual(
                            read_saved_evidence(run_dir, **digests), {"status": "held", "reason": reason},
                        )

    def test_invalid_package_on_either_side_is_held(self) -> None:
        invalid_values: tuple[object, ...] = ("", " \t\r\n", "\u3000", None, False, 123, [], {})
        expected = {"status": "held", "reason": "invalid_package_identity"}
        for invalid in invalid_values:
            for packages in ((invalid, PACKAGE), (PACKAGE, invalid), (invalid, invalid)):
                with self.subTest(run_package=packages[0], verify_package=packages[1]):
                    run_dir, digests = self.write_pair(*packages)
                    self.assertEqual(read_saved_evidence(run_dir, **digests), expected)
        run_dir, digests = self.write_pair(MISSING, PACKAGE)
        self.assertEqual(read_saved_evidence(run_dir, **digests), expected)

    def test_package_comparison_is_exact(self) -> None:
        for variant in (PACKAGE.upper(), PACKAGE + " "):
            with self.subTest(verify_package=variant):
                run_dir, digests = self.write_pair(PACKAGE, variant)
                self.assertEqual(
                    read_saved_evidence(run_dir, **digests),
                    {"status": "held", "reason": "package_mismatch"},
                )

    def test_matching_and_legacy_records_preserve_response(self) -> None:
        for grade in ("pass", "task_fail"):
            for run_package, verify_package in (
                (PACKAGE, PACKAGE), (PACKAGE, MISSING), (None, MISSING), (MISSING, MISSING),
            ):
                with self.subTest(grade=grade, run_package=run_package, verify_package=verify_package):
                    run_dir, digests = self.write_pair(run_package, verify_package, grade=grade)
                    expected = {"status": "verified", **RUN_IDENTITY}
                    self.assertEqual(read_saved_evidence(run_dir, **digests), expected)
                    self.assertEqual(
                        read_saved_evidence(run_dir, include_record_evidence=True, **digests),
                        {**expected, "run_sha256": digests["expected_run_sha256"],
                         "verify_sha256": digests["expected_verify_sha256"],
                         "run_status": grade, "grading_status": grade},
                    )

    def test_package_hold_precedes_case_and_count_checks(self) -> None:
        cases = (("synthetic.Suite", "runs"),)
        passed = [{"suite": "synthetic.Suite", "name": "runs", "status": "pass"}]
        counts = {"total": 1, "pass": 1, "fail": 0, "skip": 0}
        # 各行の reason は package が一致する場合の結果。不一致なら package が先になる。
        scenarios: tuple[tuple[str | None, dict[str, object], bool], ...] = (
            ("missing_test_results", {}, True),
            (None, {"phase": "test", "tests": passed}, True),
            ("test_counts_mismatch", {"phase": "test", "tests": passed, "counts": {**counts, "pass": 0}}, True),
            ("manifest_counts_mismatch", {"counts": counts}, False),
        )
        for reason, verify_fields, require in scenarios:
            for package in (PACKAGE, OTHER_PACKAGE):
                with self.subTest(reason=reason, verify_package=package):
                    run_dir, digests = self.write_pair(PACKAGE, package, verify_fields=verify_fields)
                    if reason == "manifest_counts_mismatch":
                        record = json.loads((run_dir / "run.json").read_bytes())
                        record["verify"]["counts"] = {**counts, "pass": 0}
                        raw_run = json.dumps(record).encode("utf-8")
                        (run_dir / "run.json").write_bytes(raw_run)
                        digests["expected_run_sha256"] = hashlib.sha256(raw_run).hexdigest()
                    result = read_saved_evidence(run_dir, required_cases=cases if require else None, **digests)
                    if package == OTHER_PACKAGE:
                        self.assertEqual(result, {"status": "held", "reason": "package_mismatch"})
                    elif reason is None:
                        self.assertEqual(result, {"status": "verified", **RUN_IDENTITY})
                    else:
                        self.assertEqual(result, {"status": "held", "reason": reason})

    def test_previous_hold_reasons_take_precedence(self) -> None:
        run_dir, digests = self.write_pair(PACKAGE, OTHER_PACKAGE)
        mismatched_digests: tuple[tuple[ExpectedDigests, str], ...] = (
            ({**digests, "expected_run_sha256": "f" * 64}, "expected_run_digest_mismatch"),
            ({**digests, "expected_verify_sha256": "f" * 64}, "expected_verify_digest_mismatch"),
        )
        for expected_digests, reason in mismatched_digests:
            with self.subTest(reason=reason):
                self.assertEqual(
                    read_saved_evidence(run_dir, **expected_digests),
                    {"status": "held", "reason": reason},
                )

        cases: tuple[tuple[dict[str, object], dict[str, object], str], ...] = (
            ({"verify": {"status": "pass", "record_sha256": "f" * 64}}, {}, "digest_mismatch"),
            ({"status": "task_fail"}, {}, "run_status_mismatch"),
            ({"grader_tests_sha256": None}, {}, "invalid_run_identity"),
            ({}, {"tests_sha256": None}, "invalid_verify_identity"),
            ({}, {"tests_sha256": "d" * 64}, "grader_tests_mismatch"),
            ({}, {"image": "sha256:" + "d" * 64}, "grader_image_mismatch"),
        )
        for run_fields, verify_fields, reason in cases:
            with self.subTest(reason=reason):
                run_dir, digests = self.write_pair(
                    PACKAGE, OTHER_PACKAGE, run_fields=run_fields, verify_fields=verify_fields,
                )
                self.assertEqual(
                    read_saved_evidence(run_dir, **digests), {"status": "held", "reason": reason},
                )
