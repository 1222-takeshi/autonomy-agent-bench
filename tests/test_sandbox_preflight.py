"""Pins that ``bench.sandbox`` rejects bad arguments before any docker call.

An argument the launcher can check without Docker (the endpoint, ``max_turns``,
an absolute workspace, key file and prompt file, the client auth mode) must fail
as a ``UsageError`` -- exit 2 with one stderr line -- before ``docker network
create`` runs, so no network, container, prompt or usage file is left behind.
``docker`` and ``popen`` are fakes: no Docker, container or network is touched and
no signal is sent, and every input is a synthetic value in a temporary directory.
"""
import contextlib
import io
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import bench.sandbox as sandbox

FAKE_KEY = "test-key-not-real"
ENDPOINT = "http://192.0.2.10:18888"
UPSTREAM = ("http", "192.0.2.10", 18888)
BUILDERS = ("parse_endpoint", "egress_argv", "agent_argv", "client_command")
RESULT = json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 3,
                     "usage": {"input_tokens": 100, "output_tokens": 50}}) + "\n"

Case = namedtuple("Case", "label apply reason via_main")


def bad_endpoint(test):
    test.args.endpoint = "ftp://192.0.2.10:18888"


def bad_max_turns(test):
    test.args.max_turns = 0


def relative_workspace(test):
    test.env["BENCH_WORKSPACE"] = "ws"


def relative_key_file(test):
    os.chdir(test.tmp)
    test.args.key_file = "token"


def relative_usage_file(test):
    os.chdir(test.tmp)
    test.env["BENCH_USAGE_FILE"] = "usage/usage.json"


def unknown_client_auth(test):
    test.args.client_auth = "password"


# ``via_main`` is false where ``main`` itself would already refuse the value (argparse choices).
BAD_ARGUMENTS = (
    Case("invalid endpoint", bad_endpoint, "invalid endpoint", True),
    Case("max_turns below 1", bad_max_turns, "max_turns must be a positive int", True),
    Case("relative workspace", relative_workspace, "workspace and prompt file must be absolute", True),
    Case("relative key file", relative_key_file, "egress source and key file must be absolute", True),
    Case("relative usage file", relative_usage_file, "workspace and prompt file must be absolute", True),
    Case("unknown client auth", unknown_client_auth, "client_auth", False),
)


class FakeProc:
    """Stands in for a Popen whose stdout yields ``lines``."""

    def __init__(self, lines, code):
        self.stdout, self._code = iter(list(lines)), code

    def wait(self):
        return self._code


class PreflightCase(unittest.TestCase):
    def setUp(self):
        self.start_cwd = os.getcwd()
        self.addCleanup(os.chdir, self.start_cwd)
        for signum in (signal.SIGTERM, signal.SIGINT):
            self.addCleanup(signal.signal, signum, signal.getsignal(signum) or signal.SIG_DFL)
        patcher = mock.patch.object(time, "sleep")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.build()

    def build(self):
        """Create a fresh synthetic workspace, key file, environment and arguments."""
        os.chdir(self.start_cwd)
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="test-sandbox-preflight-")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "ws").mkdir()
        (self.tmp / "usage").mkdir()
        self.task = self.tmp / "ws" / "TASK.md"
        self.task.write_text("do the task\n")
        self.usage = self.tmp / "usage" / "usage.json"
        self.prompt = self.usage.with_name("prompt.md")
        self.key = self.tmp / "token"
        self.key.write_text(FAKE_KEY)
        self.key.chmod(0o600)
        self.env = {"BENCH_RUN_ID": "r1", "BENCH_WORKSPACE": str(self.tmp / "ws"),
                    "BENCH_TASK_FILE": str(self.task), "BENCH_USAGE_FILE": str(self.usage),
                    "BENCH_TOOL_CALLS": "200", "BENCH_WALL_SECONDS": "3600",
                    "BENCH_EDITABLE_PATHS": json.dumps(["src"])}
        self.args = SimpleNamespace(agent_image="agent:img", egress_image="egress:img", endpoint=ENDPOINT,
                                    key_file=str(self.key), model="m-1", max_turns=200, memory="8g", cpus="4",
                                    auth_style="both", client_auth="api-key")
        self.events, self.out = [], io.StringIO()

    def docker(self, argv, **kwargs):
        self.events.append(("docker", list(argv)))
        stdout = {("network", "inspect"): '[{"Internal": true, "Driver": "bridge", "IPAM": {"Config": [{}]}}]'}.get(tuple(argv[1:3]), "")
        if argv[:2] == ["docker", "logs"]:
            stdout = "ready 18888\n"
        return subprocess.CompletedProcess(argv, 0, stdout, "")

    def popen(self, argv, **kwargs):
        self.events.append(("popen", list(argv)))
        return FakeProc([RESULT], 0)

    def run_it(self):
        return sandbox.run_sandbox(self.args, self.env, docker=self.docker, popen=self.popen, out=self.out)

    def call_main(self):
        """Run ``sandbox.main`` with the fakes injected; return ``(exit code, stderr text)``."""
        real = sandbox.run_sandbox
        argv = ["--agent-image", self.args.agent_image, "--egress-image", self.args.egress_image,
                "--endpoint", self.args.endpoint, "--key-file", self.args.key_file,
                "--model", self.args.model, "--max-turns", str(self.args.max_turns)]

        def run_sandbox(args, environ):
            return real(args, self.env, docker=self.docker, popen=self.popen, out=self.out)

        err = io.StringIO()
        with mock.patch.object(sandbox, "run_sandbox", run_sandbox), contextlib.redirect_stderr(err):
            code = sandbox.main(argv)
        return code, err.getvalue()

    def tree(self):
        return sorted(str(path.relative_to(self.tmp)) for path in self.tmp.rglob("*"))


class BadArgumentTests(PreflightCase):
    def test_run_sandbox_raises_usage_error_before_any_docker_call(self):
        for case in BAD_ARGUMENTS:
            with self.subTest(case.label):
                self.build()
                case.apply(self)
                with self.assertRaises(sandbox.UsageError) as raised:
                    self.run_it()
                self.assertIn(case.reason, str(raised.exception))
                self.assertEqual(self.events, [])

    def test_main_exits_2_with_one_stderr_line_and_no_docker_call(self):
        for case in BAD_ARGUMENTS:
            if not case.via_main:
                continue
            with self.subTest(case.label):
                self.build()
                case.apply(self)
                code, err = self.call_main()
                self.assertEqual(code, 2)
                self.assertEqual(len(err.splitlines()), 1)
                self.assertIn(case.reason, err)
                self.assertEqual(self.events, [])
                self.assertEqual(self.out.getvalue(), "")

    def test_no_file_or_resource_is_left_behind(self):
        for case in BAD_ARGUMENTS:
            with self.subTest(case.label):
                self.build()
                case.apply(self)
                before = self.tree()
                handlers = [signal.getsignal(signum) for signum in (signal.SIGTERM, signal.SIGINT)]
                with self.assertRaises(sandbox.UsageError):
                    self.run_it()
                self.assertEqual([signal.getsignal(signum) for signum in (signal.SIGTERM, signal.SIGINT)], handlers)
                self.assertEqual(self.tree(), before)
                self.assertFalse(self.prompt.exists())
                self.assertFalse(self.usage.exists())
                self.assertEqual(self.events, [])

    def test_environment_and_key_errors_still_win_over_argument_errors(self):
        def missing_run_id(test):
            del test.env["BENCH_RUN_ID"]

        def zero_wall_seconds(test):
            test.env["BENCH_WALL_SECONDS"] = "0"

        def invalid_run_id(test):
            test.env["BENCH_RUN_ID"] = "a b"

        def loose_key_file(test):
            test.key.chmod(0o644)

        def missing_key_file(test):
            test.args.key_file = str(test.tmp / "missing")

        problems = (("missing run id", missing_run_id, "missing BENCH_RUN_ID"),
                    ("zero wall seconds", zero_wall_seconds, "BENCH_WALL_SECONDS"),
                    ("invalid run id", invalid_run_id, "invalid run id"),
                    ("loose key file", loose_key_file, "key file must be a regular file"),
                    ("missing key file", missing_key_file, "key file must be a regular file"))
        for label, apply, reason in problems:
            with self.subTest(label):
                self.build()
                self.args.endpoint, self.args.max_turns = "ftp://192.0.2.10:18888", 0
                self.env["BENCH_WORKSPACE"] = "ws"
                apply(self)
                with self.assertRaises(sandbox.UsageError) as raised:
                    self.run_it()
                self.assertIn(reason, str(raised.exception))
                self.assertEqual(self.events, [])
                self.assertFalse(self.prompt.exists())


class NormalArgumentTests(PreflightCase):
    def test_normal_arguments_keep_the_docker_call_sequence(self):
        self.assertEqual(self.run_it(), 0)
        egress_src = str(Path(sandbox.__file__).with_name("egress.py").resolve())
        names = sandbox.names("r1")
        self.assertEqual(self.events[1][1][:4], ["docker", "network", "inspect", "aab-net-r1"])
        self.assertEqual(self.events[:1] + self.events[2:], [
            ("docker", sandbox.network_create_argv(names)),
            ("docker", sandbox.egress_argv(names, "egress:img", egress_src, str(self.key),
                                           UPSTREAM, model="m-1")),
            ("docker", ["docker", "network", "connect", "bridge", "aab-egress-r1"]),
            ("docker", ["docker", "logs", "aab-egress-r1"]),
            ("popen", sandbox.agent_argv(names, "agent:img", str(self.tmp / "ws"), str(self.prompt),
                                         "m-1", 200, "8g", "4")),
            ("docker", ["docker", "stop", "--time", "2", names["egress"]]),
            ("docker", ["docker", "logs", names["egress"]]),
            *[("docker", argv) for argv in sandbox.teardown_argvs(names)]])
        self.assertEqual(sorted(os.listdir(self.usage.parent)), ["prompt.md", "usage.json"])

    def test_non_default_arguments_reach_the_argvs_unchanged(self):
        self.args.egress_image, self.args.agent_image = "egress:other", "agent:{case}"
        self.args.endpoint, self.args.model, self.args.max_turns = "https://api.example.test", "m-2", 7
        self.args.memory, self.args.cpus = "2g", "1"
        self.args.auth_style, self.args.client_auth = "bearer", "oauth"
        self.env["BENCH_CASE_ID"] = "CASE-9"
        self.assertEqual(self.run_it(), 0)
        egress_src = str(Path(sandbox.__file__).with_name("egress.py").resolve())
        names = sandbox.names("r1")
        egress = sandbox.egress_argv(names, "egress:other", egress_src, str(self.key),
                                     ("https", "api.example.test", 443), "bearer", model="m-2")
        agent = sandbox.agent_argv(names, "agent:case-9", str(self.tmp / "ws"), str(self.prompt),
                                   "m-2", 7, "2g", "1", "oauth")
        self.assertEqual([argv for kind, argv in self.events if kind == "popen"], [agent])
        self.assertEqual([argv for kind, argv in self.events if kind == "docker" and argv[:2] == ["docker", "run"]],
                         [egress])
        self.assertEqual(egress[-4:], ["--auth-style", "bearer", "--anthropic-model", "m-2"])
        self.assertIn("18888=api.example.test:443", egress)
        self.assertIn("egress:other", egress)
        self.assertIn("agent:case-9", agent)
        self.assertEqual(agent[agent.index("--memory") + 1], "2g")
        self.assertEqual(agent[agent.index("--cpus") + 1], "1")
        self.assertIn("CLAUDE_CODE_OAUTH_TOKEN=" + sandbox.DUMMY_OAUTH_TOKEN, agent)
        self.assertEqual(agent[-5:-3], ["m-2", "7"])

    def test_a_missing_client_auth_attribute_defaults_to_api_key(self):
        del self.args.client_auth
        self.assertEqual(self.run_it(), 0)
        names = sandbox.names("r1")
        agent = sandbox.agent_argv(names, "agent:img", str(self.tmp / "ws"), str(self.prompt),
                                   "m-1", 200, "8g", "4", "api-key")
        self.assertEqual([argv for kind, argv in self.events if kind == "popen"], [agent])
        self.assertIn("ANTHROPIC_API_KEY=" + sandbox.DUMMY_KEY, agent)
        self.assertNotIn("CLAUDE_CODE_OAUTH_TOKEN=" + sandbox.DUMMY_OAUTH_TOKEN, agent)

    def test_every_argv_is_built_before_the_first_docker_call(self):
        order = []

        def recording(name):
            original = getattr(sandbox, name)

            def wrapper(*args, **kwargs):
                order.append(name)
                return original(*args, **kwargs)

            return wrapper

        def docker(argv, **kwargs):
            order.append("docker " + " ".join(argv[1:3]))
            return self.docker(argv, **kwargs)

        def popen(argv, **kwargs):
            order.append("popen")
            return self.popen(argv, **kwargs)

        with contextlib.ExitStack() as stack:
            for name in BUILDERS:
                stack.enter_context(mock.patch.object(sandbox, name, recording(name)))
            self.assertEqual(sandbox.run_sandbox(self.args, self.env, docker=docker, popen=popen, out=self.out), 0)
        first_docker = next(i for i, step in enumerate(order) if step.startswith("docker "))
        self.assertEqual(sorted(order[:first_docker]), sorted(BUILDERS))
        self.assertEqual(order[first_docker], "docker network create")
        self.assertEqual(sorted(step for step in order if step in BUILDERS), sorted(BUILDERS))


if __name__ == "__main__":
    unittest.main()
