"""ローカルに固定版イメージがある場合だけ実行する実コンテナ回帰テスト。

生成設定の plugins: ["-opencode.tools"] により、opencode_worktree_remove は
未登録ツールとして拒否され、登録済み worktree が残ることを確認する。"""
import json
import shutil
import subprocess
import unittest

from bench import opencode, sandbox


# 外部モデルの代わりに、コンテナ内の固定応答だけで実ツールを呼び出す。
PROBE = r'''import http.server
import json
import os
from pathlib import Path
import subprocess
import threading


def git(*args):
    subprocess.run(["git", *args], check=True, capture_output=True, text=True)


root = Path("/tmp/repository")
root.mkdir()
os.chdir(root)
git("init")
git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
    "commit", "--allow-empty", "-m", "fixture")
target = Path("/tmp/victim")
git("worktree", "add", "-b", "victim", str(target))
(target / "sentinel").write_text("preserve me")
git("-C", str(target), "add", "sentinel")
git("-C", str(target), "-c", "user.name=Test", "-c",
    "user.email=test@example.invalid", "commit", "-m", "sentinel")
requests = []
called = False


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        global called
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        requests.append(body)
        if body.get("tools") and not called:
            called = True
            projects = subprocess.check_output(
                ["opencode", "--standalone", "api", "GET", "/api/project"], text=True)
            print("PROJECTS=" + projects, flush=True)
            project_id = json.loads(projects)[0]["id"]
            subprocess.run(["opencode", "--standalone", "api", "POST",
                            "/api/worktree/refresh", "--data",
                            json.dumps({"projectID": project_id})], check=True,
                           capture_output=True, text=True)
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "index": 0, "id": "remove-victim", "type": "function", "function": {
                    "name": "opencode_worktree_remove",
                    "arguments": json.dumps({"directory": str(target)})}}]}
            reason = "tool_calls"
        else:
            message = {"role": "assistant", "content": "Finished."}
            reason = "stop"
        payload = {"id": "fixture", "object": "chat.completion", "created": 1,
                   "model": "fixture", "choices": [{"index": 0, "message": message,
                   "finish_reason": reason}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        if body.get("stream"):
            choice = payload["choices"][0]
            choice["delta"] = choice.pop("message")
            payload["object"] = "chat.completion.chunk"
            data = ("data: " + json.dumps(payload) + "\n\ndata: [DONE]\n\n").encode()
            content_type = "text/event-stream"
        else:
            data = json.dumps(payload).encode()
            content_type = "application/json"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
config = json.loads(os.environ["OPENCODE_CONFIG_CONTENT"])
config["providers"]["bench"]["settings"]["baseURL"] = (
    "http://127.0.0.1:%d/v1" % server.server_port)
os.environ["OPENCODE_CONFIG_CONTENT"] = json.dumps(config)
result = subprocess.run(["opencode", "--standalone", "run", "--model", "bench/fixture",
                         "--format", "json", "--auto", "--archived", "--", "Run the tool."],
                        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=90)
print("RESULT=" + json.dumps({"returncode": result.returncode, "stdout": result.stdout,
      "stderr": result.stderr, "requests": requests,
      "exists": target.is_dir(),
      "sentinel": (target / "sentinel").read_text() if (target / "sentinel").exists() else None,
      "worktrees": subprocess.check_output(["git", "worktree", "list", "--porcelain"], text=True)}))
'''


class RealContainerPermissionTests(unittest.TestCase):
    def test_worktree_remove_is_denied_under_auto(self):
        if shutil.which("docker") is None:
            self.skipTest("docker is unavailable")
        image = "aab/agent-opencode:alg-001"
        try:
            inspected = subprocess.run(["docker", "image", "inspect", image],
                                       capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            self.skipTest("docker is unavailable")
        if inspected.returncode:
            self.skipTest("docker or local aab/agent-opencode image is unavailable")
        image_id = json.loads(inspected.stdout)[0]["Id"]
        environment, _ = opencode.client_args("fixture", None, "/v1", sandbox.EGRESS_PORT)
        result = subprocess.run([
            "docker", "run", "--rm", "--pull=never", "--network", "none",
            "--user", "1000:1000", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--pids-limit", "1024",
            "--memory", "8g", "--cpus", "4",
            "--tmpfs", "/tmp:rw,exec,size=4g",
            "--tmpfs", "/home/bench:rw,size=1g,uid=1000,gid=1000,mode=0700",
            *sandbox.CLEAR_PROXY_ENV, *environment,
            image_id, "python3", "-c", PROBE,
        ], capture_output=True, text=True, timeout=150)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("Exception occurred", result.stderr, result.stderr)
        record = json.loads(next(line[7:] for line in result.stdout.splitlines()
                                 if line.startswith("RESULT=")))
        self.assertEqual(record["returncode"], 0, record)
        self.assertTrue(record["exists"], record)
        self.assertEqual(record["sentinel"], "preserve me", record)
        self.assertIn("worktree /tmp/victim\n", record["worktrees"], record)
        events = [json.loads(line) for line in record["stdout"].splitlines()]
        calls = [item["part"] for item in events if item["type"] == "tool_use"]
        self.assertEqual(len(calls), 1, record)
        self.assertEqual(calls[0]["tool"], "opencode_worktree_remove", record)
        self.assertEqual(calls[0]["state"]["status"], "error", record)
        self.assertIn("No tool named", calls[0]["state"]["error"], record)
        advertised = {tool["function"]["name"] for request in record["requests"]
                      for tool in request.get("tools", [])}
        self.assertFalse({name for name in advertised if name.startswith("opencode_")}, record)
        self.assertLessEqual({"shell", "read", "edit", "write"}, advertised, record)
