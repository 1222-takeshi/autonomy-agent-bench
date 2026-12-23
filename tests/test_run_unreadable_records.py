"""Pins how bench.run treats records it cannot decode, parse or write back.

``usage.json`` and ``sandbox.json`` go through ``read_usage``, ``verify.json``
through ``grade``. Every input is synthetic; no model, container or network is
used.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import bench.run as run
from test_run_error_paths import CASE_ID, RunnerCase

USAGE_INVALID = (None, "usage file invalid")
VERIFY_INVALID = (None, "verify record missing or invalid")


def nested(depth):
    return "[" * depth + "]" * depth


UNREADABLE = {
    "not utf-8": b'{"status": "pass", "note": "\xff"}',
    "utf-16": '{"status": "pass"}'.encode("utf-16"),
    "too deep to parse": ('{"status": "pass", "counts": ' + nested(100000) + "}").encode(),
}


def writing(path_of, payload):
    """A ``subprocess.run`` replacement that leaves ``payload`` where the verifier writes."""
    def fake(cmd, **kwargs):
        Path(path_of(cmd)).write_bytes(payload)
        return subprocess.CompletedProcess(cmd, 0)
    return fake


def out_argument(cmd):
    return cmd[cmd.index("--out") + 1]


class ReaderTests(RunnerCase):
    def grade(self, payload):
        with mock.patch.object(run.subprocess, "run", writing(out_argument, payload)):
            return run.grade(["verify"], "image", self.tmp, "pkg", self.tmp, self.tmp / "verify.json", 7)

    def test_unreadable_usage_is_invalid(self):
        path = self.tmp / "usage.json"
        for label, payload in UNREADABLE.items():
            with self.subTest(label):
                path.write_bytes(payload)
                self.assertEqual(run.read_usage(path), USAGE_INVALID)

    def test_unreadable_verify_record_is_invalid(self):
        for label, payload in UNREADABLE.items():
            with self.subTest(label):
                self.assertEqual(self.grade(payload), VERIFY_INVALID)

    def test_record_that_cannot_be_written_back_is_invalid(self):
        """Python 3.12 parses deeper than the indented encoder used for ``run.json`` can write."""
        path = self.tmp / "usage.json"
        path.write_text('{"status": "pass"}')
        with mock.patch.object(run.json, "dumps", side_effect=RecursionError):
            self.assertEqual(run.read_usage(path), USAGE_INVALID)
            self.assertEqual(self.grade(b'{"status": "pass"}'), VERIFY_INVALID)

    def test_readable_records_are_returned_unchanged(self):
        record = {"status": "pass", "note": "日本語", "counts": {"total": 1}, "big": 10 ** 400,
                  "nan": "NaN", "nested": json.loads(nested(100))}
        payload = json.dumps(record, ensure_ascii=False).encode("utf-8")
        path = self.tmp / "usage.json"
        path.write_bytes(payload)
        self.assertEqual(run.read_usage(path), (record, None))
        self.assertEqual(self.grade(payload), (record, None))


class CompletedRunTests(RunnerCase):
    """A bad record must not stop the run from writing its manifest."""

    def execute(self, run_id, usage=None, sandbox=None, verify=b'{"status": "pass"}', agent=None):
        def fake_agent(argv, cwd, env, stdout_path, stderr_path, wall_seconds, kill_grace=10):
            for key, payload in (("BENCH_USAGE_FILE", usage), ("BENCH_SANDBOX_FILE", sandbox)):
                if payload is not None:
                    Path(env[key]).write_bytes(payload)
            return {"started": True, "exit_code": 0, "timed_out": False, "duration_seconds": 0.0, "error": None}

        if agent is not None:
            self.agent.write_text(json.dumps(agent))
        with mock.patch.object(run, "run_agent", fake_agent), \
                mock.patch.object(run.subprocess, "run", writing(out_argument, verify)), \
                mock.patch.object(run.sandbox_launcher, "cleanup", return_value=True):
            code, out, err = self.invoke(run_id=run_id)
        run_dir = self.runs.resolve() / CASE_ID / run_id
        self.assertEqual(err, "")
        self.assertTrue((run_dir / "run.json.sha256").is_file())
        return code, json.loads((run_dir / "run.json").read_text(encoding="utf-8"))

    def test_unreadable_usage_file_is_noted(self):
        for index, (label, payload) in enumerate(UNREADABLE.items()):
            with self.subTest(label):
                code, record = self.execute(f"u{index}", usage=payload)
                self.assertEqual((code, record["status"], record["usage"], record["usage_note"]),
                                 (0, "pass", None, "usage file invalid"))

    def test_unreadable_verify_record_is_an_infra_error(self):
        for index, (label, payload) in enumerate(UNREADABLE.items()):
            with self.subTest(label):
                code, record = self.execute(f"v{index}", verify=payload)
                self.assertEqual((code, record["status"], record["status_reason"]),
                                 (3, "infra_error", "verify_record_invalid"))
                self.assertEqual((record["verify"], record["verify_note"]), VERIFY_INVALID)

    def test_unreadable_sandbox_file_is_ignored_for_a_plain_agent(self):
        for index, (label, payload) in enumerate(UNREADABLE.items()):
            with self.subTest(label):
                code, record = self.execute(f"s{index}", sandbox=payload)
                self.assertEqual((code, record["status"]), (0, "pass"))
                self.assertNotIn("sandbox", record["agent"])

    def test_unreadable_sandbox_file_of_a_sandbox_agent_is_an_infra_error(self):
        agent = {"name": "sandbox", "argv": [sys.executable, "-m", "bench.sandbox"]}
        for index, (label, payload) in enumerate(UNREADABLE.items()):
            with self.subTest(label):
                code, record = self.execute(f"b{index}", sandbox=payload, agent=agent)
                self.assertEqual((code, record["status"], record["status_reason"], record["graded"]),
                                 (3, "infra_error", "agent_start_failed", False))
                self.assertNotIn("sandbox", record["agent"])

    def test_every_depth_around_the_limit_still_writes_a_manifest(self):
        """The manifest nests each record deeper than it was read, so sweep across the limit."""
        for depth in [*range(960, 1001), 5000]:
            payload = ('{"status": "pass", "counts": ' + nested(depth) + "}").encode()
            for key in ("usage", "sandbox", "verify"):
                with self.subTest(depth=depth, key=key):
                    code, record = self.execute(f"{key}-{depth}", **{key: payload})
                    self.assertIn((code, record["status"]), [(0, "pass"), (3, "infra_error")])


if __name__ == "__main__":
    unittest.main()
