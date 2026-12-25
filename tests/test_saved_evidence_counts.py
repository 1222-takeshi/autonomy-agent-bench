import hashlib
import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from bench import verify
from bench.saved_evidence import read_saved_evidence


REQUIRED = (("grader.Dispatch", "starts"), ("grader.Telemetry", "emits"))
IDENTITY = {
    "case_id": "FEAT-999", "run_id": "synthetic-saved-counts",
    "bundle_sha256": "a" * 64, "grader_tests_sha256": "b" * 64,
    "image": "sha256:" + "c" * 64,
}
VERIFIED = {"status": "verified", **IDENTITY}
ABSENT = object()


def row(suite, name, status="pass"):
    return {"name": name, "status": status, "suite": suite}


def held(reason):
    return {"status": "held", "reason": reason}


def grading(counts, tests, **fields):
    record = {"status": "pass", "phase": "test", **fields}
    if tests is not ABSENT:
        record["tests"] = list(tests)
    if counts is not ABSENT:
        record["counts"] = counts
    return record


ROWS = (row(*REQUIRED[0]), row(*REQUIRED[1]), row("aux.grader.Telemetry", "emits", "skip"))
GOOD: dict[str, object] = {"total": 3, "pass": 2, "fail": 0, "skip": 1}
ALL_PASS = {"total": 3, "pass": 3, "fail": 0, "skip": 0}
MISMATCHED = (
    {"total": 4, "pass": 2, "fail": 0, "skip": 1},
    {"total": 2, "pass": 2, "fail": 0, "skip": 1},
    ALL_PASS,
    {"total": 3, "pass": 1, "fail": 0, "skip": 2},
    {"total": 3, "pass": 2, "fail": 1, "skip": 1},
    {"total": 3, "pass": 2, "fail": 0, "skip": 0},
    {"total": 3, "pass": 2, "fail": 0, "skip": 2},
    {"total": 0, "pass": 0, "fail": 0, "skip": 0},
)
INVALID: tuple[object, ...] = (
    *({key: value for key, value in GOOD.items() if key != missing} for missing in GOOD),
    {**GOOD, "errors": 0}, {}, [3, 2, 0, 1], [GOOD], None, "3/2/0/1", 3, True,
    {**GOOD, "total": "3"}, {**GOOD, "pass": None}, {**GOOD, "pass": [2]}, {**GOOD, "skip": {"n": 1}},
    {**GOOD, "total": 3.0}, {**GOOD, "pass": 2.0}, {**GOOD, "fail": 0.0}, {**GOOD, "fail": False},
    {**GOOD, "skip": 1.0}, {**GOOD, "skip": True}, {**GOOD, "fail": -1}, {**GOOD, "skip": -1},
)


class SavedEvidenceCountsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def save_verify(self, verify_raw, *, status="pass", identity=IDENTITY, record_sha256=None):
        verify_sha256 = hashlib.sha256(verify_raw).hexdigest()
        run_raw = json.dumps({
            "schema_version": 1, "status": status, "graded": True,
            "end_utc": "2000-01-01T00:00:00Z", "agent": {"name": "synthetic"},
            "verify": {"status": status, "record_sha256": record_sha256 or verify_sha256},
            **identity,
        }).encode("utf-8") + b"\r\n"
        (self.root / "verify.json").write_bytes(verify_raw)
        (self.root / "run.json").write_bytes(run_raw)
        return {
            "expected_run_sha256": hashlib.sha256(run_raw).hexdigest(),
            "expected_verify_sha256": verify_sha256,
        }

    def save_records(self, record, *, record_sha256=None):
        verify_raw = json.dumps({"schema_version": 1, **record}).encode("utf-8") + b"\r\n"
        return self.save_verify(verify_raw, status=record["status"], record_sha256=record_sha256)

    def verdict(self, counts, tests=ROWS, **fields):
        digests = self.save_records(grading(counts, tests, **fields))
        return read_saved_evidence(self.root, required_cases=REQUIRED, **digests)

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

    def test_correct_counts_verify_in_any_row_order_with_ordinary_skips(self):
        for order in itertools.permutations(ROWS):
            for counts in (GOOD, {"skip": 1, "fail": 0, "pass": 2, "total": 3}):
                with self.subTest(order=order, counts=counts):
                    self.assertEqual(self.verdict(counts, order), VERIFIED)
        more = [*ROWS, row("aux", "first", "skip"), row("aux", "second", "skip"), row("aux", "third")]
        self.assertEqual(self.verdict({"total": 6, "pass": 3, "fail": 0, "skip": 3}, more), VERIFIED)
        self.assertEqual(self.verdict({"total": 2, "pass": 2, "fail": 0, "skip": 0}, ROWS[:2]), VERIFIED)
        digests = self.save_records(grading(GOOD, ROWS))
        self.check_cli(0, VERIFIED, "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[1], digests=digests)

    def test_counts_that_differ_from_the_rows_are_a_recount_mismatch(self):
        for counts in MISMATCHED:
            with self.subTest(counts=counts):
                self.assertEqual(self.verdict(counts), held("test_counts_mismatch"))
        digests = self.save_records(grading(ALL_PASS, ROWS))
        self.check_cli(
            1, held("test_counts_mismatch"), "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[1],
            digests=digests,
        )

    def test_malformed_counts_are_invalid_rather_than_a_mismatch(self):
        for counts in INVALID:
            with self.subTest(counts=counts):
                self.assertEqual(self.verdict(counts), held("invalid_test_counts"))
        digests = self.save_records(grading({**GOOD, "extra": 0}, ROWS))
        self.check_cli(
            1, held("invalid_test_counts"), "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[1],
            digests=digests,
        )

    def test_bool_and_float_look_alikes_are_not_the_integer_they_equal(self):
        self.assertEqual(self.verdict({**GOOD, "skip": 1}), VERIFIED)
        for counts, text in (({**GOOD, "skip": True}, b'"skip": true'), ({**GOOD, "skip": 1.0}, b'"skip": 1.0')):
            with self.subTest(counts=counts):
                self.assertEqual(self.verdict(counts), held("invalid_test_counts"))
                self.assertIn(text, (self.root / "verify.json").read_bytes())
        self.assertEqual(self.verdict({**GOOD, "fail": 0}), VERIFIED)
        self.assertEqual(self.verdict({**GOOD, "fail": False}), held("invalid_test_counts"))
        self.assertEqual(self.verdict({**GOOD, "pass": 2.0}), held("invalid_test_counts"))

    def test_records_without_counts_and_default_calls_keep_the_existing_behaviour(self):
        digests = self.save_records(grading(ABSENT, ROWS))
        self.assertEqual(read_saved_evidence(self.root, required_cases=REQUIRED, **digests), VERIFIED)
        self.check_cli(0, VERIFIED, "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[1], digests=digests)
        for counts in (ALL_PASS, {}, None):
            with self.subTest(counts=counts):
                digests = self.save_records(grading(counts, ROWS))
                self.assertEqual(read_saved_evidence(self.root), VERIFIED)
                self.assertEqual(read_saved_evidence(self.root, **digests), VERIFIED)
                self.assertEqual(
                    read_saved_evidence(self.root, include_record_evidence=True)["status"], "verified",
                )
                self.check_cli(0, VERIFIED)
                self.check_cli(0, VERIFIED, digests=digests)

    def test_existing_hold_reasons_keep_their_order_ahead_of_counts(self):
        bad = ALL_PASS
        digests = self.save_records(grading(bad, ROWS))
        for name, reason in (
            ("expected_run_sha256", "expected_run_digest_mismatch"),
            ("expected_verify_sha256", "expected_verify_digest_mismatch"),
        ):
            with self.subTest(reason=reason):
                self.assertEqual(
                    read_saved_evidence(self.root, required_cases=REQUIRED, **{**digests, name: "0" * 64}),
                    held(reason),
                )
        digests = self.save_records(grading(bad, ROWS), record_sha256="d" * 64)
        self.assertEqual(read_saved_evidence(self.root, required_cases=REQUIRED, **digests), held("digest_mismatch"))

        for fields, reason in (
            ({"tests_sha256": "d" * 64, "image": IDENTITY["image"]}, "grader_tests_mismatch"),
            ({"tests_sha256": IDENTITY["grader_tests_sha256"], "image": "sha256:" + "d" * 64}, "grader_image_mismatch"),
            ({"tests_sha256": IDENTITY["grader_tests_sha256"]}, "invalid_verify_identity"),
        ):
            with self.subTest(reason=reason):
                self.assertEqual(self.verdict(bad, **fields), held(reason))

        self.assertEqual(self.verdict(bad, ABSENT), held("missing_test_results"))
        self.assertEqual(self.verdict(bad, [{"suite": "aux", "name": "case"}]), held("invalid_test_results"))
        first, second = REQUIRED
        for rows, reason in (
            ([row(*first)], "required_case_missing"),
            ([row(*first), row(*second), row(*second)], "required_case_duplicate"),
            ([row(*first), row(*second, "skip")], "required_case_skipped"),
            ([row(*first), row(*second, "fail")], "required_case_failed"),
        ):
            with self.subTest(reason=reason):
                self.assertEqual(self.verdict(bad, rows), held(reason))
        self.assertEqual(self.verdict(bad, phase="build"), held("unsuccessful_test_phase"))
        self.assertEqual(self.verdict(bad, status="task_fail"), held("unsuccessful_test_phase"))

    def test_counts_written_by_the_grader_are_verifiable_and_tampering_is_held(self):
        grader, workspace = self.root / "grader", self.root / "workspace"
        for directory in (grader, workspace):
            directory.mkdir()
        (grader / "test_case.cpp").write_text("TEST(Dispatch, starts) {}\n", encoding="utf-8")
        identity = {**IDENTITY, "grader_tests_sha256": verify.sha256_tree(grader)}
        args = SimpleNamespace(
            workspace=workspace, tests=grader, image=identity["image"], package="synthetic", require_suite=[],
            out=self.root / "verify.json",
        )
        start = datetime(2000, 1, 1, tzinfo=timezone.utc)
        record = verify._write_record(
            args, start, start, dict(status="pass", phase="test"), {"tests": [dict(test) for test in ROWS]},
        )
        self.assertEqual(record["counts"], GOOD)
        # bench.run は verify と同じ package を run.json に記録する。
        run_fields = {**identity, "package": args.package}
        digests = self.save_verify((self.root / "verify.json").read_bytes(), identity=run_fields)
        self.assertEqual(
            read_saved_evidence(self.root, required_cases=REQUIRED, **digests), {"status": "verified", **identity},
        )

        verify.write_result(args.out, {**record, "counts": ALL_PASS})
        digests = self.save_verify((self.root / "verify.json").read_bytes(), identity=run_fields)
        self.assertEqual(
            read_saved_evidence(self.root, required_cases=REQUIRED, **digests), held("test_counts_mismatch"),
        )


if __name__ == "__main__":
    unittest.main()
