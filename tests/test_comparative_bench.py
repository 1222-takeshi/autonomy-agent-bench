from contextlib import redirect_stderr
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import signal
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

from bench import egress, run, sandbox, verify
from scripts import run_comparative_bench as comparative


class ComparativeBenchTest(unittest.TestCase):
    def test_dry_run_from_outside_repository(self):
        with tempfile.TemporaryDirectory() as scratch:
            output = Path(scratch) / "comparison"
            result = subprocess.run([
                sys.executable, str(comparative.ROOT / "scripts/run_comparative_bench.py"),
                "--case", "ALG-001", "--case", "ALG-002", "--trials", "2",
                "--out", str(output), "--dry-run",
            ], cwd=scratch, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads((output / "comparison.json").read_text())
            self.assertEqual(len(data["trials"]), 8)
            self.assertEqual({trial["state"] for trial in data["trials"]}, {"planned"})
            self.assertEqual(len(data["catalog_sha256"]), 64)
            markdown = (output / "comparison.md").read_text()
            self.assertIn("| ALG-001 | codex-work |", markdown)
            self.assertEqual(len(list(output.iterdir())), 2)
            self.assertEqual(oct(output.stat().st_mode & 0o777), "0o700")

    def test_live_run_requires_local_codex_configuration_before_execution(self):
        with tempfile.TemporaryDirectory() as scratch:
            output = Path(scratch) / "comparison"
            with mock.patch.object(comparative, "run_trial") as run_trial, redirect_stderr(io.StringIO()):
                code = comparative.main(["--case", "ALG-001", "--out", str(output)])
            self.assertEqual(code, 2)
            run_trial.assert_not_called()
            self.assertFalse(output.exists())

    def test_canonical_loopback_only(self):
        self.assertEqual(comparative.loopback_origin("http://127.0.0.1:8888/v1"),
                         "http://127.0.0.1:8888")
        for endpoint in ("http://127.0.0.1:8766/v1", "http://localhost:8888/v1",
                         "https://example.com/v1", "http://127.0.0.1:8888/v1?x=y",
                         "http://user@127.0.0.1:8888/v1"):
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ValueError):
                    comparative.loopback_origin(endpoint)

    def test_loopback_relay_uses_the_given_local_socket(self):
        class Echo(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.sendall(self.request.recv(32).upper())

        with socketserver.TCPServer(("127.0.0.1", 0), Echo) as endpoint:
            thread = threading.Thread(target=endpoint.handle_request, daemon=True)
            thread.start()
            with sandbox.loopback_relay(endpoint.server_address) as path:
                with socket.socket(socket.AF_UNIX) as downstream:
                    downstream.settimeout(2)
                    downstream.connect(str(path))
                    downstream.sendall(b"local fixture")
                    self.assertEqual(downstream.recv(32), b"LOCAL FIXTURE")
            thread.join(timeout=2)

    def test_local_codex_exec_uses_work_entrypoint_and_local_logging(self):
        argv = sandbox.agent_argv(sandbox.names("fixture"), "image", "/workbench", "/prompt", "fixture",
                                  None, client="codex", reasoning_effort="medium", local=True)
        self.assertIn("codex-work", argv)
        self.assertIn("CODEX_HOME=/home/bench/.codex-work", argv)
        self.assertIn("--pull=never", argv)
        self.assertIn("--log-driver=local", argv)
        self.assertIn('model_providers.bench.base_url="http://egress:18888/v1"', argv)

    def test_interrupted_agent_is_terminated_and_not_scored(self):
        with tempfile.TemporaryDirectory() as scratch:
            child = mock.Mock(pid=1234, returncode=-15)
            child.wait.side_effect = [KeyboardInterrupt, -15]
            out, err = (Path(scratch) / name for name in ("stdout", "stderr"))
            with mock.patch.object(run.subprocess, "Popen", return_value=child), \
                    mock.patch.object(run.os, "killpg") as kill:
                result = run.run_agent(["fixture"], scratch, {}, out, err, 30)
        self.assertTrue(result["cancelled"])
        self.assertEqual(run.decide(result, [], [], None), ("infra_error", "agent_cancelled"))
        self.assertEqual(kill.call_args_list,
                         [mock.call(1234, signal.SIGTERM), mock.call(1234, signal.SIGKILL)])

    def test_reject_external_route_before_opening_egress_socket(self):
        with mock.patch.object(egress, "_serve") as serve, redirect_stderr(io.StringIO()) as stderr:
            code = egress.main(["--https", "18888=api.openai.com:443",
                                "--upstream-socket", "/fixture.sock", "--key-file", "/fixture.key",
                                "--openai-model", "fixture", "--reasoning-effort", "medium",
                                "--request-limit", "1", "--auth-style", "bearer"])
        self.assertEqual(code, 2)
        self.assertIn("Unix upstream requires", stderr.getvalue())
        serve.assert_not_called()

    def test_local_responses_egress_reaches_host_without_cloud(self):
        requests = []

        class Fixture(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(
                    b'data: {"type":"response.completed","response":{"model":"fixture","usage":'
                    b'{"input_tokens":2,"output_tokens":1}}}\n\n'
                )

            def log_message(self, *_args):
                pass

        with HTTPServer(("127.0.0.1", 0), Fixture) as endpoint, tempfile.TemporaryDirectory() as scratch:
            upstream = threading.Thread(target=endpoint.handle_request, daemon=True)
            upstream.start()
            key = Path(scratch) / "fixture.key"
            key.touch(mode=0o600)
            key.write_text("fixture", encoding="ascii")
            with sandbox.loopback_relay(endpoint.server_address) as path:
                handler = egress._responses_handler(
                    "fixture", key, 1, 2, 4096, reasoning_effort="medium",
                    loopback=(endpoint.server_port, path),
                )
                client, gateway = socket.socketpair()
                with client, gateway:
                    client.settimeout(2)
                    body = json.dumps({"model": "fixture", "input": [], "stream": True,
                                       "reasoning": {"effort": "medium"}, "store": True}).encode()
                    client.sendall(b"POST /v1/responses HTTP/1.1\r\nContent-Length: %d\r\n\r\n" % len(body)
                                   + body)
                    with mock.patch.object(egress.http.client, "HTTPSConnection") as cloud, \
                            mock.patch.object(egress, "_write_log"):
                        handler(gateway)
                    cloud.assert_not_called()
                    gateway.shutdown(socket.SHUT_WR)
                    with client.makefile("rb") as response:
                        self.assertIn(b"response.completed", response.read())
            upstream.join(timeout=2)
        self.assertEqual(requests[0][0], "/v1/responses")
        self.assertIs(requests[0][1]["store"], False)

    def test_live_matrix_reads_only_its_manifests_and_preserves_missing_trials(self):
        with tempfile.TemporaryDirectory() as scratch:
            local = Path(scratch)
            bundle = local / "fixture.tar"
            bundle.write_bytes(b"fixture bundle")
            grader = local / "grader"
            grader.mkdir()
            grader_sha = verify.sha256_tree(grader)
            catalog = comparative.read_object(comparative.ROOT / "cases/catalog.json")
            case = catalog["cases"][0]
            case_id = case["id"]
            case["artifacts"]["bundle_sha256"] = hashlib.sha256(bundle.read_bytes()).hexdigest()
            catalog_path = local / "catalog.json"
            comparative.write_json(catalog_path, catalog)
            image = "sha256:" + "a" * 64
            config = local / "config.json"
            comparative.write_json(config, {
                "codex-work": {"endpoint": "http://127.0.0.1:18000/v1", "model": "work-fixture"},
                "cases": {case_id: {"bundle": bundle.name, "package": "fixture", "grader_tests": grader.name,
                                    "agent_image": image}},
            })
            launches = []

            def launch(argv, **kwargs):
                options = dict(zip(argv[4::2], argv[5::2]))
                definition = comparative.read_object(Path(options["--agent"]))
                backend = definition["name"]
                launches.append((backend, options["--run-id"]))
                self.assertIn("--local-loopback", definition["argv"])
                self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
                process = mock.MagicMock()
                process.__enter__.return_value = process
                process.wait.return_value = 3 if backend == "codex-work" else 0
                if backend == "deepseek-local":
                    manifest = Path(options["--runs-dir"]) / case_id / options["--run-id"] / "run.json"
                    manifest.parent.mkdir(parents=True)
                    run._write_manifest(manifest, {
                        "schema_version": 1, "case_id": case_id, "run_id": options["--run-id"],
                        "catalog_sha256": comparative.workspace.sha256_file(options["--catalog"]),
                        "bundle_sha256": case["artifacts"]["bundle_sha256"], "grader_tests_sha256": grader_sha,
                        "image": run.image_ref(case["runtime"]["image"]), "package": "fixture",
                        "status": "pass", "graded": True, "verify": {"counts": {"pass": 2, "total": 2}},
                        "agent": {"name": backend, "sandbox": {"client_version": "2.5.1", "response_model": "fixture"}},
                        "usage": {"input_tokens": 3, "cache_read_input_tokens": 0},
                    })
                return process

            for batch in ("first", "second"):
                output = local / batch
                with mock.patch.object(sandbox, "_inspect_image", side_effect=lambda _docker, ref: {"id": ref}), \
                        mock.patch.object(sandbox, "_client_version"), \
                        mock.patch.object(comparative.subprocess, "Popen", side_effect=launch):
                    code = comparative.main(["--case", case_id, "--out", str(output), "--config", str(config),
                                             "--catalog", str(catalog_path)])
                self.assertEqual(code, 1)
                data = comparative.read_object(output / "comparison.json")
                self.assertEqual([row["state"] for row in data["trials"]], ["pass", "incomplete"])
                passed, missing = data["trials"]
                self.assertTrue(passed["scored"])
                self.assertEqual(passed["usage"]["cache_read_input_tokens"], 0)
                self.assertEqual(len(passed["manifest_sha256"]), 64)
                self.assertNotIn("manifest_sha256", missing)
                self.assertEqual([row["scored"] for row in data["summary"]], [1, 0])
                self.assertIn("| pass | 済 | 2/2 |", (output / "comparison.md").read_text())
            self.assertEqual(len({run_id for _, run_id in launches}), 4)


if __name__ == "__main__":
    unittest.main()
