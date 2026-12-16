import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bench import opencode, run, sandbox


def event(kind, **part):
    return json.dumps({"type": kind, "sessionID": "test-session", "part": part}) + "\n"


class TranscriptTests(unittest.TestCase):
    def test_multiple_steps_use_reported_input_and_output_only(self):
        usage = opencode.parse_transcript([
            event("step_start"),
            event("unknown", tokens={"output": 999}),
            event("step_finish", tokens={"input": 10, "output": 5, "reasoning": 4,
                                         "cache": {"read": 8}}, cost=0.5),
            "{broken\n", "[]", None,
            event("step_finish", tokens={"input": 0, "output": 4}),
            event("error"),
        ])
        self.assertEqual(usage, {
            "input_tokens": 10, "output_tokens": 9, "tool_calls": 0, "num_turns": 2,
            "result_subtype": None, "is_error": True, "transcript_lines": 5,
        })

    def test_missing_usage_is_null_instead_of_zero_or_partial_total(self):
        for bad in (None, False, True, "2", -1, 2.5):
            with self.subTest(bad=bad):
                usage = opencode.parse_transcript([
                    event("step_finish", tokens={"input": 4, "output": 3}),
                    event("step_finish", tokens={"input": 2, "output": bad}),
                ])
                self.assertIsNone(usage["output_tokens"])
                self.assertEqual(usage["input_tokens"], 6)
        for lines in ([], [event("text", text="example")],
                      [event("step_finish", tokens=[])], ['{"type":"step_finish","part":null}']):
            with self.subTest(lines=lines):
                usage = opencode.parse_transcript(lines)
                self.assertIsNone(usage["input_tokens"])
                self.assertIsNone(usage["output_tokens"])

    def test_reported_zero_is_a_measured_value(self):
        usage = opencode.parse_transcript([event("step_finish", tokens={"input": 0, "output": 0})])
        self.assertEqual((usage["input_tokens"], usage["output_tokens"]), (0, 0))

    def test_tool_snapshots_share_ids_but_separate_sessions_do_not(self):
        lines = [
            event("tool_use", callID="call-1", id="part-1", state={"status": "running"}),
            event("tool_use", callID="call-1", id="part-1", state={"status": "completed"}),
            event("tool_use", id="part-1"),
            event("tool_use", callID="call-2", id="part-2"),
            '{"type":"tool_use","part":{"sessionID":"other","callID":"call-1","id":"part-1"}}',
            '{"type":"tool_use","part":{"callID":"call-1"}}',
            '{"type":"tool_use","part":{"callID":"call-1"}}',
            event("tool_use", id={}),
            event("text", text=event("tool_use", callID="call-3")),
        ]
        self.assertEqual(opencode.parse_transcript(lines)["tool_calls"], 5)


class ConfigTests(unittest.TestCase):
    def test_assumed_unverified_provider_schema_uses_fixed_gateway(self):
        for model, path in (("org/hosted-model", "/api/v1"), ("quantized-local", "/v1")):
            with self.subTest(model=model):
                base_url = "http://egress:18888" + path
                config = opencode.provider_config(model, base_url, sandbox.EGRESS_PORT)
                self.assertEqual(config["providers"], {
                    "bench": {
                        "package": "@opencode/ai/providers/openai-compatible",
                        "settings": {"baseURL": base_url, "apiKey": "bench-dummy"},
                        "models": {model: {"name": model}},
                    },
                })
                self.assertEqual(config["enabled_providers"], ["bench"])

    def test_selector_preserves_model_punctuation_and_variant(self):
        _, command = opencode.client_args("org/model:tag+q4", "0.fast_v-2", "/v1", sandbox.EGRESS_PORT)
        self.assertEqual(command[-1], "bench/org/model:tag+q4#0.fast_v-2")

    def test_rejects_unsafe_or_invalid_base_urls(self):
        for url in ("https://example.test/v1", "http://egress:80/v1", "http://egress:18888",
                    "http://egress:18888/v1/", "http://egress:18888/a/../v1",
                    "http://egress:18888/v1?key=unused", "http://egress:18888/v1\n",
                    "http://egress:18888@other.test/v1", "http://egress:18888/a%2f/v1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                opencode.provider_config("model", url, sandbox.EGRESS_PORT)


class LauncherTests(unittest.TestCase):
    synthetic_key = "synthetic credential"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        workspace = root / "ws"
        workspace.mkdir()
        task = workspace / "TASK.md"
        task.write_text("# Task\n", encoding="utf-8")
        self.key = root / "key"
        self.key.write_text(self.synthetic_key, encoding="utf-8")
        self.key.chmod(0o600)
        self.usage = root / "usage.json"
        self.prompt = root / "prompt.md"
        self.env = {
            "BENCH_RUN_ID": "r1", "BENCH_CASE_ID": "ALG-001",
            "BENCH_WORKSPACE": str(workspace), "BENCH_TASK_FILE": str(task),
            "BENCH_USAGE_FILE": str(self.usage), "BENCH_EDITABLE_PATHS": '["ANALYSIS.md"]',
            "BENCH_WALL_SECONDS": "60", "BENCH_TOOL_CALLS": "2",
        }
        self.argv = [
            "--client", "opencode", "--agent-image", "agent:{case}", "--egress-image", "grader:case",
            "--endpoint", "https://endpoint.example.test", "--model", "org/model", "--key-file", str(self.key),
        ]
        self.docker = mock.Mock(return_value=SimpleNamespace(returncode=0, stdout="ready"))
        self.popen = mock.Mock(return_value=SimpleNamespace(
            stdout=iter([event("step_finish", tokens={"output": 9}),
                         event("tool_use", callID="a"), event("tool_use", callID="b")]),
            wait=lambda: 0,
        ))
        self.stderr = io.StringIO()

    def launch(self, argv):
        original = sandbox.run_sandbox
        with mock.patch.object(sandbox, "run_sandbox", side_effect=lambda args, env: original(
                args, env, docker=self.docker, popen=self.popen, out=io.StringIO())):
            with mock.patch.dict(os.environ, self.env, clear=True), contextlib.redirect_stderr(self.stderr):
                return sandbox.main(argv)

    def test_mocked_launch_reuses_isolation_prompt_and_budget_contract(self):
        self.assertEqual(self.launch(self.argv + ["--variant", "high", "--api-path", "/api/v1"]), 0)
        args = self.popen.call_args.args[0]
        self.assertNotIn("-i", args)
        self.assertNotIn(str(self.key), " ".join(args))
        env_values = [value for flag, value in zip(args, args[1:]) if flag == "-e"]
        self.assertTrue(env_values)
        self.assertNotIn(self.synthetic_key, "\n".join(env_values))
        self.assertNotIn("endpoint.example.test", " ".join(args))
        self.assertIn("agent:alg-001", args)
        self.assertEqual(args[-1], "bench/org/model#high")
        self.assertIn("</dev/null", args[-2])
        self.assertIn("--standalone run", args[-2])
        self.assertIn("--format json --auto --archived", args[-2])
        self.assertEqual(self.docker.call_args_list[0].args[0][:4],
                         ["docker", "network", "create", "--internal"])
        egress = self.docker.call_args_list[1].args[0]
        self.assertIn("18888=endpoint.example.test:443", egress)
        self.assertEqual(egress[-2:], ["--auth-style", "bearer"])
        self.assertEqual(self.prompt.read_text(encoding="utf-8"),
                         "# Task\n\n" + sandbox.rules_text(["ANALYSIS.md"], 60, 2))
        usage, note = run.read_usage(self.usage)
        self.assertIsNone(note)
        self.assertEqual((usage["client"], usage["source"], usage["schema_version"]),
                         ("opencode", "transcript", 1))
        self.assertEqual(run.budget_exceeded(usage, {"output_tokens": 8, "tool_calls": 1}),
                         ["output_tokens", "tool_calls"])
        self.assertEqual(run.budget_exceeded(usage, {"output_tokens": 9, "tool_calls": 2}), [])

    def test_llama_server_uses_alias_and_default_v1_path(self):
        self.assertEqual(self.launch(self.argv + [
            "--endpoint", "http://local-model.example.test:8080", "--model", "local-q4",
        ]), 0)
        args = self.popen.call_args.args[0]
        self.assertEqual(args[-1], "bench/local-q4")
        prefix = "OPENCODE_CONFIG_CONTENT="
        config = json.loads(next(arg[len(prefix):] for arg in args if arg.startswith(prefix)))
        settings = config["providers"]["bench"]["settings"]
        self.assertEqual(settings["baseURL"], "http://egress:18888/v1")
        self.assertEqual(settings["apiKey"], "bench-dummy")
        egress = self.docker.call_args_list[1].args[0]
        self.assertIn("--http", egress)
        self.assertIn("18888=local-model.example.test:8080", egress)

    def test_rejects_invalid_args_before_side_effects(self):
        for flags in (
            ["--model=-bad"], ["--model", "model#variant"], ["--variant", "bad variant"],
            ["--variant="], ["--variant=-bad"],
            ["--api-path", "//outside.test/v1"], ["--endpoint", "https://inline:secret@endpoint.example.test"],
            ["--agent-image=--privileged"], ["--egress-image=--privileged"],
            ["--memory", "0"], ["--cpus", "NaN"], ["--max-turns", "3"], ["--client-auth", "oauth"],
        ):
            with self.subTest(flags=flags):
                self.assertEqual(self.launch(self.argv + flags), 2)
                self.docker.assert_not_called()
                self.popen.assert_not_called()
                self.assertFalse(self.prompt.exists())
                self.assertFalse(self.usage.exists())
        self.assertNotIn("inline:secret", self.stderr.getvalue())

    def test_claude_code_rejects_opencode_options(self):
        for flags in (["--variant", "high"], ["--api-path", "/api/v1"]):
            with self.subTest(flags=flags):
                with self.assertRaises(SystemExit) as raised:
                    self.launch(self.argv + ["--client", "claude-code", "--max-turns", "3", *flags])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("--variant and --api-path require OpenCode", self.stderr.getvalue())
                self.docker.assert_not_called()
                self.popen.assert_not_called()

    def test_auth_style_override_reaches_egress(self):
        for style in ("x-api-key", "both"):
            with self.subTest(style=style):
                self.docker.reset_mock()
                self.assertEqual(self.launch(self.argv + ["--auth-style", style]), 0)
                egress = self.docker.call_args_list[1].args[0]
                self.assertEqual(egress[-2:], ["--auth-style", style])

    def test_usage_written_on_nonzero_exit_and_launch_exception(self):
        self.popen.return_value.wait = lambda: 7
        self.assertEqual(self.launch(self.argv), 7)
        self.assertEqual(run.read_usage(self.usage)[0]["output_tokens"], 9)

        self.usage.unlink()
        self.popen.side_effect = OSError("synthetic launch failure")
        self.assertEqual(self.launch(self.argv), 3)
        usage, note = run.read_usage(self.usage)
        self.assertIsNone(note)
        self.assertIsNone(usage["output_tokens"])
        self.assertIsNone(usage["is_error"])
