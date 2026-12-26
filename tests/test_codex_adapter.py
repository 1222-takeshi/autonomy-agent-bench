import hashlib
import io
import json
import os
import ssl
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call, patch

from bench import egress, report, run, sandbox


class CodexAdapterTest(unittest.TestCase):
    def test_candidate_command_uses_dummy_and_local_responses_provider(self):
        argv = sandbox.agent_argv(
            sandbox.names("run"), "candidate", "/work-host", "/prompt-host",
            "model", 200, client="codex", reasoning_effort="xhigh")
        self.assertIn("AAB_CODEX_TOKEN=" + sandbox.DUMMY_KEY, argv)
        self.assertIn('model_providers.bench.base_url="http://egress:18888/v1"', argv)
        self.assertIn('model_reasoning_effort="xhigh"', argv)
        self.assertEqual(argv[-3:], ["--model", "model", "-"])
        self.assertEqual(argv[argv.index("--user") + 1], "1000:1000")
        self.assertNotIn("--privileged", argv)
        self.assertIn('agents.enabled=false', argv)
        self.assertIn("https_proxy=", argv)
        self.assertIn("HTTPS_PROXY=", argv)

    def test_codex_usage_uses_terminal_event(self):
        events = [
            {"type": "item.started", "item": {"id": "a", "type": "command_execution"}},
            {"type": "item.completed", "item": {"id": "a", "type": "command_execution"}},
            {"type": "item.completed", "item": {"id": "b", "type": "file_change"}},
            {"type": "item.completed", "item": {"id": "c", "type": "agent_message"}},
            {"type": "turn.completed", "usage": {"input_tokens": 20, "output_tokens": 10,
                                                "cached_input_tokens": 0}},
        ]
        parsed = sandbox.parse_transcript(map(json.dumps, events), client="codex")
        self.assertEqual(parsed, dict(input_tokens=20, output_tokens=10, cache_read_input_tokens=0,
                                      tool_calls=None, num_turns=1, result_subtype="success",
                                      is_error=False, transcript_lines=5))
        events.append({"type": "turn.failed", "error": {"message": "mock"}})
        parsed = sandbox.parse_transcript(map(json.dumps, events), client="codex")
        self.assertIsNone(parsed["cache_read_input_tokens"])

        self.assertTrue(parsed["is_error"])

    def test_codex_does_not_publish_the_cli_all_zero_default_as_observed_usage(self):
        out = ['{"type":"turn.completed","usage":{"input_tokens":0,"output_tokens":0,"cached_input_tokens":0}}']
        parsed = sandbox.parse_transcript(out, client="codex")
        self.assertIsNone(parsed["cache_read_input_tokens"])

    def test_claude_cache_uses_last_result_and_preserves_missingness(self):
        complete = '{"type":"result","usage":{"cache_read_input_tokens":19}}'
        self.assertEqual(sandbox.parse_transcript([complete])["cache_read_input_tokens"], 19)
        for invalid in ("true", "-1", '""', "null"):
            with self.subTest(invalid=invalid):
                tail = '{"type":"result","usage":{"cache_read_input_tokens":%s}}' % invalid
                self.assertIsNone(sandbox.parse_transcript([complete, tail])["cache_read_input_tokens"])
        self.assertIsNone(sandbox.parse_transcript([complete, '{"type":"result"}'])["cache_read_input_tokens"])

    def test_run_records_pinned_images_and_keeps_rotating_credential_in_egress(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key_dir = root / "credentials"
            key_dir.mkdir(mode=0o700)
            key = key_dir / "access-token"
            key.write_text("unit-test-opaque")
            key.chmod(0o600)
            work = root / "workspace"
            work.mkdir()
            task = work / "TASK.md"
            task.write_text("mock task")
            args = SimpleNamespace(agent_image="agent:{case}", egress_image="egress:tag",
                                   endpoint="https://api.openai.com", key_file=str(key),
                                   auth_style="bearer", client_auth="oauth", client="codex",
                                   model="model", reasoning_effort=None, max_turns=None, max_requests=200,
                                   memory="8g", cpus="4")
            env = {"BENCH_RUN_ID": "run", "BENCH_WORKSPACE": str(work),
                   "BENCH_TASK_FILE": str(task), "BENCH_USAGE_FILE": str(root / "usage.json"),
                   "BENCH_SANDBOX_FILE": str(root / "sandbox.json"),
                   "BENCH_EDITABLE_PATHS": '["src"]', "BENCH_CASE_ID": "ALG-001",
                   "BENCH_WALL_SECONDS": "3600", "BENCH_TOOL_CALLS": "200",
                   "BENCH_OUTPUT_TOKENS": "128000"}
            image_ids = {"agent:alg-001": "sha256:" + "a" * 64, "egress:tag": "sha256:" + "b" * 64}
            calls = []

            def docker(argv, **kwargs):
                calls.append(argv)
                if argv[1:3] == ["image", "inspect"]:
                    out = json.dumps([{"Id": image_ids[argv[-1]], "RepoDigests": []}])
                elif argv[1:3] == ["network", "inspect"]:
                    out = '[{"Internal": true, "Driver": "bridge", "IPAM": {"Config": [{}]}}]'
                elif argv[-1] == "--version":
                    out = "codex-cli 0.174.0\n"
                else:
                    out = "ready 18888\n"
                return SimpleNamespace(returncode=0, stdout=out, stderr=metrics_log)

            metrics_log = ("responses metrics started\nresponses metrics 0 0 70000 20 served-model\n" * 2
                           + "egress attempts 2\n")
            proc = Mock(stdout=['{"type":"turn.completed","usage":{"input_tokens":20,'
                                '"output_tokens":10,"cached_input_tokens":0}}\n'])
            proc.wait.return_value = 0
            popen = Mock(return_value=proc)
            self.assertEqual(sandbox.run_sandbox(args, env, docker=docker, popen=popen, out=io.StringIO()), 0)
            candidate = popen.call_args.args[0]
            self.assertIn(image_ids["agent:alg-001"], candidate)
            self.assertNotIn(str(key_dir), " ".join(candidate))
            self.assertNotIn("unit-test-opaque", " ".join(candidate))
            egress = next(argv for argv in calls if "--network-alias" in argv)
            self.assertIn(image_ids["egress:tag"], egress)
            self.assertEqual(egress[egress.index("--reasoning-effort") + 1], "medium")
            self.assertIn('model_reasoning_effort="medium"', candidate)
            self.assertNotIn("--rm", egress)
            self.assertIn("type=bind,source=%s,target=/run/egress,readonly" % key_dir, egress)
            saved = json.loads((root / "sandbox.json").read_text())
            self.assertEqual((saved["client"], saved["client_version"], saved["model"]),
                             ("codex", "0.174.0", "model"))
            self.assertEqual(saved["response_model"], "served-model")
            self.assertEqual(saved["agent_image"]["ref"], "agent:alg-001")
            self.assertEqual(saved["limits"]["output_tokens"], 128000)
            self.assertEqual(saved["limits"]["max_requests"], 200)
            self.assertEqual(saved["reasoning_effort"], "medium")
            self.assertNotIn(str(key_dir), json.dumps(saved))
            self.assertIs(saved["candidate_started"], True)
            for path, checksum in saved["files_sha256"].items():
                self.assertEqual(hashlib.sha256((root / path).read_bytes()).hexdigest(), checksum)
            self.assertTrue(any(path.endswith("/sandbox.py") for path in saved["files_sha256"]))
            self.assertTrue(any(path.endswith("/codex.py") for path in saved["files_sha256"]))
            usage = json.loads((root / "usage.json").read_text())
            self.assertEqual(usage["cache_read_input_tokens"], 0)
            self.assertEqual(usage["input_tokens"], 40)
            self.assertEqual(usage["output_tokens"], 140000)
            self.assertEqual(run.budget_exceeded(usage, saved["limits"]), ["output_tokens"])
            egress_name = sandbox.names("run")["egress"]
            self.assertEqual(calls[calls.index(["docker", "stop", "--time", "2", egress_name]) + 1],
                             ["docker", "logs", egress_name])

            def undecodable_logs(argv, **kwargs):
                if argv == ["docker", "logs", egress_name] and kwargs["timeout"] == sandbox.TEARDOWN_TIMEOUT:
                    raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "mock")
                return docker(argv, **kwargs)

            calls.clear()
            self.assertEqual(sandbox.run_sandbox(args, env, docker=undecodable_logs,
                                                 popen=popen, out=io.StringIO()), 0)
            self.assertEqual(calls[-3:], sandbox.teardown_argvs(sandbox.names("run")))
            usage = json.loads((root / "usage.json").read_text())
            self.assertIsNone(usage["output_tokens"])

            for entry in ("refresh-token", ".cache"):
                extra = key_dir / entry
                if entry == ".cache":
                    extra.mkdir()
                else:
                    extra.write_text("synthetic refresh token")
                calls.clear()
                with self.assertRaisesRegex(sandbox.UsageError, "must contain only access-token"):
                    sandbox.run_sandbox(args, env, docker=docker, popen=popen, out=io.StringIO())
                failed = json.loads((root / "sandbox.json").read_text())
                self.assertEqual((failed["client"], failed["model"], failed["candidate_started"]),
                                 ("codex", "model", False))
                self.assertNotIn("client_version", failed)
                extra.rename(root / entry)
                self.assertEqual(calls, [])

            replay = SimpleNamespace(**vars(args))
            replay.agent_image = saved["agent_image"]["id"]
            replay.egress_image = saved["egress_image"]["id"]
            image_ids.update({
                replay.agent_image: replay.agent_image, replay.egress_image: replay.egress_image,
                "agent:alg-001": "sha256:" + "c" * 64, "egress:tag": "sha256:" + "d" * 64,
            })
            calls.clear()
            self.assertEqual(sandbox.run_sandbox(replay, env, docker=docker, popen=popen, out=io.StringIO()), 0)
            inspected = [argv[-1] for argv in calls if argv[1:3] == ["image", "inspect"]]
            self.assertEqual(inspected, [replay.agent_image, replay.egress_image])
            self.assertIn(replay.agent_image, popen.call_args.args[0])
            self.assertIn(replay.egress_image, next(argv for argv in calls if "--network-alias" in argv))

            proc.stdout = []
            proc.wait.return_value = 125
            self.assertEqual(sandbox.run_sandbox(args, env, docker=docker, popen=popen, out=io.StringIO()), 125)
            self.assertIs(json.loads((root / "sandbox.json").read_text())["candidate_started"], False)

    def test_truncated_logs_cannot_hide_a_whole_attempt(self):
        for prefix in ("responses", "messages"):
            for total in ("", "egress attempts 2\n", "egress attempts 1\negress attempts 1\n"):
                with self.subTest(prefix=prefix, total=total):
                    docker = Mock(return_value=SimpleNamespace(
                        returncode=0, stdout="", stderr=f"{prefix} metrics started\n"
                        f"{prefix} metrics 0 0 100 20 served-model\n" + total))
                    records, complete, _ = sandbox._egress_metrics(docker, "egress", prefix)
                    self.assertEqual(len(records), 1)
                    self.assertFalse(complete)

    def test_input_usage_includes_every_generation_and_response_models_must_be_complete(self):
        for client, prefix, transcript in (
                ("codex", "responses", '{"type":"turn.completed","usage":{"input_tokens":10,'
                 '"cached_input_tokens":0}}'),
                ("claude-code", "messages", '{"type":"result","usage":{"input_tokens":10,'
                 '"cache_read_input_tokens":0}}')):
            for tokens, model, expected_input, expected_model in (
                    ("20", "served-model", 30, "served-model"),
                    ("20", "other-model", 30, None),
                    ("20", "-", 30, None),
                    ("missing", "served-model", None, "served-model")):
                with self.subTest(client=client, tokens=tokens, model=model), tempfile.TemporaryDirectory() as tmp:
                    docker = Mock(return_value=SimpleNamespace(
                        returncode=0, stdout="", stderr=f"{prefix} metrics started\n"
                        f"{prefix} metrics 0 0 5 10 served-model\n{prefix} metrics started\n"
                        f"{prefix} metrics 0 0 5 {tokens} {model}\negress attempts 2\n"))
                    records, complete, observed = sandbox._egress_metrics(docker, "egress", prefix)
                    self.assertTrue(complete)
                    usage = Path(tmp) / "usage.json"
                    response_model = sandbox._write_usage(
                        usage, [transcript], client, records, metrics_complete=complete, observed=observed)
                    doc = json.loads(usage.read_text())
                    self.assertEqual(doc["input_tokens"], expected_input)
                    self.assertEqual(doc["cache_read_input_tokens"], 0)
                    self.assertEqual(doc["output_tokens"], 10)
                    self.assertEqual(response_model, expected_model)

    def test_claude_budget_uses_wire_usage_even_with_a_smaller_transcript_total(self):
        transcript = ['{"type":"result","usage":{"output_tokens":1}}']
        metrics = [{"tool_calls": 3, "cache_read_input_tokens": 0, "output_tokens": 128001}]
        with tempfile.TemporaryDirectory() as tmp:
            usage = Path(tmp) / "usage.json"
            sandbox._write_usage(usage, transcript, "claude-code", metrics, metrics_complete=True)
            saved = json.loads(usage.read_text())
        self.assertEqual(saved["source"], "transcript+egress")
        self.assertEqual(run.budget_exceeded(
            saved, {"tool_calls": 2, "output_tokens": 128000}), ["output_tokens", "tool_calls"])

    def test_codex_transcript_cache_value_requires_matching_egress_usage(self):
        transcript = ['{"type":"turn.completed","usage":{"input_tokens":50,"cached_input_tokens":12}}']
        with tempfile.TemporaryDirectory() as tmp:
            usage = Path(tmp) / "usage.json"
            for upstream_cache, expected in [(12, 12), (None, None), (0, None)]:
                with self.subTest(upstream_cache=upstream_cache):
                    metrics = [{"tool_calls": 3, "cache_read_input_tokens": upstream_cache, "output_tokens": 0}]
                    sandbox._write_usage(usage, transcript, "codex", metrics, metrics_complete=True)
                    saved = json.loads(usage.read_text())
                    self.assertEqual(saved["cache_read_input_tokens"], expected)
                    self.assertEqual(saved["tool_calls"], 3)
                    self.assertEqual(saved["output_tokens"], 0)

    def test_claude_cache_requires_all_generation_usage_to_match_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "usage.json"
            for cached, cli_cache, expected in (
                ([0], 0, 0),
                ([40, 60], 100, 100),
                ([40, 60], 40, None),
                ([100], 0, None),
                ([None], 0, None),
                ([100], None, None),
            ):
                with self.subTest(cached=cached, cli_cache=cli_cache):
                    logs = ["messages metrics started", "messages metrics token_count"]
                    for value in cached:
                        value = "missing" if value is None else value
                        logs.extend(("messages metrics started", f"messages metrics 0 {value} 5 12 claude-test"))
                    logs.append(f"egress attempts {len(cached) + 1}")
                    docker = Mock(return_value=SimpleNamespace(
                        returncode=0, stdout="", stderr="\n".join(logs)))
                    records, complete, observed = sandbox._egress_metrics(docker, "egress", "messages")
                    cli_result = {"type": "result", "usage": {"cache_read_input_tokens": cli_cache}}
                    sandbox._write_usage(path, [json.dumps(cli_result)], "claude-code", records,
                                         metrics_complete=complete, observed=observed)
                    doc = json.loads(path.read_text())
                    self.assertEqual(doc["cache_read_input_tokens"], expected)
                    self.assertEqual(doc["output_tokens"], 5 * len(cached))
                    self.assertEqual(doc["tool_calls"], 0)

    def test_missing_egress_output_cannot_fall_back_to_cli_total(self):
        transcript = ['{"type":"turn.completed","usage":{"input_tokens":50,"output_tokens":1}}']
        with tempfile.TemporaryDirectory() as tmp:
            usage = Path(tmp) / "usage.json"
            for output in (None, True, -1, "3"):
                with self.subTest(output=output):
                    records = [{"tool_calls": 1, "cache_read_input_tokens": 0, "output_tokens": output},
                               {"tool_calls": 1, "cache_read_input_tokens": 0, "output_tokens": 3}]
                    sandbox._write_usage(usage, transcript, "codex", records, metrics_complete=True)
                    saved = json.loads(usage.read_text())
                    self.assertIsNone(saved["output_tokens"])
                    self.assertEqual(saved["output_tokens_observed"], 3)
                    self.assertEqual(saved["tool_calls"], 2)
                    self.assertEqual(run.budget_exceeded(
                        saved, {"tool_calls": 2, "output_tokens": 2}), ["output_tokens"])

    def test_shared_request_limit_omits_the_native_claude_turn_limit(self):
        args = sandbox.agent_argv(
            sandbox.names("run"), "candidate", "/work-host", "/prompt-host",
            "model", None, request_limit=200)
        self.assertFalse(any("--max-turns" in arg for arg in args))
        argv = sandbox.egress_argv(sandbox.names("run"), "egress", "/egress.py", "/key",
                                   ("https", "api.anthropic.com", 443), model="model", request_limit=200)
        self.assertIn("egress", argv)
        self.assertEqual(argv[argv.index("--request-limit") + 1], "200")

    def test_report_keeps_clients_separate_and_ignores_unmeasured_cache_values(self):
        runs = []
        for client, count in [("codex", 0), ("codex", None), ("claude-code", 8)]:
            runs.append(dict(case_id="ALG-001", agent="same", complete=True, status="pass",
                             record={"agent": {"sandbox": {"client": client, "model": "model"}},
                                     "usage": {"cache_read_input_tokens": count}}))
        rows = report.summarize(runs)
        self.assertEqual([(row["client"], row["median_cache_read_input_tokens"]) for row in rows],
                         [("claude-code", 8), ("codex", 0)])
        self.assertIn("| client |", report.to_markdown(rows))

    def test_report_groups_preflight_failure_with_the_only_observed_client_version(self):
        def record(status, version=None):
            evidence = {"client": "codex", "model": "model"}
            if version:
                evidence["client_version"] = version
            return dict(case_id="ALG-001", agent="same", complete=True, status=status,
                        record={"agent": {"sandbox": evidence}})

        failed = record("infra_error")
        rows = report.summarize([failed, record("pass", "0.174.0")])
        self.assertEqual([(row["client_version"], row["infra_error"], row["scored"]) for row in rows],
                         [("0.174.0", 1, 1)])
        rows = report.summarize([failed, record("pass", "0.174.0"), record("pass", "0.175.0")])
        self.assertEqual([(row["client_version"], row["infra_error"]) for row in rows],
                         [(None, 1), ("0.174.0", 0), ("0.175.0", 0)])


class ResponsesEgressTest(unittest.TestCase):
    def client(self, *, line="POST /v1/responses HTTP/1.1", extra="", **overrides):
        body = {"model": "model", "stream": True, "input": [], "store": True,
                "reasoning": {"effort": "xhigh", "summary": "auto"}}
        body.update(overrides)
        payload = json.dumps(body).encode()
        head = (f"{line}\r\nContent-Length: {len(payload)}\r\n{extra}"
                "Authorization: Bearer candidate-dummy\r\n"
                "OpenAI-Organization: candidate-org\r\n\r\n")
        client = Mock()
        client.recv.return_value = head.encode("ascii") + payload
        client.getsockname.return_value = ("egress", 18888)
        return client

    def test_responses_rejects_a_different_or_missing_reasoning_effort(self):
        handler = egress._responses_handler("model", "unused", 1, 10, 65536, reasoning_effort="xhigh")
        with patch.object(egress, "read_key") as credential, patch.object(egress, "_write_log"):
            for reasoning in (None, "xhigh", {}, {"effort": "high"}, {"effort": ["xhigh"]}):
                with self.subTest(reasoning=reasoning):
                    client = self.client(reasoning=reasoning)
                    handler(client)
                    client.sendall.assert_called_once_with(egress.BAD_REQUEST)
            credential.assert_not_called()

    def test_only_fixed_model_and_text_with_local_tools_reach_upstream(self):
        invalid = [
            self.client(line="GET /v1/models HTTP/1.1"),
            self.client(line="POST /v1/responses?x=1 HTTP/1.1"),
            self.client(extra="Content-Length: 10\r\n"),
            self.client(extra="Transfer-Encoding: chunked\r\n"),
            self.client(model="different"),
            self.client(tools=[{"type": "web_search"}]),
            self.client(tools=[{"type": "namespace", "tools": [{"type": "mcp"}]}]),
            self.client(input=[{"type": "item_reference", "id": "another-response"}]),
            self.client(input=[{"type": "message", "content": [{"type": "input_file"}]}]),
            self.client(input=[{"type": "function_call_output", "output": [{"type": "input_image"}]}]),
            self.client(previous_response_id="another-response"),
        ]
        handler = egress._responses_handler("model", "unused", 1, 10, 65536, reasoning_effort="xhigh")
        with patch.object(egress, "read_key") as credential, patch.object(egress, "_write_log"):
            for client in invalid:
                handler(client)
                client.sendall.assert_called_once_with(egress.BAD_REQUEST)
            credential.assert_not_called()

    def test_reloads_rotated_bearer_rebuilds_request_and_respects_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            key = Path(tmp) / "access-token"
            replacement = Path(tmp) / "replacement"
            handler = egress._responses_handler("model", key, 2, 10, 65536, reasoning_effort="xhigh")
            clients = [self.client(tools=[{"type": "function"}]) for _ in range(3)]
            with patch.object(egress.http.client, "HTTPSConnection") as connect, \
                    patch.object(egress, "_write_log"):
                upstream = connect.return_value
                reply = upstream.getresponse.return_value
                reply.status = 200
                reply.headers.get_content_type.return_value = "text/event-stream"
                reply.read1.side_effect = [
                    b'data: {"type":"response.output_text.delta","delta":"first"}\n\n', b"",
                    b'data: {"type":"response.output_text.delta","delta":"second"}\n\n', b"",
                ]
                for client, token in zip(clients, ("mock-first", "mock-second", "mock-third")):
                    replacement.write_text(token)
                    replacement.chmod(0o600)
                    replacement.replace(key)
                    handler(client)
            self.assertEqual(connect.call_count, 2)
            for call, expected in zip(upstream.request.call_args_list, ("mock-first", "mock-second")):
                self.assertEqual(call.args, ("POST", "/v1/responses"))
                headers = call.kwargs["headers"]
                self.assertEqual(headers["Authorization"], "Bearer " + expected)
                self.assertNotIn("OpenAI-Organization", headers)
                self.assertNotIn(egress.RESPONSES_LITE_HEADER, headers)
                payload = json.loads(call.kwargs["body"])
                self.assertIs(payload["store"], False)
                self.assertEqual(payload["reasoning"], {"effort": "xhigh", "summary": "auto"})
            self.assertIn(b'"delta":"second"', clients[1].sendall.call_args.args[0])
            self.assertIn(b"429", clients[2].sendall.call_args.args[0])

    def test_rejects_replaced_credential_before_connecting(self):
        for kind in ("permissions", "symlink", "fifo", "directory"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                key = root / "access-token"
                key.write_text("mock-first")
                key.chmod(0o600)
                handler = egress._responses_handler("model", key, 1, 10, 65536, reasoning_effort="xhigh")
                replacement = root / "replacement"
                if kind == "permissions":
                    replacement.write_text("mock-unsafe")
                    replacement.chmod(0o644)
                elif kind == "symlink":
                    replacement.symlink_to(key.with_name("target"))
                    replacement.resolve().write_text("mock-target")
                    replacement.resolve().chmod(0o600)
                elif kind == "fifo":
                    os.mkfifo(replacement, 0o600)
                else:
                    replacement.mkdir(mode=0o600)
                    # 通常ファイルとの rename 競合を避け、ディレクトリを同じ名前に配置する。
                    key.rename(root / "old-token")
                replacement.replace(key)
                client = self.client()
                with patch.object(egress.http.client, "HTTPSConnection") as connect, \
                        patch.object(egress, "_write_log") as log:
                    # 旧実装の FIFO 読み取りがテストを停止させないよう監視する。
                    with patch.object(Path, "read_text", return_value="mock-unsafe") as read_text:
                        handler(client)
                    read_text.assert_not_called()
                connect.assert_not_called()
                client.sendall.assert_called_once_with(egress.BAD_GATEWAY)
                self.assertIn("credential_unavailable", str(log.call_args))
                self.assertNotIn(str(key), str(log.call_args))

    def test_responses_lite_header_is_allowlisted_and_validated(self):
        header = "x-openai-internal-codex-responses-lite"
        inputs = [{"type": "additional_tools", "tools": [{"type": "custom", "name": "exec"}]}]
        handler = egress._responses_handler("model", "unused", 3, 10, 65536, reasoning_effort="xhigh")
        with patch.object(egress, "read_key", return_value="mock-bearer"), \
                patch.object(egress.http.client, "HTTPSConnection") as connect, \
                patch.object(egress, "_write_log"):
            upstream = connect.return_value
            upstream.getresponse.return_value.status = 400
            handler(self.client(extra=f"{header.upper()}: true\r\n", input=inputs))
            forwarded = upstream.request.call_args.kwargs
            self.assertEqual(forwarded["headers"].get(header), "true")
            self.assertNotIn("OpenAI-Organization", forwarded["headers"])
            self.assertEqual(json.loads(forwarded["body"])["input"], inputs)
            for extra in ("", f"{header}: false\r\n", f"{header}: true\r\n{header}: true\r\n"):
                client = self.client(extra=extra, input=inputs)
                handler(client)
                client.sendall.assert_called_once_with(egress.BAD_REQUEST)
            connect.assert_called_once()

    def test_claude_upstream_attempt_uses_the_same_budget_gate(self):
        client = Mock()
        client.recv.return_value = b"POST /v1/messages HTTP/1.1\r\nHost: egress\r\n\r\n"
        connect = Mock()
        egress.handle_http(client, ("api.anthropic.com", 443), "mock", 10, 65536,
                           connect=connect, budget=threading.Semaphore(0))
        connect.assert_not_called()
        client.sendall.assert_called_once_with(egress.BUDGET_EXHAUSTED)

    def test_claude_rejects_server_compaction_before_connecting(self):
        payload = json.dumps({"model": "claude-test", "messages": [],
                              "context_management": {"edits": [{"type": "compact_20260112"}]}}).encode()
        client = Mock()
        client.recv.return_value = (b"POST /v1/messages HTTP/1.1\r\nHost: egress\r\n"
                                    b"Content-Length: %d\r\n\r\n" % len(payload) + payload)
        connect = Mock(side_effect=OSError("mocked upstream"))
        budget = egress._AttemptBudget(1)
        handler = egress._messages_handler(("example.test", 443), "fixture", 10, 65536,
                                           connect, "x-api-key", 443, budget, model="claude-test")
        with patch.object(egress, "_write_log"):
            handler(client)
        client.sendall.assert_called_once_with(egress.BAD_REQUEST)
        connect.assert_not_called()
        self.assertEqual(budget.close(), 0)

    def test_codex_reconciles_http_and_sse_model_evidence(self):
        for headers, sse_models, body_model, expected in (
            (["served-model"], [], {}, "served-model"),
            ([], [{"OpenAI-Model": "served-model"}], {}, "served-model"),
            (["served-model"], [{"X-OpenAI-Model": ["served-model"]}],
             {"model": "served-model"}, "served-model"),
            ([], [], {"model": "served-model"}, "served-model"),
            (["other-model"], [], {"model": "served-model"}, "-"),
            ([], [{"openai-model": "other-model"}], {"model": "served-model"}, "-"),
            ([], [{"openai-model": "served-model"}, {"openai-model": "other-model"}],
             {"model": "served-model"}, "-"),
            (["served-model"], [{"openai-model": "other-model"}], {}, "-"),
            (["served-model", "other-model"], [{"openai-model": "served-model"}], {}, "-"),
            (["invalid model"], [], {"model": "served-model"}, "-"),
            (["served-model"], [{"openai-model": "invalid model"}], {}, "-"),
            (["served-model"], [], {"model": ["served-model"]}, "-"),
            ([], [], {}, "-"),
        ):
            with self.subTest(headers=headers, sse_models=sse_models, body_model=body_model):
                start = [{"type": "response.created", "response": {"headers": h}} for h in sse_models[:-1]]
                completed = {"type": "response.completed", "response": {**body_model, "usage": {
                    "input_tokens": 20, "output_tokens": 5, "input_tokens_details": {"cached_tokens": 0},
                }}}
                if sse_models:
                    completed["response"]["headers"] = sse_models[-1]
                wire = b"".join(b"data: " + json.dumps(event).encode() + b"\n\n"
                                for event in [*start, completed])
                output, logs = self.relay_responses([wire[:19], wire[19:]], headers)
                self.assertTrue(output.endswith(wire))
                self.assertEqual(logs[-1], call(f"responses metrics 0 0 5 20 {expected}\n"))

    def relay_responses(self, chunks, headers=()):
        client = self.client()
        with patch.object(egress, "read_key", return_value="mock-bearer"), \
                patch.object(egress.http.client, "HTTPSConnection") as connect, \
                patch.object(egress, "_write_log") as log:
            handler = egress._responses_handler(
                "model", "unused", 1, 10, 65536, reasoning_effort="xhigh")
            reply = connect.return_value.getresponse.return_value
            reply.status = 200
            reply.headers.get_content_type.return_value = "text/event-stream"
            reply.headers.get_all.return_value = headers
            reply.read1.side_effect = [*chunks, b""]
            handler(client)
            reply.headers.get_all.assert_called_once_with("OpenAI-Model", ())
        return b"".join(entry.args[0] for entry in client.sendall.call_args_list), log.call_args_list

    def test_upstream_sse_failure_is_replaced_before_any_bytes_reach_candidate(self):
        good = b'data: {"type":"response.output_text.delta","delta":"visible"}\n\n'
        tail = b'data: {"type":"response.completed","response":{"usage":{}}}\n\n'
        for bad in (
            b'event: response.failed\r\ndata: {"type":"response.failed",\r\n'
            b'data: "response":{"error":{"code":"usage_limit_reached","message":"private plan detail"}}}\r\n\r\n',
            b'data: {"type":"error","error":{"message":"private plan detail"}}\r\r',
            b'event: response.failed\ndata: private plan detail\n\n',
        ):
            with self.subTest(bad=bad):
                wire = good + bad + tail
                output, logs = self.relay_responses([bytes([byte]) for byte in wire])
                body = output.partition(b"\r\n\r\n")[2]
                self.assertTrue(body.startswith(good))
                failure = body[len(good):]
                self.assertNotIn(b"private plan detail", output)
                self.assertNotIn(b"usage_limit_reached", output)
                self.assertNotIn(tail, output)
                document = json.loads(failure.split(b"data: ", 1)[1])
                self.assertEqual(document, {"type": "response.failed", "response": {
                    "error": {"code": "upstream_error", "message": "Upstream response failed"},
                }})
                self.assertIn(call("responses metrics unavailable 0\n"), logs)

    def test_claude_usage_with_unexpected_iterations_is_incomplete(self):
        usage = {"input_tokens": 10, "output_tokens": 5, "iterations": [
            {"type": "compaction", "output_tokens": 128001},
            {"type": "message", "output_tokens": 5},
        ]}
        events = [
            {"type": "message_start", "message": {"model": "claude-served", "content": []}},
            {"type": "message_delta", "usage": usage},
            {"type": "message_stop"},
        ]
        with patch.object(egress, "_write_log") as log:
            streaming = egress._MessagesMetrics()
            for event in events:
                streaming.feed(b"data: " + json.dumps(event).encode() + b"\n\n")
            streaming.close()
            plain = egress._MessagesMetrics()
            plain.message({"type": "message", "content": [], "model": "claude-served", "usage": usage})
            plain.close()
        self.assertEqual(log.call_args_list, [call("messages metrics partial 0 missing missing missing claude-served\n")] * 2)

    def test_messages_wire_usage_handles_streaming_json_and_token_counting(self):
        blocks = [{"type": "tool_use", "id": "call-one"}, {"type": "server_tool_use", "id": "call-two"}]
        events = [
            {"type": "message_start", "message": {"model": "claude-served", "content": [],
                                                   "usage": {"output_tokens": 1, "input_tokens": 15}}},
            *[{"type": "content_block_start", "content_block": block} for block in blocks],
            {"type": "message_delta", "usage": {"output_tokens": 40, "input_tokens": 30}},
            {"type": "message_delta", "usage": {"output_tokens": 100}},
        ]
        stream = b"".join(b"data: " + json.dumps(event).encode() + b"\r\n\r\n" for event in events)
        for path, content_type, body, record in (
            (b"/v1/messages?beta=true", b"text/event-stream",
             stream + b'data: {"type":"message_stop"}\r\n\r\n', "2 missing 100 30 claude-served"),
            (b"/v1/messages", b"text/event-stream", stream, "partial 2 missing 100 30 claude-served"),
            (b"/v1/messages", b"application/json", json.dumps(
                {"type": "message", "model": "claude-served", "content": blocks,
                 "usage": {"output_tokens": 100, "input_tokens": 30}}).encode(),
             "2 missing 100 30 claude-served"),
            (b"/v1/messages/count_tokens", b"application/json", b'{"input_tokens":120}', "token_count"),
        ):
            with self.subTest(path=path, content_type=content_type, record=record):
                client = Mock()
                payload = json.dumps({
                    "model": "claude-test", "tools": [{"name": "Bash", "input_schema": {"type": "object"}}],
                    "context_management": {"edits": [
                        {"type": "clear_thinking_20251015", "keep": {"type": "thinking_turns", "value": 1}},
                        {"type": "clear_tool_uses_20250919"},
                    ]},
                    "messages": [{"role": "assistant", "content": [
                        {"type": "tool_use", "id": "toolu_test", "name": "Bash", "input": {}}
                    ]}, {"role": "user", "content": [
                        {"type": "tool_result", "tool_use_id": "toolu_test",
                         "content": [{"type": "text", "text": "local file"}]}
                    ]}],
                }).encode()
                client.recv.return_value = (b"POST " + path + b" HTTP/1.1\r\nHost: egress\r\n"
                                            b"Accept-Encoding: gzip\r\nContent-Length: %d\r\n\r\n"
                                            % len(payload) + payload)
                connect = MagicMock()
                upstream = connect.return_value.__enter__.return_value
                if content_type == b"text/event-stream":
                    chunks = (body[:11], body[11:])
                    framing = b"\r\nTransfer-Encoding: chunked\r\n\r\n"
                    wire = b"".join(b"%x\r\n" % len(chunk) + chunk + b"\r\n" for chunk in chunks)
                    wire += b"0\r\n\r\n"
                else:
                    framing = b"\r\nContent-Length: %d\r\n\r\n" % len(body)
                    wire = body
                upstream.makefile.return_value = io.BytesIO(
                    b"HTTP/1.1 200 OK\r\nContent-Type: " + content_type + framing + wire)
                budget = egress._AttemptBudget(1)
                handler = egress._messages_handler(("example.test", 443), "fixture", 10, 65536,
                                                   connect, "x-api-key", 443, budget, model="claude-test")
                with patch.object(egress, "_write_log") as log:
                    handler(client)
                    self.assertIn(call("messages metrics started\n"), log.call_args_list)
                    self.assertEqual(log.call_args, call("messages metrics " + record + "\n"))
                self.assertTrue(b"".join(entry.args[0] for entry in client.sendall.call_args_list).endswith(body))
                head, sent = upstream.sendall.call_args.args[0].split(b"\r\n\r\n", 1)
                self.assertIn(b"Accept-Encoding: identity", head.split(b"\r\n"))
                self.assertEqual(sent, payload)
                client.sendall.reset_mock()
                handler(client)
                client.sendall.assert_called_once_with(egress.BUDGET_EXHAUSTED)
                self.assertEqual(budget.close(), 1)
                self.assertFalse(budget.admit())
                connect.assert_called_once()

    def test_failed_token_count_keeps_generation_metrics_complete(self):
        payload = b'{"model":"claude-test","messages":[]}'
        body = (b'{"type":"message","model":"claude-served","content":[],'
                b'"usage":{"input_tokens":9,"output_tokens":5,"cache_read_input_tokens":0}}')
        for failed_reply, status in (
            (b"HTTP/1.1 429 Too Many Requests\r\nContent-Length: 0\r\n\r\n", b"429"),
            (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 1\r\n\r\n{", b"502"),
            (None, b"502"),
        ):
            with self.subTest(failed_reply=failed_reply):
                connect = MagicMock()
                failed, success = MagicMock(), MagicMock()
                failed.__enter__.return_value.makefile.return_value = io.BytesIO(failed_reply or b"")
                success.__enter__.return_value.makefile.return_value = io.BytesIO(
                    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                    b"Content-Length: %d\r\n\r\n" % len(body) + body)
                connect.side_effect = [failed if failed_reply else OSError("connection failed"), success]
                budget = egress._AttemptBudget(2)
                handler = egress._messages_handler(("example.test", 443), "fixture", 10, 65536,
                                                   connect, "x-api-key", 443, budget, model="claude-test")
                with patch.object(egress, "_write_log") as log:
                    for request_path, expected_status in (
                        (egress.COUNT_TOKENS_PATH, status),
                        (egress.MESSAGES_PATH, b"200"),
                    ):
                        client = Mock()
                        client.recv.return_value = (
                            b"POST " + request_path + b" HTTP/1.1\r\nHost: egress\r\n"
                            b"Content-Length: %d\r\n\r\n" % len(payload) + payload)
                        handler(client)
                        client.sendall.assert_called_once()
                        self.assertTrue(client.sendall.call_args.args[0].startswith(b"HTTP/1.1 " + expected_status))
                    self.assertEqual(budget.close(), 2)
                lines = "".join(entry.args[0] for entry in log.call_args_list) + "egress attempts 2\n"
                docker = Mock(return_value=SimpleNamespace(returncode=0, stdout="", stderr=lines))
                records, complete, observed = sandbox._egress_metrics(docker, "egress", "messages")
                self.assertTrue(complete)
                self.assertEqual(observed, 0)
                self.assertEqual(records[0]["kind"], "token_count")
                self.assertEqual(records[1]["output_tokens"], 5)

    def test_retry_recovers_only_when_first_attempt_failed_before_sending(self):
        body = b'{"type":"message","content":[],"usage":{"cache_read_input_tokens":0,"output_tokens":5}}'
        reply = (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                 b"Content-Length: %d\r\n\r\n" % len(body) + body)
        for before_send in (True, False):
            with self.subTest(before_send=before_send):
                payload = b'{"model":"claude-test","messages":[]}'
                client = Mock()
                client.recv.return_value = (b"POST /v1/messages HTTP/1.1\r\nHost: egress\r\n"
                                            b"Content-Length: %d\r\n\r\n" % len(payload) + payload)
                failed, successful = MagicMock(), MagicMock()
                successful.__enter__.return_value.makefile.return_value = io.BytesIO(reply)
                failed.__enter__.return_value.sendall.side_effect = OSError("interrupted upload")
                first = ssl.SSLError("TLS handshake failed") if before_send else failed
                connect = Mock(side_effect=[first, successful])
                budget = egress._AttemptBudget(2)
                handler = egress._messages_handler(("example.test", 443), "fixture", 10, 65536,
                                                   connect, "x-api-key", 443, budget, model="claude-test")
                with patch.object(egress, "_write_log") as log:
                    handler(client)
                    client.sendall.assert_called_once_with(egress.BAD_GATEWAY)
                    client.sendall.reset_mock()
                    handler(client)
                    self.assertTrue(client.sendall.call_args.args[0].endswith(body))
                    self.assertEqual(budget.close(), 2)
                    handler(client)
                    self.assertEqual(client.sendall.call_args.args[0], egress.BUDGET_EXHAUSTED)
                lines = "".join(entry.args[0] for entry in log.call_args_list) + "egress attempts 2\n"
                docker = Mock(return_value=SimpleNamespace(returncode=0, stdout="", stderr=lines))
                records, complete, _ = sandbox._egress_metrics(docker, "egress", "messages")
                self.assertEqual(len(records), 2)
                self.assertEqual(complete, before_send)
                if before_send:
                    self.assertEqual(records[0], {
                        "kind": "not_sent", "tool_calls": 0, "cache_read_input_tokens": None, "output_tokens": 0,
                    })
                else:
                    self.assertTrue(records[0]["incomplete"])

    def test_measured_gateway_logs_total_on_shutdown(self):
        def register(signum, handler):
            handler(signum, None)

        server = Mock(server_address=("localhost", 18888))
        with patch.object(egress, "_serve", return_value=server), \
                patch.object(egress, "read_key", return_value="fixture"), \
                patch.object(egress.signal, "signal", side_effect=register), \
                patch.object(egress.sys, "stdout", new=io.StringIO()) as out, \
                patch.object(egress, "_write_log") as log:
            self.assertEqual(egress.main(["--http", "18888=example.test:80",
                                          "--key-file", "fixture", "--anthropic-model", "model"]), 0)
            self.assertEqual(out.getvalue(), "ready 18888\n")
        server.shutdown.assert_called_once()
        server.server_close.assert_called_once()
        log.assert_called_once_with("egress attempts 0\n")

    def test_empty_model_does_not_fall_back_to_unfiltered_gateway(self):
        with patch.object(egress, "start") as start, patch.object(egress, "read_key") as credential, \
                patch.object(egress.sys, "stderr", new=io.StringIO()):
            self.assertEqual(egress.main(["--http", "18888=example.test:80",
                                          "--key-file", "fixture", "--anthropic-model", ""]), 2)
        start.assert_not_called()
        credential.assert_not_called()

    def test_messages_rejects_external_inputs_and_wrong_model_before_upstream(self):
        connect = Mock()
        budget = egress._AttemptBudget(1)
        handler = egress._messages_handler(("example.test", 443), "fixture", 10, 65536,
                                           connect, "x-api-key", 443, budget, model="model")
        invalid = [
            b'{"model":"different","model":"model","messages":[]}',
            b'{"model":"model","messages":[],"temperature":NaN}',
        ]
        invalid.extend(json.dumps({"model": "model", "messages": [], **bad}).encode() for bad in (
            {"model": "different"},
            {"tools": [{"type": "web_search_20250305", "name": "web_search"}]},
            {"tools": [{"type": "web_fetch_20250910", "name": "web_fetch"}]},
            {"tools": [{"type": "code_execution_20260120", "name": "code_execution"}]},
            {"tools": [{"type": "custom", "name": "WebFetch", "input_schema": {"type": "object"}}]},
            {"tools": [None]},
            {"mcp_servers": [{"type": "url", "url": "https://example.test"}]},
            {"container": "container-id"},
            {"context_management": None},
            {"context_management": {"edits": "clear_thinking_20251015"}},
            {"context_management": {"edits": [{"type": ["clear_thinking_20251015"]}]}},
            {"context_management": {"edits": [{"type": "clear_thinking_20251015"},
                                              {"type": "compact_20260112"}]}},
            {"messages": [{"role": "user", "content": [{"type": "tool_result", "content": [
                {"type": "image", "source": {"type": "url", "url": "https://example.test"}}
            ]}]}]},
        ))
        for path in (b"/v1/messages", b"/v1/messages/count_tokens"):
            for body in invalid:
                with self.subTest(path=path, body=body):
                    client = Mock()
                    client.recv.return_value = (b"POST " + path + b" HTTP/1.1\r\n"
                                                b"Content-Length: %d\r\n\r\n" % len(body) + body)
                    handler(client)
                    client.sendall.assert_called_once_with(egress.BAD_REQUEST)
        connect.assert_not_called()
        self.assertEqual(budget.close(), 0)

    def test_wire_metrics_deduplicate_finished_tool_events_and_preserve_cache_missingness(self):
        tool = {"type": "custom_tool_call", "call_id": "call-one"}
        events = [
            {"type": "response.output_item.done", "item": tool},
            {"type": "response.completed", "response": {"output": [tool],
                                                        "usage": {"input_tokens": 20, "output_tokens": 5}}},
        ]
        with patch.object(egress, "_write_log") as log:
            metrics = egress._ResponsesMetrics()
            stream = b"".join(b"data: " + json.dumps(event).encode() + b"\r\n\r\n" for event in events)
            for offset in range(0, len(stream), 7):
                metrics.feed(stream[offset:offset + 7])
            self.assertEqual(log.call_args_list, [call("responses tool observed\n"),
                                                  call("responses metrics 1 missing 5 20 -\n")])

    def test_completed_without_output_keeps_tool_count_and_usage(self):
        for output in ({}, {"output": None}):
            with self.subTest(output=output), patch.object(egress, "_write_log") as log:
                metrics = egress._ResponsesMetrics()
                events = [
                    {"type": "response.output_item.done",
                     "item": {"type": "function_call", "call_id": "call-one"}},
                    {"type": "response.completed", "response": {
                        "id": "resp", **output,
                        "usage": {"input_tokens": 20, "input_tokens_details": {"cached_tokens": 7},
                                  "output_tokens": 5, "total_tokens": 25}}},
                ]
                for event in events:
                    metrics.feed(b"data: " + json.dumps(event).encode() + b"\n\n")
                metrics.close()
                expected = "responses metrics unavailable 1\n" if output else "responses metrics 1 7 5 20 -\n"
                self.assertEqual(log.call_args_list, [call("responses tool observed\n"), call(expected)])

    def test_incomplete_wire_metrics_preserve_observed_lower_bound(self):
        with patch.object(egress, "_write_log") as log:
            metrics = egress._ResponsesMetrics()
            event = {"type": "response.output_item.done",
                     "item": {"type": "function_call", "call_id": "observed"}}
            metrics.feed(b"data: " + json.dumps(event).encode() + b"\n\n")
            metrics.feed(b'data: {"type":"response.output_item.done","item":')
            metrics.close()
            metrics.close()
            self.assertEqual(log.call_args_list, [call("responses tool observed\n"),
                                                  call("responses metrics unavailable 1\n")])

        with tempfile.TemporaryDirectory() as tmp:
            usage = Path(tmp) / "usage.json"
            for tail in ("responses metrics unavailable 1\n", ""):
                with self.subTest(tail=tail):
                    docker = Mock(return_value=SimpleNamespace(
                        returncode=0, stdout="ready 18888\n",
                        stderr="responses metrics started\n" * 2
                               + "responses tool observed\n" * 4 + "responses metrics 3 5 25 20 served-model\n" + tail))
                    records, complete, observed = sandbox._egress_metrics(docker, "egress", "responses")
                    sandbox._write_usage(usage, [], "codex", records,
                                         metrics_complete=complete, observed=observed)
                    saved = json.loads(usage.read_text())
                    self.assertIsNone(saved["tool_calls"])
                    self.assertIsNone(saved["output_tokens"])
                    self.assertEqual(saved["tool_calls_observed"], 4)
                    self.assertEqual(run.budget_exceeded(
                        saved, {"tool_calls": 2, "output_tokens": 20}), ["output_tokens", "tool_calls"])

    def test_responses_connect_failure_records_an_attempt_without_generation(self):
        budget = egress._AttemptBudget(1)
        handler = egress._responses_handler("model", "unused", 1, 10, 65536,
                                            reasoning_effort="xhigh", budget=budget)
        client = self.client()
        with patch.object(egress, "read_key", return_value="mock-bearer"), \
                patch.object(egress.http.client, "HTTPSConnection") as connect, \
                patch.object(egress, "_write_log") as log:
            upstream = connect.return_value
            upstream.connect.side_effect = ssl.SSLError("TLS handshake failed")
            handler(client)
            client.sendall.assert_called_once_with(egress.BAD_GATEWAY)
            upstream.request.assert_not_called()
            upstream.close.assert_called_once()
            self.assertEqual(log.call_args_list, [
                call("responses metrics started\n"),
                call("responses metrics not_sent\n"),
                call("responses 18888 REJECT bad_gateway\n"),
            ])
        self.assertEqual(budget.close(), 1)

    def test_upstream_error_bodies_never_reach_the_candidate(self):
        handler = egress._responses_handler("model", "unused", 1, 10, 65536, reasoning_effort="xhigh")
        client = self.client()
        with patch.object(egress, "read_key", return_value="mock-bearer"), \
                patch.object(egress.http.client, "HTTPSConnection") as connect, patch.object(egress, "_write_log") as log:
            upstream = connect.return_value
            reply = upstream.getresponse.return_value
            reply.status = 401
            reply.read1.return_value = b"mock-bearer"
            handler(client)
            upstream.close.assert_called_once()
            reply.read1.assert_not_called()
            self.assertIn(call("responses metrics started\n"), log.call_args_list)
            self.assertIn(call("responses metrics unavailable 0\n"), log.call_args_list)
        client.sendall.assert_called_once()
        self.assertIn(b"401", client.sendall.call_args.args[0])
        self.assertNotIn(b"mock-bearer", client.sendall.call_args.args[0])

    def test_incomplete_terminal_usage_can_prove_an_output_budget_breach(self):
        event = {"type": "response.incomplete", "response": {
            "usage": {"output_tokens": 128001, "input_tokens_details": {"cached_tokens": 5}},
        }}
        with patch.object(egress, "_write_log") as log:
            metrics = egress._ResponsesMetrics()
            metrics.feed(b"data: " + json.dumps(event).encode() + b"\n\n")
            metrics.close()
        docker = Mock(return_value=SimpleNamespace(
            returncode=0, stdout="", stderr="responses metrics started\n" + log.call_args.args[0]))
        records, complete, observed = sandbox._egress_metrics(docker, "egress", "responses")
        with tempfile.TemporaryDirectory() as tmp:
            usage = Path(tmp) / "usage.json"
            sandbox._write_usage(usage, [], "codex", records,
                                 metrics_complete=complete, observed=observed)
            saved = json.loads(usage.read_text())
        self.assertIsNone(saved["tool_calls"])
        self.assertEqual(saved["output_tokens_observed"], 128001)
        self.assertEqual(run.budget_exceeded(
            saved, {"tool_calls": 2, "output_tokens": 128000}), ["output_tokens"])
