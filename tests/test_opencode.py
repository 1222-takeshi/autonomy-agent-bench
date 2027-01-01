import contextlib
import hashlib
import io
import fnmatch
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bench import egress, opencode, run, sandbox


def event(kind, **part):
    return json.dumps({"type": kind, "sessionID": "test-session", "part": part}) + "\n"


class CacheUsageTests(unittest.TestCase):
    def write_usage(self, cached, *, complete=True, transcript_cache=None):
        metrics = [{"input_tokens": 10, "output_tokens": 5, "tool_calls": 0,
                    "response_model": "served", **item} for item in cached]
        transcript = [event("step_finish", tokens={"input": 10, "output": 5})]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "usage.json"
            with mock.patch.object(opencode, "parse_transcript", wraps=opencode.parse_transcript) as parse:
                if transcript_cache is not None:
                    parse.return_value = {**opencode.parse_transcript(transcript),
                                          "cache_read_input_tokens": transcript_cache}
                sandbox._write_usage(path, transcript, "opencode", metrics,
                                     metrics_complete=complete)
            return json.loads(path.read_text())["cache_read_input_tokens"]

    def test_observed_cache_tokens_are_preserved_without_transcript_cache(self):
        for counts in ([7], [0], [3, 4]):
            with self.subTest(counts=counts):
                self.assertEqual(self.write_usage([
                    {"cache_read_input_tokens": count} for count in counts]), sum(counts))

    def test_missing_cache_or_incomplete_metrics_remain_unknown(self):
        for cached in ([{}], [{"cache_read_input_tokens": None}],
                       [{"cache_read_input_tokens": 7}, {}], []):
            with self.subTest(cached=cached):
                self.assertIsNone(self.write_usage(cached))
        self.assertIsNone(self.write_usage([{"cache_read_input_tokens": 7}], complete=False))

    def test_reported_transcript_cache_must_match_observed_total(self):
        for transcript_cache, expected in ((7, 7), (8, None)):
            with self.subTest(transcript_cache=transcript_cache):
                self.assertEqual(self.write_usage([{"cache_read_input_tokens": 7}],
                                                 transcript_cache=transcript_cache), expected)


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
    def test_pinned_v2_provider_schema_uses_fixed_gateway(self):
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
                self.assertEqual(config["update"], "disable")
                self.assertNotIn("enabled_providers", config)
                self.assertNotIn("autoupdate", config)
                self.assertNotIn("permission", config)

    def test_official_v251_native_schema_fields_and_ordered_permissions(self):
        # 公式 v2.5.1 packages/schema/src/{config,permission}.ts の使用部分を検証する。
        config = opencode.provider_config("model", "http://egress:18888/v1", 18888)
        self.assertEqual(set(config), {"providers", "update", "share", "mcp", "permissions",
                                       "plugins", "automations", "warming"})
        self.assertEqual(config["plugins"], ["-opencode.tools"])
        self.assertIn(config["update"], ("disable", "notify", "auto"))
        self.assertIs(config["automations"], False)
        self.assertIs(config["warming"], False)
        self.assertEqual(config["mcp"], {"servers": {}})
        self.assertIsInstance(config["permissions"], list)
        for rule in config["permissions"]:
            self.assertEqual(set(rule), {"action", "resource", "effect"})
            self.assertTrue(all(isinstance(value, str) for value in rule.values()))
            self.assertIn(rule["effect"], ("allow", "deny", "ask"))

        def decide(rules, action, resource):
            result = "ask"
            for rule in rules:
                if (fnmatch.fnmatchcase(action, rule["action"])
                        and fnmatch.fnmatchcase(resource, rule["resource"])):
                    result = rule["effect"]
            return result

        for tool in ("shell", "read", "edit", "glob", "grep", "todowrite"):
            self.assertEqual(decide(config["permissions"], tool, "anything"), "allow")
        for tool in ("webfetch", "websearch", "subagent", "execute", "question", "skill",
                     "generate_image", "unknown", "some_mcp_tool", "opencode_worktree_remove"):
            self.assertEqual(decide(config["permissions"], tool, "anything"), "deny")

    def test_variant_config_uses_v251_capability_and_array_overlay(self):
        for variant in ("high", "0.fast_v-2"):
            with self.subTest(variant=variant):
                flags, command = opencode.client_args("org/model", variant, "/v1", 18888)
                config = json.loads(next(value.split("=", 1)[1] for value in flags
                                         if value.startswith("OPENCODE_CONFIG_CONTENT=")))
                self.assertEqual(config["providers"]["bench"]["models"]["org/model"], {
                    "name": "org/model",
                    "capabilities": {"reasoning": {"supported": True, "effort": [variant]}},
                    "variants": [{"id": variant, "body": {"reasoning_effort": variant}}],
                })
                self.assertEqual(command[-1], "bench/org/model#" + variant)
        for variant in ("", "bad variant", "high#other", {}, True):
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                opencode.provider_config("model", "http://egress:18888/v1", 18888, variant)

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
            "--client", "opencode", "--max-requests", "10", "--agent-image", "agent:{case}", "--egress-image", "grader:case",
            "--endpoint", "https://endpoint.example.test", "--model", "org/model", "--key-file", str(self.key),
        ]
        def docker(argv, **kwargs):
            if argv[1:3] == ["network", "inspect"]:
                output = json.dumps([{"Internal": True, "Driver": "bridge", "IPAM": {"Config": []}}])
            elif argv[1] == "logs":
                output = "ready\nchat metrics started\nchat tool observed\nchat tool observed\nchat metrics 2 0 9 10 model\negress attempts 1\n"
            else:
                output = "ready"
            return SimpleNamespace(returncode=0, stdout=output)
        self.docker = mock.Mock(side_effect=docker)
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
            with mock.patch.object(sandbox, "_manifest_path", return_value=None), mock.patch.dict(
                    os.environ, self.env, clear=True), contextlib.redirect_stderr(self.stderr):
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
        self.assertIn("--internal", self.docker.call_args_list[0].args[0])
        egress = next(call.args[0] for call in self.docker.call_args_list if "--network-alias" in call.args[0])
        self.assertIn("18888=endpoint.example.test:443", egress)
        self.assertEqual(egress[egress.index("--auth-style") + 1], "bearer")
        self.assertEqual(self.prompt.read_text(encoding="utf-8"),
                         "# Task\n\n" + sandbox.rules_text(["ANALYSIS.md"], 60, 2))
        usage, note = run.read_usage(self.usage)
        self.assertIsNone(note)
        self.assertEqual((usage["client"], usage["source"], usage["schema_version"]),
                         ("opencode", "transcript+egress", sandbox.SCHEMA_VERSION))
        self.assertEqual(run.budget_exceeded(usage, {"output_tokens": 8, "tool_calls": 1}),
                         ["output_tokens", "tool_calls"])
        self.assertEqual(run.budget_exceeded(usage, {"output_tokens": 9, "tool_calls": 2}), [])

    def test_rejects_key_inside_workspace_before_launch(self):
        workspace = Path(self.env["BENCH_WORKSPACE"])
        key = workspace / "key"
        key.write_text(self.synthetic_key, encoding="utf-8")
        key.chmod(0o600)
        file_link = self.key.parent / "key-link"
        file_link.symlink_to(key)
        parent_link = self.key.parent / "workspace-link"
        parent_link.symlink_to(workspace, target_is_directory=True)
        for path in (key, file_link, parent_link / "key"):
            with self.subTest(path=path):
                self.assertEqual(self.launch(self.argv + ["--key-file", str(path)]), 2)
                self.assertIn("OpenCode credentials must be outside the candidate workspace",
                              self.stderr.getvalue())
                self.docker.assert_not_called()
                self.popen.assert_not_called()
                self.assertFalse(self.prompt.exists())
                self.assertFalse(self.usage.exists())

    def test_accepts_key_outside_workspace(self):
        self.assertEqual(self.launch(self.argv), 0)
        self.popen.assert_called_once()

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
        egress = next(call.args[0] for call in self.docker.call_args_list if "--network-alias" in call.args[0])
        self.assertIn("--http", egress)
        self.assertIn("18888=local-model.example.test:8080", egress)

    def test_rejects_invalid_args_before_side_effects(self):
        for flags in (
            ["--model=-bad"], ["--model", "model#variant"], ["--variant", "bad variant"],
            ["--variant="], ["--variant=-bad"],
            ["--api-path", "//outside.test/v1"], ["--endpoint", "https://inline:secret@endpoint.example.test"],
            ["--agent-image=--privileged"], ["--egress-image=--privileged"],
            ["--memory", "0"], ["--cpus", "NaN"], ["--client-auth", "oauth"],
        ):
            with self.subTest(flags=flags):
                self.assertEqual(self.launch(self.argv + flags), 2)
                self.docker.assert_not_called()
                self.popen.assert_not_called()
                self.assertFalse(self.prompt.exists())
                self.assertFalse(self.usage.exists())
        self.assertNotIn("inline:secret", self.stderr.getvalue())

    def test_saved_launcher_pins_opencode_and_records_cleanup_and_response_model(self):
        docker_base = self.docker.side_effect
        def docker(argv, **kwargs):
            if argv[1:3] == ["image", "inspect"]:
                return SimpleNamespace(returncode=0, stdout=json.dumps([
                    {"Id": "sha256:" + "a" * 64, "RepoDigests": []}]))
            if argv[-1] == "--version":
                return SimpleNamespace(returncode=0, stdout="2.5.1")
            return docker_base(argv, **kwargs)
        args = SimpleNamespace(client="opencode", client_auth="api-key", reasoning_effort=None,
                               agent_image="agent:{case}", egress_image="grader:case",
                               endpoint="https://endpoint.example.test", key_file=str(self.key),
                               model="org/model", variant=None, api_path="/v1", auth_style="bearer",
                               max_requests=10, max_turns=None, memory="8g", cpus="4")
        self.assertEqual(sandbox.run_sandbox(args, self.env, docker=docker,
                                             popen=self.popen, out=io.StringIO()), 0)
        evidence = json.loads(self.usage.with_name("sandbox.json").read_text())
        self.assertEqual(evidence["client_version"], "2.5.1")
        self.assertTrue(evidence["candidate_started"])
        self.assertTrue(evidence["sandbox_cleanup_verified"])
        self.assertEqual(evidence["response_model"], "model")
        self.assertIn("sandbox/bench/opencode.py", evidence["files_sha256"])
        dockerfile = "cases/env/agent-opencode/Dockerfile"
        content = (Path(sandbox.__file__).resolve().parents[1] / dockerfile).read_bytes()
        self.assertEqual((self.usage.parent / "sandbox" / dockerfile).read_bytes(), content)
        self.assertEqual(evidence["files_sha256"]["sandbox/" + dockerfile],
                         hashlib.sha256(content).hexdigest())
        self.assertIn("--chat-model", evidence["egress_argv"])
        self.assertIn("--request-limit", evidence["egress_argv"])
        self.assertNotIn(str(self.key), json.dumps(evidence))
        for version in ("2.5.0", "2.6.0", "garbage"):
            with self.subTest(version=version), self.assertRaises(sandbox.UsageError):
                sandbox._client_version(mock.Mock(return_value=SimpleNamespace(
                    returncode=0, stdout=version)), "opencode", "sha256:" + "a" * 64)

    def test_claude_code_rejects_opencode_options(self):
        for flags in (["--variant", "high"], ["--api-path", "/api/v1"]):
            with self.subTest(flags=flags):
                with self.assertRaises(SystemExit) as raised:
                    self.launch(self.argv + ["--client", "claude-code", *flags])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("--variant and --api-path require OpenCode", self.stderr.getvalue())
                self.docker.assert_not_called()
                self.popen.assert_not_called()

    def test_auth_style_override_reaches_egress(self):
        for style in ("x-api-key", "both"):
            with self.subTest(style=style):
                self.docker.reset_mock()
                self.assertEqual(self.launch(self.argv + ["--auth-style", style]), 0)
                egress = next(call.args[0] for call in self.docker.call_args_list if "--network-alias" in call.args[0])
                self.assertEqual(egress[egress.index("--auth-style") + 1], style)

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


class ChatEgressTests(unittest.TestCase):
    def collect(self, frames, *, chunk_size=1):
        wire = b"".join(b"data: " + (frame if isinstance(frame, bytes) else
                                  json.dumps(frame).encode()) + b"\n\n" for frame in frames)
        with mock.patch.object(egress, "_write_log") as log:
            metrics = egress._ChatMetrics()
            for index in range(0, len(wire), chunk_size):
                metrics.feed(wire[index:index + chunk_size])
            metrics.close()
        return "".join(call.args[0] for call in log.call_args_list)

    def frames(self):
        return [
            {"model": "served-model", "choices": [{"index": 0, "delta": {
                "tool_calls": [{"index": 0, "id": "a", "function": {"name": "shell"}}]}}]},
            {"model": "served-model", "choices": [{"index": 0, "delta": {
                "tool_calls": [{"index": 0, "function": {"arguments": "{}"}}]},
                "finish_reason": "tool_calls"}]},
            {"model": "served-model", "choices": [], "usage": {
                "prompt_tokens": 20, "completion_tokens": 9,
                "prompt_tokens_details": {"cached_tokens": 0}}}, b"[DONE]",
        ]

    def test_fragmented_stream_deduplicates_tools_and_uses_wire_usage(self):
        log = self.collect(self.frames())
        self.assertEqual(log.count("chat tool observed\n"), 1)
        self.assertIn("chat metrics 1 0 9 20 served-model\n", log)
        docker = mock.Mock(return_value=SimpleNamespace(
            returncode=0, stdout="chat metrics started\n" + log + "egress attempts 1\n", stderr=""))
        metrics, complete, observed = sandbox._egress_metrics(docker, "gateway", "chat")
        self.assertTrue(complete)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage.json"
            model = sandbox._write_usage(path, [event("step_finish", tokens={"output": 1})],
                                         "opencode", metrics, metrics_complete=complete, observed=observed)
            usage, _ = run.read_usage(path)
            self.assertEqual(model, "served-model")
            self.assertEqual((usage["output_tokens"], usage["tool_calls"]), (9, 1))
            self.assertEqual(usage["schema_version"], sandbox.SCHEMA_VERSION)
            self.assertEqual(usage["source"], "transcript+egress")

    def test_incomplete_or_invalid_stream_cannot_claim_complete_metrics(self):
        for change in ("no_done", "no_usage", "bad_choice", "bad_usage", "model_change"):
            frames = self.frames()
            if change == "no_done":
                frames.pop()
            elif change == "no_usage":
                frames.pop(2)
            elif change == "bad_choice":
                frames[0]["choices"][0]["index"] = 1
            elif change == "bad_usage":
                frames[2]["usage"]["completion_tokens"] = True
            else:
                frames[2]["model"] = "other"
            with self.subTest(change=change):
                log = self.collect(frames)
                docker = mock.Mock(return_value=SimpleNamespace(
                    returncode=0, stdout="chat metrics started\n" + log + "egress attempts 1\n", stderr=""))
                metrics, complete, observed = sandbox._egress_metrics(docker, "gateway", "chat")
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "usage.json"
                    sandbox._write_usage(path, [], "opencode", metrics,
                                         metrics_complete=complete, observed=observed)
                    usage, _ = run.read_usage(path)
                    self.assertIsNone(usage["output_tokens"])

    def test_chat_handler_relays_streaming_and_json_with_measured_usage(self):
        doc = {"model": "org/model", "choices": [{"index": 0, "finish_reason": "tool_calls",
                "message": {"tool_calls": [{"id": "a", "type": "function",
                                             "function": {"name": "shell", "arguments": "{}"}}]}}],
               "usage": {"prompt_tokens": 20, "completion_tokens": 9}}
        stream = b"".join(b"data: " + (frame if isinstance(frame, bytes) else
                                    json.dumps(frame).encode()) + b"\n\n" for frame in self.frames())
        for content_type, data in ((b"application/json", json.dumps(doc).encode()),
                                   (b"text/event-stream", stream)):
            with self.subTest(content_type=content_type):
                client = mock.Mock()
                payload = b'{"model":"org/model","messages":[],"stream":true}'
                client.recv.return_value = (b"POST /v1/chat/completions HTTP/1.1\r\n"
                                            b"Content-Length: %d\r\n\r\n" % len(payload) + payload)
                connect = mock.MagicMock()
                upstream = connect.return_value.__enter__.return_value
                upstream.makefile.return_value = io.BytesIO(
                    b"HTTP/1.1 200 OK\r\nContent-Type: " + content_type +
                    b"\r\nContent-Length: %d\r\n\r\n" % len(data) + data)
                handler = egress._messages_handler(("example.test", 443), "fixture", 10, 65536,
                                                   connect, "bearer", 443, egress._AttemptBudget(1),
                                                   model="org/model", chat_path=b"/v1/chat/completions")
                with mock.patch.object(egress, "_write_log") as log:
                    handler(client)
                logs = "".join(call.args[0] for call in log.call_args_list)
                self.assertIn("chat metrics started\n", logs)
                self.assertNotIn("partial", logs)
                self.assertRegex(logs, r"chat metrics 1 (?:missing|0) 9 20 (?:org/model|served-model)")
                self.assertTrue(b"".join(call.args[0] for call in client.sendall.call_args_list).endswith(data))

    def reasoning_request(self, fields):
        return {"model": "org/model", "messages": [
            {"role": "user", "content": "Read a local file"},
            {"role": "assistant", "content": None, **fields, "tool_calls": [
                {"id": "call-1", "type": "function", "function": {
                    "name": "read", "arguments": '{"path":"file.txt"}'}}]},
            {"role": "tool", "tool_call_id": "call-1", "content": "local text"},
            {"role": "user", "content": "Continue"}]}

    def test_multiturn_reasoning_survives_gateway_serialization(self):
        details = [
            {"type": "reasoning.text", "text": "think", "index": 0, "id": None,
             "format": "fixture", "signature": "signed"},
            {"type": "reasoning.summary", "summary": "summary"},
            {"type": "reasoning.encrypted", "data": "opaque"},
            {"type": "summary", "summary": "summary"},
            {"type": "encrypted", "encrypted": "opaque"},
        ]
        fields = {"reasoning_details": details, "reasoning": "think",
                  "reasoning_text": "think", "reasoning_opaque": "opaque",
                  "reasoning_content": "think"}
        for replay in ([{key: value} for key, value in fields.items()] + [fields,
                       {"reasoning_details": []}, {"reasoning_text": ""}]):
            with self.subTest(fields=replay):
                body = self.reasoning_request(replay)
                payload = json.dumps(body).encode()
                sock = mock.Mock()
                sock.recv.return_value = (b"POST /v1/chat/completions HTTP/1.1\r\n"
                    b"Content-Length: %d\r\n\r\n" % len(payload) + payload)
                wire, _ = egress._messages_request(
                    sock, ("example.test", 443), "fixture", "bearer", 443,
                    65536, "org/model", b"/v1/chat/completions")
                forwarded = json.loads(wire.split(b"\r\n\r\n", 1)[1])
                self.assertEqual(forwarded["messages"], body["messages"])

    def test_reasoning_rejects_malformed_types_and_extra_fields(self):
        malformed = [{key: value} for key in (
            "reasoning", "reasoning_text", "reasoning_opaque", "reasoning_content")
            for value in (None, 1, True, [], {})]
        malformed += [{"reasoning_details": value} for value in (
            None, "text", {}, [None], ["text"],
            [{"type": []}], [{"type": "unknown"}],
            [{"type": "reasoning.text", "text": {"url": "https://example.test"}}],
            [{"type": "reasoning.encrypted"}],
            [{"type": "reasoning.text", "index": True}],
            [{"type": "reasoning.text", "index": -1}],
            [{"type": "reasoning.text", "signature": []}],
            [{"type": "reasoning.text", "format": None}],
            [{"type": "reasoning.text", "id": 3}],
            [{"type": "summary", "summary": "ok", "index": 0}],
            [{"type": "reasoning.text", "text": "ok", "tool_calls": []}],
        )]
        for fields in malformed:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                egress._validate_chat(self.reasoning_request(fields), "org/model")
        for role in ("user", "system", "developer", "tool"):
            for field, value in (("reasoning", "text"), ("reasoning_details", []),
                                 ("reasoning_text", "text"), ("reasoning_opaque", "opaque")):
                body = self.reasoning_request({field: value})
                body["messages"][1]["role"] = role
                with self.subTest(role=role, field=field), self.assertRaises(ValueError):
                    egress._validate_chat(body, "org/model")

    def test_gateway_restricts_route_model_tools_and_shared_request_budget(self):
        def client(body, path="/api/v1/chat/completions", extra=""):
            payload = json.dumps(body).encode()
            sock = mock.Mock()
            sock.recv.return_value = (f"POST {path} HTTP/1.1\r\nHost: egress\r\n"
                                      f"Content-Length: {len(payload)}\r\n{extra}\r\n").encode() + payload
            return sock
        body = {"model": "org/model", "messages": [], "stream": True}
        connect = mock.MagicMock(side_effect=OSError("test upstream unavailable"))
        budget = egress._AttemptBudget(1)
        handler = egress._messages_handler(("example.test", 443), "fixture", 10, 65536,
                                           connect, "bearer", 443, budget,
                                           model="org/model", chat_path=b"/api/v1/chat/completions")
        invalid = [client(body, "/v1/models"), client({**body, "model": "other"}),
                   client({**body, "tools": [{"type": "web_search"}]}),
                   client({**body, "tools": [{"type": "function", "function": {"name": "webfetch"}}]}),
                   client({**body, "messages": [{"role": "user", "content": [
                       {"type": "image_url", "image_url": {"url": "https://example.test"}}]}]}),
                   client(body, extra="Transfer-Encoding: chunked\r\n")]
        with mock.patch.object(egress, "_write_log"):
            for sock in invalid:
                handler(sock)
                sock.sendall.assert_called_once_with(egress.BAD_REQUEST)
            connect.assert_not_called()
            first, second = client(body), client(body)
            handler(first)
            handler(second)
        self.assertEqual(connect.call_count, 1)
        second.sendall.assert_called_once_with(egress.BUDGET_EXHAUSTED)
        sock = client(body)
        wire, _ = egress._messages_request(sock, ("example.test", 443), "fixture", "bearer", 443,
                                          65536, "org/model", b"/api/v1/chat/completions")
        head, payload = wire.split(b"\r\n\r\n", 1)
        self.assertEqual(json.loads(payload)["stream_options"], {"include_usage": True})
        self.assertIn(b"Content-Length: " + str(len(payload)).encode(), head)
        self.assertIn(b"Authorization: Bearer fixture", head)


class RealContainerCompatTests(unittest.TestCase):
    def test_client_version_accepts_opencode_v_prefix_and_mounts_home_tmpfs(self):
        import subprocess
        seen = []
        def fake_docker(argv, **_kwargs):
            seen.append(argv)
            return subprocess.CompletedProcess(argv, 0, stdout="opencode v2.5.1\n", stderr="")
        self.assertEqual(sandbox._client_version(fake_docker, "opencode", "aab/agent-opencode:alg-001"), "2.5.1")
        self.assertIn("--tmpfs", seen[0])
        self.assertTrue(any(arg.startswith("/home/bench:rw,") for arg in seen[0]))

    def test_egress_validate_chat_rejects_opencode_worktree_remove_schema(self):
        req = {
            "model": "DeepSeek-V4.1-Flash-1214",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": True,
            "tools": [{"type": "function", "function": {"name": "opencode_worktree_remove"}}],
        }
        with self.assertRaises(ValueError):
            egress._validate_chat(req, "DeepSeek-V4.1-Flash-1214")

    def test_client_args_disable_builtin_opencode_tools_plugin(self):
        flags, _ = opencode.client_args("fixture", None, "/v1", 18888)
        config = json.loads(next(value.split("=", 1)[1] for value in flags
                                 if value.startswith("OPENCODE_CONFIG_CONTENT=")))
        self.assertEqual(config["plugins"], ["-opencode.tools"])
        self.assertNotIn("policies", config)
