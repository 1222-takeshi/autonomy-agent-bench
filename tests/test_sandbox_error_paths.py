"""Pins the spawn-failure, early-signal and transcript-skip paths of bench.sandbox.

``docker`` and ``popen`` are replaced by fakes that raise ``OSError`` or
``subprocess.TimeoutExpired`` on demand, so no Docker, bwrap, container or
network is started and no signal reaches a real process. Every input is a
synthetic value in a temporary directory.
"""
import contextlib
import io
import json
import os
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import bench.sandbox as sandbox

ROOT = Path(__file__).resolve().parents[1]
KEY_TEXT = "key-file-secret-0123456789"  # public-check: allow token
ENDPOINT = "http://192.0.2.10:18888"
LOGS = ("docker", "logs")
READY = "ready 18888\n"
TEARDOWN = [["docker", "rm", "-f", "aab-egress-r1"], ["docker", "rm", "-f", "aab-agent-r1"],
            ["docker", "network", "rm", "aab-net-r1"]]
EMPTY = {"output_tokens": None, "input_tokens": None, "cache_read_input_tokens": None, "tool_calls": 0, "num_turns": None,
         "result_subtype": None, "is_error": None, "transcript_lines": 0}
NO_USAGE = dict(EMPTY, tool_calls=None, egress_responses=[], schema_version=sandbox.SCHEMA_VERSION,
                source="transcript+egress", client="claude-code")
SPAWN_FAILURES = (OSError("docker is not installed"), FileNotFoundError(2, "No such file", "docker"),
                  subprocess.TimeoutExpired(["docker"], 120))


def line(obj):
    return json.dumps(obj) + "\n"


RESULT = line({"type": "result", "subtype": "success", "is_error": False, "num_turns": 3,
               "usage": {"input_tokens": 100, "output_tokens": 50}})
TOOL_USE = line({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1"}]}})


class FakeProc:
    """Stands in for a Popen whose stdout yields ``lines`` and then raises ``error`` (when given)."""

    def __init__(self, lines, code, error=None):
        self.stdout, self._code = self._stream(list(lines), error), code

    @staticmethod
    def _stream(lines, error):
        yield from lines
        if error is not None:
            raise error

    def wait(self):
        return self._code


class SandboxErrorCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="test-sandbox-errors-")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "ws").mkdir()
        (self.tmp / "usage").mkdir()
        self.task = self.tmp / "ws" / "TASK.md"
        self.task.write_text("do the task\n")
        self.usage = self.tmp / "usage" / "usage.json"
        self.key = self.tmp / "token"
        self.key.write_text(KEY_TEXT)
        self.key.chmod(0o600)
        self.env = {"BENCH_RUN_ID": "r1", "BENCH_WORKSPACE": str(self.tmp / "ws"), "BENCH_TASK_FILE": str(self.task),
                    "BENCH_USAGE_FILE": str(self.usage), "BENCH_TOOL_CALLS": "200",
                    "BENCH_WALL_SECONDS": "3600", "BENCH_EDITABLE_PATHS": json.dumps(["src"])}
        self.args = SimpleNamespace(agent_image="agent:img", egress_image="egress:img", endpoint=ENDPOINT,
                                    key_file=str(self.key), model="m-1", max_turns=200, memory="8g", cpus="4",
                                    auth_style="both", client_auth="api-key")
        for signum in (signal.SIGTERM, signal.SIGINT):
            self.addCleanup(signal.signal, signum, signal.getsignal(signum) or signal.SIG_DFL)
        patcher = mock.patch.object(time, "sleep")
        self.sleep = patcher.start()
        self.addCleanup(patcher.stop)
        self.reset()

    def reset(self):
        """Forget the recorded calls; every ``docker`` call succeeds and the gateway log says ready."""
        self.events, self.popens, self.out, self.hook = [], [], io.StringIO(), None
        self.outcomes = {LOGS: [READY], ("docker", "network", "inspect"): ['[{"Internal": true, "Driver": "bridge", "IPAM": {"Config": [{}]}}]']}
        self.popen_error = None
        self.sleep.reset_mock()

    def docker(self, argv, **kwargs):
        """Fake ``subprocess.run``: ``self.outcomes[prefix]`` is a queue of exceptions, exit codes or log text."""
        self.events.append(list(argv))
        if self.hook is not None:
            hook, self.hook = self.hook, None
            hook()
        code, stdout = 0, ""
        for prefix, queue in self.outcomes.items():
            if tuple(argv[:len(prefix)]) == prefix:
                outcome = queue.pop(0) if len(queue) > 1 else queue[0]
                if isinstance(outcome, BaseException):
                    raise outcome
                code, stdout = (0, outcome) if isinstance(outcome, str) else (outcome, "")
        return subprocess.CompletedProcess(argv, code, stdout, "")

    def popen(self, argv, **kwargs):
        self.popens.append(list(argv))
        if self.popen_error is not None:
            raise self.popen_error
        return FakeProc(self.lines, self.code, self.stream_error)

    def run_it(self, lines=(), code=0, stream_error=None):
        self.lines, self.code, self.stream_error = list(lines), code, stream_error
        return sandbox.run_sandbox(self.args, self.env, docker=self.docker, popen=self.popen, out=self.out)

    def log_polls(self):
        return self.events.count(["docker", "logs", "aab-egress-r1"])

    def assert_failed_before_the_agent(self, code, setup_calls):
        """The setup exit code, the agent never started, teardown ran last and an empty usage file was written."""
        self.assertEqual(code, sandbox.SETUP_FAILED_EXIT)
        self.assertEqual(self.popens, [])
        self.assertEqual(self.out.getvalue(), "")
        self.assertEqual(len(self.events), setup_calls + 3, self.events)
        self.assertEqual(self.events[-3:], TEARDOWN)
        self.assertEqual(json.loads(self.usage.read_text()), NO_USAGE)


class EgressPollFailureTests(SandboxErrorCase):
    def test_a_failed_poll_counts_as_not_ready_and_polling_continues(self):
        self.outcomes[LOGS] = [OSError("docker gone"), subprocess.TimeoutExpired(list(LOGS), 10),
                               "starting\n", READY]
        self.assertEqual(self.run_it([RESULT], code=0), 0)
        self.assertEqual(self.log_polls(), 5)
        self.assertEqual(self.sleep.call_args_list, [mock.call(1)] * 3)
        self.assertEqual(len(self.popens), 1)
        self.assertEqual(self.out.getvalue(), RESULT)
        self.assertIsNone(json.loads(self.usage.read_text())["output_tokens"])

    def test_a_poll_that_always_fails_ends_in_exit_3_after_15_attempts(self):
        for failure in SPAWN_FAILURES:
            with self.subTest(failure=repr(failure)):
                self.reset()
                self.outcomes[LOGS] = [failure]
                code = self.run_it([RESULT], code=0)
                self.assertEqual(self.log_polls(), 15)
                self.assertEqual(self.sleep.call_args_list, [mock.call(1)] * 15)
                self.assert_failed_before_the_agent(code, setup_calls=4 + 15)

    def test_a_poll_that_fails_on_the_last_attempt_is_not_ready(self):
        self.outcomes[LOGS] = ["starting\n"] * 14 + [OSError("docker gone")]
        self.assert_failed_before_the_agent(self.run_it([RESULT]), setup_calls=4 + 15)

    def test_the_ready_line_may_follow_other_log_lines(self):
        self.outcomes[LOGS] = ["pulling image\nlistening\n" + READY]
        self.assertEqual(self.run_it([RESULT]), 0)
        self.assertEqual(self.log_polls(), 2)
        self.assertEqual(len(self.popens), 1)

    def test_a_ready_line_on_the_last_attempt_still_counts(self):
        self.outcomes[LOGS] = [OSError("docker gone")] * 14 + [READY]
        self.assertEqual(self.run_it([RESULT]), 0)
        self.assertEqual(self.log_polls(), 16)
        self.assertEqual(len(self.popens), 1)


class SpawnFailureTests(SandboxErrorCase):
    def test_a_setup_command_that_cannot_run_ends_in_exit_3_without_an_agent(self):
        setups = {"network create": (("docker", "network", "create"), 1),
                  "network inspect": (("docker", "network", "inspect"), 2),
                  "egress run": (("docker", "run"), 3),
                  "network connect": (("docker", "network", "connect"), 4)}
        for label, (prefix, setup_calls) in setups.items():
            for failure in SPAWN_FAILURES:
                with self.subTest(step=label, failure=repr(failure)):
                    self.reset()
                    self.outcomes[prefix] = [failure]
                    self.assert_failed_before_the_agent(self.run_it([RESULT]), setup_calls)
                    self.assertEqual(self.log_polls(), 0)

    def test_an_unexpected_exception_still_tears_down_and_exits_3(self):
        for failure in (ValueError("boom"), RuntimeError("boom"), KeyError("boom")):
            with self.subTest(failure=repr(failure)):
                self.reset()
                self.outcomes[("docker", "run")] = [failure]
                self.assert_failed_before_the_agent(self.run_it([RESULT]), setup_calls=3)

    def test_an_agent_that_cannot_be_spawned_ends_in_exit_3_with_the_usage_written(self):
        for failure in SPAWN_FAILURES[:2]:
            with self.subTest(failure=repr(failure)):
                self.reset()
                self.popen_error = failure
                code = self.run_it([RESULT])
                self.assertEqual(code, sandbox.SETUP_FAILED_EXIT)
                self.assertEqual(len(self.popens), 1)
                self.assertEqual(self.out.getvalue(), "")
                self.assertEqual(self.events[-3:], TEARDOWN)
                self.assertEqual(json.loads(self.usage.read_text()), NO_USAGE)

    def test_a_stream_that_breaks_midway_keeps_the_partial_transcript(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = self.run_it([TOOL_USE, RESULT], code=0, stream_error=OSError("pipe closed"))
        self.assertEqual(code, 3)
        self.assertEqual(err.getvalue(), "sandbox failed after agent launch\n")
        self.assertEqual(len(self.popens), 1)
        self.assertEqual(self.events[-3:], TEARDOWN)
        usage = json.loads(self.usage.read_text())
        self.assertEqual((usage["transcript_lines"], usage["num_turns"]), (2, 3))


class EarlySignalTests(SandboxErrorCase):
    def test_a_signal_before_the_agent_starts_cancels_setup_and_runs_teardown(self):
        for signum in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(signal=signum.name):
                self.reset()
                handled = []
                original = signal.getsignal(signum)

                def hook():
                    handler = signal.getsignal(signum)
                    # only a handler the module installed may be called: the one that was there before (the default
                    # SIGINT handler, or the runner's under ``unittest -c``) would raise KeyboardInterrupt
                    installed = callable(handler) and handler not in (original, signal.default_int_handler)
                    handled.append(installed)
                    if installed:
                        handler(signum, None)

                self.hook = hook
                self.assertEqual(self.run_it([RESULT], code=0), sandbox.SETUP_FAILED_EXIT)
                self.assertEqual(handled, [True])
                self.assertFalse(self.popens)
                self.assertEqual([argv for argv in self.events if argv[:2] == ["docker", "kill"]], [])
                self.assertEqual(self.events[0][:3], ["docker", "network", "create"])
                self.assertEqual(self.events[-3:], TEARDOWN)
                self.assertEqual(json.loads(self.usage.read_text())["source"], "transcript+egress")


class HandlerRestoreTests(SandboxErrorCase):
    SIGNALS = (signal.SIGTERM, signal.SIGINT)

    def setUp(self):
        super().setUp()
        # distinct non-default handlers, so that "back to the default" or "the other signal's handler" is visible
        # (under unittest SIGTERM is already SIG_DFL); the base class restores the originals on cleanup
        for signum in self.SIGNALS:
            signal.signal(signum, lambda received, frame: None)

    def installed_during_the_run(self):
        seen = {}

        def hook():
            seen.update({signum: signal.getsignal(signum) for signum in self.SIGNALS})
        self.hook = hook
        return seen

    def test_handlers_are_restored_after_a_clean_run(self):
        before = {signum: signal.getsignal(signum) for signum in self.SIGNALS}
        seen = self.installed_during_the_run()
        self.assertEqual(self.run_it([RESULT], code=0), 0)
        for signum in self.SIGNALS:
            self.assertIsNot(seen[signum], before[signum], signum.name)
            self.assertIs(signal.getsignal(signum), before[signum], signum.name)

    def test_handlers_are_restored_after_a_failed_setup(self):
        before = {signum: signal.getsignal(signum) for signum in self.SIGNALS}
        seen = self.installed_during_the_run()
        self.outcomes[("docker", "network", "create")] = [OSError("docker gone")]
        self.assertEqual(self.run_it([RESULT]), sandbox.SETUP_FAILED_EXIT)
        for signum in self.SIGNALS:
            self.assertIsNot(seen[signum], before[signum], signum.name)
            self.assertIs(signal.getsignal(signum), before[signum], signum.name)


class TranscriptSkipTests(unittest.TestCase):
    def test_entries_that_are_not_text_are_skipped_without_raising(self):
        lines = [None, 7, b'{"type": "result", "subtype": "bytes"}\n', {"type": "result", "subtype": "dict"},
                 ["{}"], TOOL_USE, RESULT]
        parsed = sandbox.parse_transcript(iter(lines))
        self.assertEqual(parsed, dict(EMPTY, output_tokens=50, input_tokens=100, tool_calls=1, num_turns=3,
                                      result_subtype="success", is_error=False, transcript_lines=2))

    def test_a_decoded_value_that_is_not_an_object_is_not_counted(self):
        # a line starting with "{" always decodes to an object, so only a patched decoder reaches this guard
        with mock.patch.object(sandbox.json, "loads", return_value=[{"type": "result"}]) as loads:
            parsed = sandbox.parse_transcript(['{"type": "result", "subtype": "x"}\n'])
        loads.assert_called_once()
        self.assertEqual(parsed, EMPTY)


class ModuleEntryTests(unittest.TestCase):
    ARGV = ["--agent-image", "agent:img", "--egress-image", "egress:img", "--endpoint", ENDPOINT,
            "--key-file", "/nonexistent/token", "--model", "m-1", "--max-turns", "1"]
    MESSAGE = "missing BENCH_RUN_ID\n"

    def test_module_guard_exits_2_with_the_usage_error_before_any_docker_call(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("BENCH_")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        result = subprocess.run([sys.executable, "-m", "bench.sandbox", *self.ARGV], cwd=ROOT, env=env,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (2, "", self.MESSAGE))

    def test_module_guard_in_process_exits_with_main_return_value(self):
        # coverage does not follow the subprocess above, so run the guard once in-process too
        err = io.StringIO()
        with mock.patch.object(sys, "argv", ["bench.sandbox", *self.ARGV]), mock.patch.dict(sys.modules), \
                mock.patch.dict(os.environ, {}, clear=True), contextlib.redirect_stderr(err):
            sys.modules.pop("bench.sandbox")
            with self.assertRaises(SystemExit) as caught:
                runpy.run_module("bench.sandbox", run_name="__main__")
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(err.getvalue(), self.MESSAGE)


if __name__ == "__main__":
    unittest.main()
