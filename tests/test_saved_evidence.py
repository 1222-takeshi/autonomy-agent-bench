import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


IDENTITY = {
    "case_id": "FEAT-999",
    "run_id": "synthetic-1",
    "bundle_sha256": "a" * 64,
    "grader_tests_sha256": "b" * 64,
    "image": "sha256:" + "c" * 64,
}
VERIFY = b'{\r\n  "schema_version": 1, "status": "pass"\r\n}\r\n'


class SavedEvidenceTest(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)
        self.host_path = str(self.root / "private-input")

    def save_pair(self, name, *, verify_bytes: bytes | None = VERIFY, expected_bytes=None,
                  run_fields=None, summary_fields=None, run_bytes=None):
        run_dir = self.root / name
        run_dir.mkdir()
        digest_bytes = expected_bytes if expected_bytes is not None else verify_bytes
        summary = {
            "status": "pass",
            "record_sha256": hashlib.sha256(VERIFY if digest_bytes is None else digest_bytes).hexdigest(),
            **(summary_fields or {}),
        }
        manifest = {
            "schema_version": 1,
            "status": "pass",
            "graded": True,
            "end_utc": "2000-01-01T00:00:00Z",
            "agent": {
                "name": "synthetic-agent",
                "argv": ["synthetic-argv-marker", self.host_path],
                "env": {"SYNTHETIC_ENV": "synthetic-env-marker"},
                "info": {"path": self.host_path},
            },
            "verify": summary,
            "verify_cmd": [self.host_path],
            **IDENTITY,
            **(run_fields or {}),
        }
        (run_dir / "run.json").write_bytes(
            json.dumps(manifest).encode("utf-8") if run_bytes is None else run_bytes
        )
        if verify_bytes is not None:
            (run_dir / "verify.json").write_bytes(verify_bytes)
        return run_dir

    def check_cli(self, run_dir, exit_code, expected, *extra_args):
        result = subprocess.run(
            [sys.executable, "-m", "bench.saved_evidence", "--run-dir", str(run_dir), *extra_args],
            check=False, capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, exit_code, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), expected)
        return result.stdout

    def assert_held(self, run_dir, reason):
        return self.check_cli(run_dir, 1, {"status": "held", "reason": reason})

    def test_matching_raw_bytes_return_only_fixed_identity(self):
        run_dir = self.save_pair("matching")
        self.check_cli(run_dir, 0, {"status": "verified", **IDENTITY})
        self.assertEqual((run_dir / "verify.json").read_bytes(), VERIFY)

    def test_matching_nonpass_grade_is_verified(self):
        run_dir = self.save_pair(
            "task-fail", verify_bytes=VERIFY.replace(b'"pass"', b'"task_fail"'),
            run_fields={"status": "task_fail"}, summary_fields={"status": "task_fail"},
        )
        self.check_cli(run_dir, 0, {"status": "verified", **IDENTITY})

    def test_missing_verify_is_held(self):
        self.assert_held(self.save_pair("missing", verify_bytes=None), "missing_verify")

    def test_invalid_json_in_either_file_is_held(self):
        self.assert_held(self.save_pair("bad-verify", verify_bytes=b"{"), "invalid_verify_json")
        self.assert_held(self.save_pair("bad-run", run_bytes=b"\xff"), "invalid_run_json")

    def test_same_json_with_different_raw_bytes_is_held(self):
        run_dir = self.save_pair("byte-difference", verify_bytes=VERIFY + b" ", expected_bytes=VERIFY)
        self.assert_held(run_dir, "digest_mismatch")

    def test_grading_status_disagreement_is_held(self):
        run_dir = self.save_pair("status-difference", summary_fields={"status": "task_fail"})
        self.assert_held(run_dir, "status_mismatch")

    def test_unsupported_version_in_either_file_is_held(self):
        run_dir = self.save_pair("new-run-version", run_fields={"schema_version": 2})
        self.assert_held(run_dir, "unsupported_run_schema")
        run_dir = self.save_pair("new-verify-version", verify_bytes=VERIFY.replace(b": 1", b": 2"))
        self.assert_held(run_dir, "unsupported_verify_schema")
        run_dir = self.save_pair("boolean-version", run_fields={"schema_version": True})
        self.assert_held(run_dir, "unsupported_run_schema")

    def test_unfinished_run_is_held(self):
        run_dir = self.root / "unfinished"
        run_dir.mkdir()
        (run_dir / "verify.json").write_bytes(VERIFY)
        self.assert_held(run_dir, "incomplete_run")
        run_dir = self.save_pair("running", run_fields={"status": "running"})
        self.assert_held(run_dir, "incomplete_run")

    def test_missing_or_invalid_verify_summary_is_held(self):
        run_dir = self.save_pair("no-summary", run_fields={"verify": None})
        self.assert_held(run_dir, "invalid_verify_summary")
        run_dir = self.save_pair("bad-digest", summary_fields={"record_sha256": "unpinned"})
        self.assert_held(run_dir, "invalid_verify_summary")

    def test_unrecognized_verify_status_is_held(self):
        run_dir = self.save_pair("unknown-grade-status", verify_bytes=VERIFY.replace(b'"pass"', b'"other"'))
        self.assert_held(run_dir, "invalid_verify_status")

    def test_symlinked_verify_is_held(self):
        target = self.save_pair("target") / "verify.json"
        run_dir = self.save_pair("link", verify_bytes=None)
        (run_dir / "verify.json").symlink_to(target)
        self.assert_held(run_dir, "missing_verify")

    def test_argv_environment_and_paths_are_omitted(self):
        verify_bytes = json.dumps({
            "schema_version": 1, "status": "pass", "docker_argv": [self.host_path],
            "stdout": "synthetic-argv-marker synthetic-env-marker",
        }).encode("utf-8")
        run_dir = self.save_pair("private-fields", verify_bytes=verify_bytes)
        output = self.check_cli(run_dir, 0, {"status": "verified", **IDENTITY})
        run_dir = self.save_pair("path-as-pin", run_fields={"image": self.host_path})
        output += self.assert_held(run_dir, "invalid_run_identity")
        for value in ("synthetic-argv-marker", "synthetic-env-marker", self.host_path, str(self.root)):
            with self.subTest(value=value):
                self.assertNotIn(value, output)

    def test_invalid_cli_arguments_are_not_echoed(self):
        run_dir = self.save_pair("extra-argument")
        self.check_cli(run_dir, 2, {"status": "held", "reason": "invalid_arguments"}, self.host_path)
