import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bench.saved_evidence import read_saved_evidence


REQUIRED = (("grader.Dispatch", "starts"), ("grader.Telemetry", "emits"))
IDENTITY = {
    "case_id": "FEAT-999", "run_id": "synthetic-manifest-counts",
    "bundle_sha256": "a" * 64, "grader_tests_sha256": "b" * 64,
    "image": "sha256:" + "c" * 64,
}
VERIFIED = {"status": "verified", **IDENTITY}
ABSENT = object()


def row(suite, name, status="pass"):
    return {"name": name, "status": status, "suite": suite}


def held(reason):
    return {"status": "held", "reason": reason}


ROWS = (row(*REQUIRED[0]), row(*REQUIRED[1]), row("aux.grader.Telemetry", "emits", "skip"))
GOOD: dict[str, object] = {"total": 3, "pass": 2, "fail": 0, "skip": 1}
ALL_PASS: dict[str, object] = {"total": 3, "pass": 3, "fail": 0, "skip": 0}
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


class SavedEvidenceManifestCountsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def save_records(
        self,
        *,
        manifest_counts=GOOD,
        verify_counts=GOOD,
        tests=ROWS,
        status="pass",
        phase="test",
        record_sha256=None,
        verify_fields=None,
    ):
        verify_record: dict[str, object] = {"schema_version": 1, "status": status, "phase": phase}
        if tests is not ABSENT:
            verify_record["tests"] = list(tests)
        if verify_counts is not ABSENT:
            verify_record["counts"] = verify_counts
        if verify_fields:
            verify_record.update(verify_fields)
        verify_raw = json.dumps(verify_record).encode("utf-8") + b"\r\n"
        verify_sha256 = hashlib.sha256(verify_raw).hexdigest()

        verify_summary: dict[str, object] = {
            "status": status,
            "record_sha256": record_sha256 or verify_sha256,
        }
        if manifest_counts is not ABSENT:
            verify_summary["counts"] = manifest_counts

        run_raw = json.dumps({
            "schema_version": 1, "status": status, "graded": True,
            "end_utc": "2000-01-01T00:00:00Z", "agent": {"name": "synthetic"},
            "verify": verify_summary,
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

    def test_matching_manifest_counts_verify_across_call_modes(self):
        for manifest_counts in (GOOD, {"skip": 1, "fail": 0, "pass": 2, "total": 3}):
            with self.subTest(manifest_counts=manifest_counts):
                digests = self.save_records(manifest_counts=manifest_counts, verify_counts=GOOD)
                self.assertEqual(read_saved_evidence(self.root), VERIFIED)
                self.assertEqual(read_saved_evidence(self.root, **digests), VERIFIED)
                self.assertEqual(read_saved_evidence(self.root, required_cases=REQUIRED, **digests), VERIFIED)
                self.assertEqual(
                    read_saved_evidence(self.root, include_record_evidence=True)["status"], "verified",
                )
        digests = self.save_records(manifest_counts=GOOD, verify_counts=GOOD)
        self.check_cli(0, VERIFIED)
        self.check_cli(0, VERIFIED, "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[1], digests=digests)

    def test_mismatched_manifest_counts_are_held(self):
        for counts in MISMATCHED:
            with self.subTest(counts=counts):
                digests = self.save_records(manifest_counts=counts, verify_counts=GOOD)
                self.assertEqual(read_saved_evidence(self.root), held("manifest_counts_mismatch"))
                self.assertEqual(
                    read_saved_evidence(self.root, required_cases=REQUIRED, **digests),
                    held("manifest_counts_mismatch"),
                )
        digests = self.save_records(manifest_counts=GOOD, verify_counts=ABSENT)
        self.assertEqual(read_saved_evidence(self.root), held("manifest_counts_mismatch"))
        self.assertEqual(
            read_saved_evidence(self.root, required_cases=REQUIRED, **digests),
            held("manifest_counts_mismatch"),
        )
        # verify.json 側が bool/float のときも既定呼出で一致とみなさない
        for verify_counts in ({**GOOD, "skip": True}, {**GOOD, "skip": 1.0}):
            with self.subTest(verify_counts=verify_counts):
                self.save_records(manifest_counts=GOOD, verify_counts=verify_counts)
                self.assertEqual(read_saved_evidence(self.root), held("manifest_counts_mismatch"))

        digests = self.save_records(manifest_counts=ALL_PASS, verify_counts=GOOD)
        self.check_cli(1, held("manifest_counts_mismatch"))
        self.check_cli(
            1, held("manifest_counts_mismatch"), "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[1],
            digests=digests,
        )

    def test_malformed_manifest_counts_are_invalid_rather_than_mismatch(self):
        for counts in INVALID:
            with self.subTest(counts=counts):
                digests = self.save_records(manifest_counts=counts, verify_counts=GOOD)
                self.assertEqual(read_saved_evidence(self.root), held("invalid_manifest_counts"))
                self.assertEqual(
                    read_saved_evidence(self.root, required_cases=REQUIRED, **digests),
                    held("invalid_manifest_counts"),
                )
        for counts, text in (({**GOOD, "skip": True}, b'"skip": true'), ({**GOOD, "skip": 1.0}, b'"skip": 1.0')):
            with self.subTest(counts=counts):
                self.save_records(manifest_counts=counts, verify_counts=GOOD)
                self.assertEqual(read_saved_evidence(self.root), held("invalid_manifest_counts"))
                self.assertIn(text, (self.root / "run.json").read_bytes())

        digests = self.save_records(manifest_counts={**GOOD, "extra": 0}, verify_counts=GOOD)
        self.check_cli(1, held("invalid_manifest_counts"))
        self.check_cli(
            1, held("invalid_manifest_counts"), "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[1],
            digests=digests,
        )

    def test_legacy_run_without_manifest_counts_keeps_existing_behaviour(self):
        digests = self.save_records(manifest_counts=ABSENT, verify_counts=GOOD)
        self.assertEqual(read_saved_evidence(self.root), VERIFIED)
        self.assertEqual(read_saved_evidence(self.root, **digests), VERIFIED)
        self.assertEqual(read_saved_evidence(self.root, required_cases=REQUIRED, **digests), VERIFIED)
        self.check_cli(0, VERIFIED)
        self.check_cli(0, VERIFIED, "--require-case", *REQUIRED[0], "--require-case", *REQUIRED[1], digests=digests)

    def test_existing_and_r88_hold_reasons_take_precedence_over_manifest_counts(self):
        for bad_manifest in (ALL_PASS, {**GOOD, "extra": 0}):
            with self.subTest(bad_manifest=bad_manifest):
                digests = self.save_records(manifest_counts=bad_manifest, verify_counts=GOOD)
                for name, reason in (
                    ("expected_run_sha256", "expected_run_digest_mismatch"),
                    ("expected_verify_sha256", "expected_verify_digest_mismatch"),
                ):
                    self.assertEqual(
                        read_saved_evidence(self.root, required_cases=REQUIRED, **{**digests, name: "0" * 64}),
                        held(reason),
                    )
                digests = self.save_records(
                    manifest_counts=bad_manifest, verify_counts=GOOD, record_sha256="d" * 64,
                )
                self.assertEqual(read_saved_evidence(self.root), held("digest_mismatch"))

                digests = self.save_records(
                    manifest_counts=bad_manifest, verify_counts=GOOD,
                    verify_fields={"tests_sha256": "d" * 64, "image": IDENTITY["image"]},
                )
                self.assertEqual(read_saved_evidence(self.root), held("grader_tests_mismatch"))

                digests = self.save_records(manifest_counts=bad_manifest, verify_counts=GOOD, tests=ABSENT)
                self.assertEqual(
                    read_saved_evidence(self.root, required_cases=REQUIRED, **digests),
                    held("missing_test_results"),
                )

                # r88 の invalid_test_counts / test_counts_mismatch が manifest_counts より先に出る
                digests = self.save_records(manifest_counts=bad_manifest, verify_counts={**GOOD, "extra": 0})
                self.assertEqual(
                    read_saved_evidence(self.root, required_cases=REQUIRED, **digests),
                    held("invalid_test_counts"),
                )
                digests = self.save_records(manifest_counts=bad_manifest, verify_counts=ALL_PASS)
                self.assertEqual(
                    read_saved_evidence(self.root, required_cases=REQUIRED, **digests),
                    held("test_counts_mismatch"),
                )


if __name__ == "__main__":
    unittest.main()
