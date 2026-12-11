"""Pins the input-rejection, process-kill and verify failure paths of bench.run.

Every input is a synthetic value built in a temporary directory. No model,
container or network is used, and no signal reaches a real process: every test
runs with ``os.killpg`` replaced and the kill paths use a fake process object.
Assertions compare exact exit codes, stderr text, return values and recorded
arguments.
"""
import contextlib
import copy
import hashlib
import io
import json
import os
import runpy
import signal
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bench.catalog as catalog
import bench.run as run

ROOT = Path(__file__).resolve().parents[1]
REAL_CATALOG = ROOT / "cases" / "catalog.json"
CASE_ID = "ALG-001"
DRAFT_ID = "ALG-900"
NOOP_AGENT = {"name": "noop", "argv": [sys.executable, "-c", "pass"]}
START_FAILURE = {"started": False, "exit_code": None, "timed_out": False, "duration_seconds": 0.0,
                 "error": "synthetic start failure"}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_bundle(path):
    with tarfile.open(path, "w") as tar:
        top = tarfile.TarInfo(CASE_ID)
        top.type, top.mode = tarfile.DIRTYPE, 0o755
        tar.addfile(top)
        for name, text in {"TASK.md": "fix the bug\n", "src/pkg/src/a.cpp": "int a() { return 0; }\n"}.items():
            data = text.encode()
            info = tarfile.TarInfo(f"{CASE_ID}/{name}")
            info.size, info.mode = len(data), 0o644
            tar.addfile(info, io.BytesIO(data))


class RunnerCase(unittest.TestCase):
    def setUp(self):
        # no test may signal a real process group, whichever path it takes through run_agent
        guard = mock.patch.object(run.os, "killpg")
        self.killpg_guard = guard.start()
        self.addCleanup(guard.stop)
        tmp = tempfile.TemporaryDirectory(prefix="run-error-paths-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.bundle = self.tmp / "bundle.tar"
        self.grader = self.tmp / "grader"
        self.grader.mkdir()
        self.runs = self.tmp / "runs"
        self.agent = self.tmp / "agent.json"
        self.agent.write_text(json.dumps(NOOP_AGENT))
        self.catalog = self.tmp / "catalog.json"
        self.reset_inputs()

    def reset_inputs(self):
        """Rewrite the pinned inputs so a subTest can change them without leaking into the next."""
        make_bundle(self.bundle)
        (self.grader / "test_hidden.cpp").write_text("// hidden\n")
        self.write_catalog()

    def write_catalog(self, edit=None):
        """A ready ALG-001 plus a draft ALG-900, both validated before use."""
        document = json.loads(REAL_CATALOG.read_text(encoding="utf-8"))
        ready = copy.deepcopy(next(c for c in document["cases"] if c["id"] == CASE_ID))
        ready["artifacts"]["bundle_sha256"] = sha256(self.bundle)
        ready["limits"] = {"wall_seconds": 20, "output_tokens": 1000, "tool_calls": 10}
        draft = copy.deepcopy(ready)
        draft.update(id=DRAFT_ID, status="draft")
        draft["source"]["kind"] = "candidate"
        document["cases"] = [ready, draft]
        if edit:
            edit(document)
        else:
            self.assertEqual(catalog.validate(document), [])
        self.catalog.write_text(json.dumps(document), encoding="utf-8")

    def argv(self, **overrides):
        """CLI arguments; ``None`` drops an option, ``grader_tests`` maps to ``--grader-tests``."""
        values = {"catalog": self.catalog, "case": CASE_ID, "bundle": self.bundle, "package": "pkg",
                  "grader-tests": self.grader, "agent": self.agent, "runs-dir": self.runs, "run-id": "r1",
                  "verify-cmd": json.dumps(["never-run"]), "kill-grace": 1}
        values.update({key.replace("_", "-"): value for key, value in overrides.items()})
        return [part for key, value in values.items() if value is not None for part in ("--" + key, str(value))]

    def invoke(self, **overrides):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run.main(self.argv(**overrides))
        return code, out.getvalue(), err.getvalue()

    def assert_usage_failure(self, result, message):
        self.assertEqual(result, (2, "", message + "\n"))
        self.assertFalse(self.runs.exists(), "a usage error must not create the runs directory")

    def assert_usage_error(self, func, message, *args):
        with self.assertRaises(run.UsageError) as caught:
            func(*args)
        self.assertEqual(str(caught.exception), message)


class CatalogRejectionTests(RunnerCase):
    def test_unreadable_catalog_is_a_usage_error(self):
        directory = self.tmp / "dir.json"
        directory.mkdir()
        bad_json = self.tmp / "bad.json"
        bad_json.write_text("{not json")
        bad_utf8 = self.tmp / "utf8.json"
        bad_utf8.write_bytes(b"\xff\xfe\x00")
        for path in (self.tmp / "absent.json", directory, bad_json, bad_utf8):
            with self.subTest(path=path.name):
                message = "could not read catalog: " + str(path)
                self.assert_usage_error(run.load_case, message, path, CASE_ID)
                self.assert_usage_failure(self.invoke(catalog=path), message)

    def test_invalid_catalog_lists_every_validation_error(self):
        expected = {
            "[]": "catalog invalid: catalog must be an object",
            "{}": "catalog invalid: schema_version must be integer 1; cases must be a nonempty array",
        }
        for text, message in expected.items():
            with self.subTest(text=text):
                self.catalog.write_text(text)
                self.assert_usage_error(run.load_case, message, self.catalog, CASE_ID)
                self.assert_usage_failure(self.invoke(), message)

    def test_one_broken_field_is_named_in_the_error(self):
        self.write_catalog(edit=lambda document: document["cases"][0]["limits"].update(wall_seconds=0))
        message = "catalog invalid: cases[0].limits.wall_seconds is invalid or incomplete"
        self.assert_usage_error(run.load_case, message, self.catalog, CASE_ID)
        self.assert_usage_failure(self.invoke(), message)

    def test_draft_case_is_rejected_while_the_ready_case_loads(self):
        self.assertEqual(run.load_case(self.catalog, CASE_ID)["status"], "ready")
        message = "case is not ready: " + DRAFT_ID
        self.assert_usage_error(run.load_case, message, self.catalog, DRAFT_ID)
        self.assert_usage_failure(self.invoke(case=DRAFT_ID), message)

    def test_unknown_case_is_rejected(self):
        message = "case not found: ALG-999"
        self.assert_usage_error(run.load_case, message, self.catalog, "ALG-999")
        self.assert_usage_failure(self.invoke(case="ALG-999"), message)


class InputFileRejectionTests(RunnerCase):
    def test_agent_file_must_be_a_json_object(self):
        for label, text in {"array": "[]", "string": '"agent"', "number": "1", "null": "null"}.items():
            with self.subTest(label):
                self.agent.write_text(text)
                self.assert_usage_error(run.load_agent, "agent file must be a JSON object", self.agent)
                self.assert_usage_failure(self.invoke(), "agent file must be a JSON object")

    def test_unreadable_agent_file_is_a_usage_error(self):
        bad_utf8, bad_json = self.tmp / "utf8.json", self.tmp / "bad.json"
        bad_utf8.write_bytes(b"\xff\xfe\x00")
        bad_json.write_text("{not json")
        for path in (self.tmp / "absent.json", bad_utf8, bad_json):
            with self.subTest(path=path.name):
                message = "could not read agent file: " + str(path)
                self.assert_usage_error(run.load_agent, message, path)
                self.assert_usage_failure(self.invoke(agent=path), message)

    def test_missing_bundle_is_a_usage_error(self):
        for label, path in {"absent": self.tmp / "absent.tar", "directory": self.tmp}.items():
            with self.subTest(label):
                self.assert_usage_failure(self.invoke(bundle=path), "bundle not found: " + str(path))


class FakeProc:
    """Stands in for ``subprocess.Popen``: ``wait`` replays scripted outcomes."""

    def __init__(self, waits, returncode, pid=4242):
        self.pid, self.returncode = pid, returncode
        self.waits, self.wait_timeouts = list(waits), []

    def wait(self, timeout=None):
        self.wait_timeouts.append(timeout)
        outcome = self.waits.pop(0)
        if outcome is not None:
            raise outcome
        return self.returncode


class AgentProcessPathTests(RunnerCase):
    WALL, GRACE = 5, 3
    LOST_GROUP = (ProcessLookupError, PermissionError)

    def timeout(self):
        return subprocess.TimeoutExpired("agent", self.WALL)

    def run_fake(self, waits, kills, returncode=-15):
        proc = FakeProc(waits, returncode)
        killpg = mock.Mock(side_effect=kills)
        with mock.patch.object(run.subprocess, "Popen", return_value=proc) as popen, \
                mock.patch.object(run.os, "killpg", killpg), \
                mock.patch.object(run.time, "monotonic", side_effect=[10.0, 12.5]):
            result = run.run_agent(["agent"], str(self.tmp), {"K": "v"}, self.tmp / "o.txt", self.tmp / "e.txt",
                                   self.WALL, self.GRACE)
        self.assertEqual(result.pop("duration_seconds"), 2.5)
        return result, proc, killpg, popen

    def test_agent_is_started_in_its_own_session_with_redirected_output(self):
        result, _, _, popen = self.run_fake([None], [None], returncode=0)
        self.assertEqual(result, {"started": True, "exit_code": 0, "timed_out": False, "error": None})
        (argv,), kwargs = popen.call_args
        self.assertEqual(argv, ["agent"])
        self.assertEqual((kwargs["cwd"], kwargs["env"]), (str(self.tmp), {"K": "v"}))
        self.assertEqual((kwargs["stdin"], kwargs["start_new_session"]), (subprocess.DEVNULL, True))
        self.assertEqual((kwargs["stdout"].name, kwargs["stderr"].name),
                         (str(self.tmp / "o.txt"), str(self.tmp / "e.txt")))

    def test_sigterm_to_an_already_gone_group_is_ignored(self):
        for exc in self.LOST_GROUP:
            with self.subTest(exc=exc.__name__):
                result, proc, killpg, _ = self.run_fake([self.timeout(), None], [exc("gone"), None])
                self.assertEqual(result, {"started": True, "exit_code": -15, "timed_out": True, "error": None})
                self.assertEqual(killpg.call_args_list,
                                 [mock.call(4242, signal.SIGTERM), mock.call(4242, signal.SIGKILL)])
                self.assertEqual(proc.wait_timeouts, [self.WALL, self.GRACE])

    def test_sigkill_after_grace_to_an_already_gone_group_is_ignored(self):
        for exc in self.LOST_GROUP:
            with self.subTest(exc=exc.__name__):
                result, proc, killpg, _ = self.run_fake(
                    [self.timeout(), self.timeout(), None], [None, exc("gone"), None], returncode=-9)
                self.assertEqual(result, {"started": True, "exit_code": -9, "timed_out": True, "error": None})
                self.assertEqual(killpg.call_args_list, [mock.call(4242, signal.SIGTERM),
                                                         mock.call(4242, signal.SIGKILL),
                                                         mock.call(4242, signal.SIGKILL)])
                self.assertEqual(proc.wait_timeouts, [self.WALL, self.GRACE, None])

    def test_every_kill_site_may_fail_without_losing_the_result(self):
        for exc in self.LOST_GROUP:
            with self.subTest(exc=exc.__name__):
                result, proc, killpg, _ = self.run_fake(
                    [self.timeout(), self.timeout(), None], [exc("gone"), exc("gone"), exc("gone")], returncode=-9)
                self.assertEqual(result, {"started": True, "exit_code": -9, "timed_out": True, "error": None})
                self.assertEqual(killpg.call_count, 3)
                self.assertEqual(proc.wait_timeouts, [self.WALL, self.GRACE, None])

    def test_final_cleanup_kill_may_fail_after_a_normal_exit(self):
        for exc in self.LOST_GROUP:
            with self.subTest(exc=exc.__name__):
                result, proc, killpg, _ = self.run_fake([None], [exc("gone")], returncode=0)
                self.assertEqual(result, {"started": True, "exit_code": 0, "timed_out": False, "error": None})
                self.assertEqual(killpg.call_args_list, [mock.call(4242, signal.SIGKILL)])
                self.assertEqual(proc.wait_timeouts, [self.WALL])

    def test_unwritable_output_files_are_reported_without_starting_the_agent(self):
        missing, directory = self.tmp / "missing", self.tmp / "dir"
        directory.mkdir()
        cases = {
            "stdout in missing directory": (missing / "o.txt", self.tmp / "e.txt"),
            "stderr in missing directory": (self.tmp / "o.txt", missing / "e.txt"),
            "stderr is a directory": (self.tmp / "o.txt", directory),
        }
        for label, (stdout_path, stderr_path) in cases.items():
            with self.subTest(label):
                bad = next(path for path in (stdout_path, stderr_path) if not path.parent.exists() or path.is_dir())
                with self.assertRaises(OSError) as expected, open(bad, "w"):
                    pass
                with mock.patch.object(run.subprocess, "Popen") as popen:
                    result = run.run_agent(["agent"], str(self.tmp), {}, stdout_path, stderr_path, 5, 1)
                popen.assert_not_called()
                self.assertEqual(result, {"started": False, "exit_code": None, "timed_out": False,
                                          "duration_seconds": 0.0,
                                          "error": "cannot open output files: " + str(expected.exception)})

    def test_spawn_failure_reports_the_bare_oserror_text(self):
        with mock.patch.object(run.subprocess, "Popen", side_effect=OSError("exec format error")):
            result = run.run_agent(["agent"], str(self.tmp), {}, self.tmp / "o.txt", self.tmp / "e.txt", 5, 1)
        self.assertEqual(result, {"started": False, "exit_code": None, "timed_out": False,
                                  "duration_seconds": 0.0, "error": "exec format error"})
        self.assertTrue((self.tmp / "o.txt").is_file() and (self.tmp / "e.txt").is_file())


class GradeFailureTests(RunnerCase):
    NOTE = "verify record missing or invalid"
    IMAGE = "sha256:" + "a" * 64

    def verifier(self, payload=None, returncode=0):
        """A ``subprocess.run`` replacement that writes ``payload`` to the ``--out`` file."""
        def fake(cmd, **kwargs):
            if payload is not None:
                Path(cmd[cmd.index("--out") + 1]).write_text(payload, encoding="utf-8")
            return subprocess.CompletedProcess(cmd, returncode)
        return mock.Mock(side_effect=fake)

    def grade(self, runner, timeout=7):
        verify_cmd = ["verify-cmd", "-x"]
        with mock.patch.object(run.subprocess, "run", runner):
            result = run.grade(verify_cmd, self.IMAGE, self.tmp / "ws", "pkg", self.tmp / "tests",
                               self.tmp / "verify.json", timeout)
        self.assertEqual(verify_cmd, ["verify-cmd", "-x"])
        return result

    def test_verify_timeout_returns_a_note_and_ignores_a_stale_record(self):
        (self.tmp / "verify.json").write_text('{"status": "pass"}')
        runner = mock.Mock(side_effect=subprocess.TimeoutExpired("verify-cmd", 307))
        self.assertEqual(self.grade(runner), (None, "verify timed out"))
        expected = ["verify-cmd", "-x", "--image", self.IMAGE, "--workspace", str(self.tmp / "ws"),
                    "--package", "pkg", "--tests", str(self.tmp / "tests"), "--out", str(self.tmp / "verify.json"),
                    "--timeout", "7"]
        self.assertEqual(runner.call_args_list, [mock.call(
            expected, timeout=307, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)])

    def test_record_that_is_missing_or_not_a_json_object_is_invalid(self):
        payloads = {"missing": None, "empty": "", "malformed": "{not json", "array": "[]", "number": "1",
                    "string": '"pass"', "null": "null", "boolean": "true"}
        for label, payload in payloads.items():
            with self.subTest(label):
                (self.tmp / "verify.json").unlink(missing_ok=True)
                self.assertEqual(self.grade(self.verifier(payload)), (None, self.NOTE))

    def test_record_that_cannot_be_read_is_invalid(self):
        (self.tmp / "verify.json").mkdir()
        self.assertEqual(self.grade(self.verifier(None)), (None, self.NOTE))

    def test_any_json_object_is_returned_and_the_exit_code_is_not_trusted(self):
        for payload, returncode in (('{"status": "pass"}', 1), ('{"status": "weird"}', 0), ("{}", 3)):
            with self.subTest(payload=payload, returncode=returncode):
                self.assertEqual(self.grade(self.verifier(payload, returncode)), (json.loads(payload), None))
        (self.tmp / "verify.json").unlink()
        self.assertEqual(self.grade(self.verifier(None, returncode=0)), (None, self.NOTE))


class DefaultVerifyCommandTests(RunnerCase):
    DEFAULT = [sys.executable, "-m", "bench.verify"]

    def test_default_command_runs_the_verify_module_with_this_interpreter(self):
        self.assertEqual(run._verify_cmd_from(None), self.DEFAULT)

    def test_omitted_verify_cmd_is_passed_to_the_grader_and_recorded(self):
        seen = []

        def fake_grade(verify_cmd, image, workspace, package, grader_tests, out_path, timeout):
            seen.append(verify_cmd)
            record = {"status": "task_fail", "phase": "test", "counts": {"tests": 1, "failures": 1}, "note": "fake"}
            Path(out_path).write_text(json.dumps(record))
            return record, None

        with mock.patch.object(run, "grade", fake_grade):
            code, out, err = self.invoke(verify_cmd=None)
        run_dir = self.runs.resolve() / CASE_ID / "r1"
        self.assertEqual((code, out, err), (1, f"task_fail graded {run_dir}\n", ""))
        self.assertEqual(seen, [self.DEFAULT])
        # the real run_agent ran a no-op child; its final group kill went to the guard, not a process
        self.assertEqual([call.args[1] for call in self.killpg_guard.call_args_list], [signal.SIGKILL])
        self.assertEqual(json.loads((run_dir / "run.json").read_text())["verify_cmd"], self.DEFAULT)


class StartFailureWithChangedInputTests(RunnerCase):
    """An agent that never started cannot be blamed for a bundle, grader or catalog change."""

    def tamper(self, kind):
        if kind == "bundle":
            self.bundle.write_bytes(self.bundle.read_bytes() + b"x")
        elif kind == "grader_tests":
            (self.grader / "test_hidden.cpp").write_text("// changed\n")
        else:
            self.catalog.write_text(self.catalog.read_text() + "\n")

    def run_with_fake_agent(self, kind, started):
        def fake_agent(argv, cwd, env, stdout_path, stderr_path, wall_seconds, kill_grace=10):
            self.tamper(kind)
            return dict(START_FAILURE, started=True, error=None) if started else dict(START_FAILURE)

        with mock.patch.object(run, "run_agent", fake_agent), mock.patch.object(run, "grade") as grade:
            code, out, err = self.invoke(run_id="r-" + kind.replace("_", "-"))
        run_dir = self.runs.resolve() / CASE_ID / ("r-" + kind.replace("_", "-"))
        return code, out, err, run_dir, grade

    def test_unstarted_agent_stays_an_infra_error(self):
        for kind in ("bundle", "grader_tests", "catalog"):
            with self.subTest(kind):
                self.reset_inputs()
                code, out, err, run_dir, grade = self.run_with_fake_agent(kind, started=False)
                self.assertEqual((code, out, err), (3, f"infra_error agent_start_failed {run_dir}\n", ""))
                grade.assert_not_called()
                record = json.loads((run_dir / "run.json").read_text())
                self.assertEqual((record["status"], record["status_reason"], record["graded"]),
                                 ("infra_error", "agent_start_failed", False))
                self.assertEqual((record["verify"], record["verify_note"]), (None, None))
                self.assertEqual(record["agent_result"], START_FAILURE)
                self.assertEqual((run_dir / "changes.patch").read_text(), "")

    def test_started_agent_is_blamed_for_the_same_change(self):
        for kind in ("bundle", "grader_tests", "catalog"):
            with self.subTest(kind):
                self.reset_inputs()
                code, out, err, run_dir, grade = self.run_with_fake_agent(kind, started=True)
                self.assertEqual((code, out, err), (1, f"invalid_submission {kind}_changed {run_dir}\n", ""))
                grade.assert_not_called()
                record = json.loads((run_dir / "run.json").read_text())
                self.assertEqual((record["status"], record["status_reason"], record["graded"]),
                                 ("invalid_submission", kind + "_changed", False))


class ModuleEntryTests(RunnerCase):
    def run_module(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", "bench.run", *args], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)

    def test_module_guard_help_exits_0(self):
        result = self.run_module("--help")
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertTrue(" ".join(result.stdout.split()).startswith("usage: python3 -m bench.run "), result.stdout)

    def test_module_guard_exits_with_the_usage_error_code_and_message(self):
        absent = self.tmp / "absent.json"
        result = self.run_module(*self.argv(catalog=absent))
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertEqual(result.stderr, "could not read catalog: " + str(absent) + "\n")
        self.assertFalse(self.runs.exists())

    def test_module_guard_in_process_exits_with_main_return_value(self):
        # coverage does not follow the subprocess above, so run the guard once in-process too
        absent = self.tmp / "absent.json"
        err = io.StringIO()
        with mock.patch.object(sys, "argv", ["bench.run", *self.argv(catalog=absent)]), \
                mock.patch.dict(sys.modules), contextlib.redirect_stderr(err):
            sys.modules.pop("bench.run")
            with self.assertRaises(SystemExit) as caught:
                runpy.run_module("bench.run", run_name="__main__")
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(err.getvalue(), "could not read catalog: " + str(absent) + "\n")


if __name__ == "__main__":
    unittest.main()
