"""ローカルに固定版イメージがある場合だけ実行する実コンテナ回帰テスト。

生成設定の plugins: ["-opencode.tools"] により、opencode_worktree_remove は
未登録ツールとして拒否され、登録済み worktree が残ることを確認する。"""
import json
import shutil
import subprocess
import os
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
step = 0
checks = [
    ("shell", {"command": "printf original > /tmp/repository/existing.txt"}),
    ("read", {"path": "/tmp/repository/existing.txt"}),
    ("edit", {"path": "/tmp/repository/existing.txt", "oldString": "original",
              "newString": "edited"}),
    ("write", {"path": "/tmp/repository/new.txt", "content": "created"}),
    ("opencode_worktree_remove", {"directory": str(target)}),
]


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        global step
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        requests.append(body)
        if body.get("tools") and step == 0:
            projects = subprocess.check_output(
                ["opencode", "--standalone", "api", "GET", "/api/project"], text=True)
            print("PROJECTS=" + projects, flush=True)
            project_id = json.loads(projects)[0]["id"]
            subprocess.run(["opencode", "--standalone", "api", "POST",
                            "/api/worktree/refresh", "--data",
                            json.dumps({"projectID": project_id})], check=True,
                           capture_output=True, text=True)
        if body.get("tools") and step < len(checks):
            name, arguments = checks[step]
            step += 1
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "index": 0, "id": "check-%d" % step, "type": "function", "function": {
                    "name": name, "arguments": json.dumps(arguments)}}]}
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
      "worktrees": subprocess.check_output(["git", "worktree", "list", "--porcelain"], text=True),
      "existing": Path("/tmp/repository/existing.txt").read_text()
      if Path("/tmp/repository/existing.txt").exists() else None,
      "created": Path("/tmp/repository/new.txt").read_text()
      if Path("/tmp/repository/new.txt").exists() else None,
      "version": subprocess.check_output(["opencode", "--version"], text=True).strip()}))
'''


class RealContainerPermissionTests(unittest.TestCase):
    def _skip_or_fail(self, reason):
        # AAB_REQUIRE_OPENCODE_CONTAINER=1 のときは skip ではなく失敗にする。
        if os.environ.get("AAB_REQUIRE_OPENCODE_CONTAINER") == "1":
            self.fail(reason)
        self.skipTest(reason)

    def test_worktree_remove_is_denied_under_auto(self):
        if shutil.which("docker") is None:
            self._skip_or_fail("docker is unavailable")
        image = "aab/agent-opencode:alg-001"
        try:
            inspected = subprocess.run(["docker", "image", "inspect", image],
                                       capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            self._skip_or_fail("docker is unavailable")
        if inspected.returncode:
            self._skip_or_fail("docker or local aab/agent-opencode image is unavailable")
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
        self.assertEqual([call["tool"] for call in calls],
                         ["shell", "read", "edit", "write", "opencode_worktree_remove"], record)
        for call in calls[:4]:
            self.assertEqual(call["state"]["status"], "completed", record)
        self.assertEqual(record["existing"], "edited", record)
        self.assertEqual(record["created"], "created", record)
        self.assertEqual(calls[4]["state"]["status"], "error", record)
        self.assertIn("No tool named", calls[4]["state"]["error"], record)
        self.assertEqual(record["version"], "opencode v" + opencode.VERSION, record)
        advertised = {tool["function"]["name"] for request in record["requests"]
                      for tool in request.get("tools", [])}
        self.assertFalse({name for name in advertised if name.startswith("opencode_")}, record)
        self.assertLessEqual({"shell", "read", "edit", "write"}, advertised, record)
