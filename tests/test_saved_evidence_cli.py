"""Pins the bench.saved_evidence command-line contract and its reachable held reasons.

All records are synthetic and written to a temporary directory.
Exit codes: 0 verified, 1 held, 2 invalid_arguments.
"""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bench.saved_evidence import main, read_saved_evidence

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = {
    "case_id": "ALG-998", "run_id": "synthetic-cli",
    "bundle_sha256": "1" * 64, "grader_tests_sha256": "2" * 64,
    "image": "sha256:" + "3" * 64,
}
VERIFIED = {"status": "verified", **IDENTITY}
INVALID_ARGUMENTS_LINE = '{"status": "held", "reason": "invalid_arguments"}\n'
CASE = ("grader.Suite", "passes")
DROP = object()


def held(reason):
    return {"status": "held", "reason": reason}


class SavedRunCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="saved-cli-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def save(self, *, run=None, grading=None, verify_raw=None, run_raw=None, record_sha256=None):
        """Write run.json / verify.json; ``DROP`` removes a default field. Returns the two digests."""
        body = {"schema_version": 1, "status": "pass", "phase": "test",
                "tests": [{"suite": CASE[0], "name": CASE[1], "status": "pass"}]}
        for key, value in (grading or {}).items():
            body.pop(key) if value is DROP else body.__setitem__(key, value)
        if verify_raw is None:
            verify_raw = json.dumps(body).encode("utf-8") + b"\n"
        verify_sha256 = hashlib.sha256(verify_raw).hexdigest()
        manifest = {
            "schema_version": 1, "status": "pass", "graded": True,
            "end_utc": "2000-01-01T00:00:00Z", "agent": {"name": "synthetic"},
            "verify": {"status": "pass", "record_sha256": record_sha256 or verify_sha256},
            **IDENTITY,
        }
        for key, value in (run or {}).items():
            manifest.pop(key) if value is DROP else manifest.__setitem__(key, value)
        if run_raw is None:
            run_raw = json.dumps(manifest).encode("utf-8") + b"\n"
        (self.root / "verify.json").write_bytes(verify_raw)
        (self.root / "run.json").write_bytes(run_raw)
        return hashlib.sha256(run_raw).hexdigest(), verify_sha256

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(list(argv))
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()

    def assert_cli(self, expected_code, expected, *argv):
        code, out, err = self.run_main(*argv)
        self.assertEqual((code, err), (expected_code, ""))
        self.assertTrue(out.endswith("\n") and out.count("\n") == 1, out)
        self.assertEqual(json.loads(out), expected)
        return out


class ExitCodeTests(SavedRunCase):
    def test_verified_exits_0_with_exact_json_line(self):
        self.save()
        out = self.assert_cli(0, VERIFIED, "--run-dir", str(self.root))
        self.assertEqual(out, json.dumps(VERIFIED) + "\n")

    def test_held_exits_1(self):
        self.save(run={"graded": False})
        self.assert_cli(1, held("run_not_graded"), "--run-dir", str(self.root))

    def test_missing_run_dir_contents_exits_1(self):
        self.assert_cli(1, held("incomplete_run"), "--run-dir", str(self.root / "absent"))

    def test_include_record_evidence_adds_hashes_and_statuses(self):
        run_sha, verify_sha = self.save()
        expected = {**VERIFIED, "run_sha256": run_sha, "verify_sha256": verify_sha,
                    "run_status": "pass", "grading_status": "pass"}
        self.assert_cli(0, expected, "--run-dir", str(self.root), "--include-record-evidence")
        self.assert_cli(0, VERIFIED, "--run-dir", str(self.root))

    def test_include_record_evidence_not_added_when_held(self):
        self.save(run={"graded": False})
        self.assert_cli(1, held("run_not_graded"), "--run-dir", str(self.root), "--include-record-evidence")

    def test_required_case_with_both_digests_verifies(self):
        run_sha, verify_sha = self.save(grading={"tests": [
            {"suite": CASE[0], "name": CASE[1], "status": "pass"},
            {"suite": "grader.Other", "name": "also", "status": "pass"}]})
        self.assert_cli(0, VERIFIED, "--run-dir", str(self.root), "--expected-run-sha256", run_sha,
                        "--expected-verify-sha256", verify_sha, "--require-case", *CASE,
                        "--require-case", "grader.Other", "also")

    def test_required_case_missing_exits_1(self):
        run_sha, verify_sha = self.save()
        self.assert_cli(1, held("required_case_missing"), "--run-dir", str(self.root),
                        "--expected-run-sha256", run_sha, "--expected-verify-sha256", verify_sha,
                        "--require-case", "grader.Suite", "absent")

    def test_expected_digest_mismatch_exits_1(self):
        run_sha, verify_sha = self.save()
        self.assert_cli(1, held("expected_run_digest_mismatch"), "--run-dir", str(self.root),
                        "--expected-run-sha256", "0" * 64, "--expected-verify-sha256", verify_sha)
        self.assert_cli(1, held("expected_verify_digest_mismatch"), "--run-dir", str(self.root),
                        "--expected-run-sha256", run_sha, "--expected-verify-sha256", "0" * 64)


class ArgumentDiagnosticsTests(SavedRunCase):
    def assert_invalid(self, *argv):
        code, out, err = self.run_main(*argv)
        self.assertEqual((code, out, err), (2, INVALID_ARGUMENTS_LINE, ""))

    def test_parser_errors_print_invalid_arguments_and_exit_2(self):
        self.save()
        run_dir = str(self.root)
        cases = {
            "missing --run-dir": [],
            "unknown option": ["--run-dir", run_dir, "--bogus"],
            "abbreviated --run": ["--run", run_dir],
            "abbreviated --include": ["--run-dir", run_dir, "--include"],
            "--require-case with one value": ["--run-dir", run_dir, "--require-case", "only"],
            "--run-dir without value": ["--run-dir"],
            "positional argument": [run_dir],
        }
        for label, argv in cases.items():
            with self.subTest(label):
                self.assert_invalid(*argv)

    def test_semantic_argument_errors_exit_2(self):
        run_sha, verify_sha = self.save()
        run_dir = str(self.root)
        cases = {
            # read_saved_evidence requires both digests once either is given (saved_evidence.py:130-135).
            "only --expected-run-sha256": ["--expected-run-sha256", run_sha],
            "only --expected-verify-sha256": ["--expected-verify-sha256", verify_sha],
            "non-hex digest": ["--expected-run-sha256", "x" * 64, "--expected-verify-sha256", verify_sha],
            "--require-case without digests": ["--require-case", *CASE],
            "duplicate --require-case": ["--expected-run-sha256", run_sha, "--expected-verify-sha256", verify_sha,
                                         "--require-case", *CASE, "--require-case", *CASE],
            "blank --require-case name": ["--expected-run-sha256", run_sha, "--expected-verify-sha256", verify_sha,
                                          "--require-case", CASE[0], " "],
        }
        for label, argv in cases.items():
            with self.subTest(label):
                self.assert_invalid("--run-dir", run_dir, *argv)

    def test_help_exits_0_and_lists_options(self):
        code, out, err = self.run_main("--help")
        self.assertEqual((code, err), (0, ""))
        for option in ("--run-dir", "--include-record-evidence", "--require-case"):
            self.assertIn(option, out)


class HeldReasonTests(SavedRunCase):
    def reason(self):
        return read_saved_evidence(self.root)

    def test_run_json_shapes(self):
        cases = [
            ("not an object", dict(run_raw=b"[]\n"), "invalid_run_json"),
            ("non-finite number", dict(run_raw=b'{"schema_version": 1e999}\n'), "invalid_run_json"),
            ("schema 2", dict(run={"schema_version": 2}), "unsupported_run_schema"),
            ("schema bool", dict(run={"schema_version": True}), "unsupported_run_schema"),
            ("agent missing", dict(run={"agent": DROP}), "incomplete_run"),
        ]
        for label, kwargs, reason in cases:
            with self.subTest(label):
                self.save(**kwargs)
                self.assertEqual(self.reason(), held(reason))

    def test_finite_float_member_is_accepted(self):
        self.save(run={"score": 0.5})
        self.assertEqual(self.reason(), VERIFIED)

    def test_run_json_directory_or_symlink_is_incomplete(self):
        self.save()
        os.replace(self.root / "run.json", self.root / "real.json")
        (self.root / "run.json").mkdir()
        self.assertEqual(self.reason(), held("incomplete_run"))
        (self.root / "run.json").rmdir()
        os.symlink(self.root / "real.json", self.root / "run.json")
        self.assertEqual(self.reason(), held("incomplete_run"))

    def test_unreadable_records(self):
        real_read_bytes = Path.read_bytes
        for name, reason in (("run.json", "unreadable_run"), ("verify.json", "unreadable_verify")):
            with self.subTest(name):
                self.save()

                def read_bytes(path, _name=name):
                    if path.name == _name:
                        raise PermissionError("denied")
                    return real_read_bytes(path)

                with mock.patch.object(Path, "read_bytes", read_bytes):
                    self.assertEqual(self.reason(), held(reason))

    def test_missing_verify(self):
        self.save()
        os.replace(self.root / "verify.json", self.root / "moved.json")
        self.assertEqual(self.reason(), held("missing_verify"))

    def test_verify_record_shapes(self):
        cases = [
            ("verify schema 2", dict(grading={"schema_version": 2}), "unsupported_verify_schema"),
            ("summary not object", dict(run={"verify": "pass"}), "invalid_verify_summary"),
            ("summary unknown status", dict(run={"verify": {"status": "done", "record_sha256": "0" * 64}}),
             "invalid_verify_summary"),
            ("summary digest not hex", dict(record_sha256="Z" * 64), "invalid_verify_summary"),
            ("grading status unknown", dict(grading={"status": "done"}), "invalid_verify_status"),
            ("grading status missing", dict(grading={"status": DROP}), "invalid_verify_status"),
            ("grading vs summary", dict(grading={"status": "task_fail"}), "status_mismatch"),
            ("not graded", dict(run={"graded": "yes"}), "run_not_graded"),
        ]
        for label, kwargs, reason in cases:
            with self.subTest(label):
                self.save(**kwargs)
                self.assertEqual(self.reason(), held(reason))


class ModuleEntryTests(SavedRunCase):
    def run_module(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", "bench.saved_evidence", *args], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)

    def test_module_guard_matches_main(self):
        self.save()
        result = self.run_module("--run-dir", str(self.root))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, json.dumps(VERIFIED) + "\n", ""))
        result = self.run_module("--run", str(self.root))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (2, INVALID_ARGUMENTS_LINE, ""))
        self.save(run={"graded": False})
        result = self.run_module("--run-dir", str(self.root))
        self.assertEqual((result.returncode, json.loads(result.stdout)), (1, held("run_not_graded")))


if __name__ == "__main__":
    unittest.main()
