"""Pins the launcher's rejection branches for credentials, upstreams, images and versions.

Each rejection fails the test when its guard is removed from the source; accepted
cases are the controls. ``docker`` is a fake,
every credential is a synthetic value in a temporary directory, and nothing
listens on or connects to a socket.
"""
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from bench import codex, egress, sandbox

FAKE_KEY = "unit-test-not-a-key"
ROOT = Path(__file__).resolve().parents[1]


class TempCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()

    def key(self, relative, directory_mode=0o700):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(FAKE_KEY)
        path.chmod(0o600)
        if path.parent != self.root:
            path.parent.chmod(directory_mode)
        return path


class CodexCredentialPlacementTest(TempCase):
    def credential(self, path, client_auth="api-key", workspace=None):
        args = SimpleNamespace(key_file=str(path), client_auth=client_auth)
        return sandbox._codex_credential(args, str(workspace or self.workspace))

    def assert_rejected(self, message, path, client_auth="api-key", workspace=None):
        with self.assertRaisesRegex(sandbox.UsageError, message):
            self.credential(path, client_auth, workspace)

    def test_dedicated_credentials_outside_the_workspace_are_accepted(self):
        for path, client_auth in ((self.key("credentials/key"), "api-key"),
                                  (self.key("oauth/access-token"), "oauth")):
            with self.subTest(client_auth=client_auth):
                self.assertEqual(self.credential(path, client_auth), str(path))

    def test_credentials_overlapping_the_workspace_are_rejected(self):
        outside = "outside the candidate workspace"
        for relative in ("workspace/key", "workspace/private/key"):
            with self.subTest(relative=relative):
                self.assert_rejected(outside, self.key(relative))
        link = self.root / "alias"
        link.symlink_to(self.workspace, target_is_directory=True)
        self.assert_rejected(outside, link / "key")
        with self.subTest("workspace given through a symlink"):
            self.assert_rejected(outside, self.key("workspace/key"), workspace=link)
        with self.subTest("OAuth directory inside the workspace"):
            self.assert_rejected(outside, self.key("workspace/oauth/access-token"), "oauth")
        with self.subTest("OAuth directory is the workspace"):
            self.assert_rejected(outside, self.key("shared/access-token"), "oauth", self.root / "shared")
        with self.subTest("OAuth directory contains the workspace"):
            path = self.key("parent/access-token")
            (self.root / "parent/workspace").mkdir()
            self.assert_rejected(outside, path, "oauth", self.root / "parent/workspace")

    def test_client_authentication_caches_are_rejected(self):
        for relative, client_auth in (
                (".codex/key", "api-key"), (".claude/key", "api-key"),
                (".codex-profile/key", "api-key"), ("plain/auth.json", "api-key"),
                ("home/.codex/access-token", "oauth")):
            with self.subTest(relative=relative):
                self.assert_rejected("authentication caches", self.key(relative), client_auth)
        link = self.root / "innocent"
        link.symlink_to(self.root / ".codex", target_is_directory=True)
        with self.subTest("cache reached through a symlinked parent"):
            self.assert_rejected("authentication caches", link / "key")

    def test_oauth_directory_must_be_private(self):
        for index, mode in enumerate((0o755, 0o750, 0o500)):
            with self.subTest(mode=oct(mode)):
                path = self.key(f"oauth{index}/access-token", directory_mode=mode)
                self.addCleanup(path.parent.chmod, 0o700)
                self.assert_rejected("mode 700", path, "oauth")

    def test_oauth_file_must_be_named_access_token(self):
        self.assert_rejected("requires access-token", self.key("oauth/token"), "oauth")

    def test_symlinked_relative_and_comma_key_paths_are_rejected(self):
        target = self.key("credentials/key")
        link = self.root / "credentials/link"
        link.symlink_to(target)
        for path in (link, Path("credentials/key"), self.key("with,comma/key")):
            with self.subTest(path=str(path)):
                self.assert_rejected("dedicated key file", path)


class UpstreamPinTest(TempCase):
    def launch(self, endpoint="https://api.openai.com", auth_style="bearer"):
        task = self.workspace / "TASK.md"
        task.write_text("mock task")
        args = SimpleNamespace(agent_image="agent:tag", egress_image="egress:tag",
                               endpoint=endpoint, key_file=str(self.key("credentials/key")),
                               auth_style=auth_style, client_auth="api-key", client="codex",
                               model="model", reasoning_effort=None, max_turns=None,
                               max_requests=1, memory="8g", cpus="4")
        env = {"BENCH_RUN_ID": "run", "BENCH_WORKSPACE": str(self.workspace),
               "BENCH_TASK_FILE": str(task), "BENCH_USAGE_FILE": str(self.root / "usage.json"),
               "BENCH_EDITABLE_PATHS": '["src"]', "BENCH_WALL_SECONDS": "60",
               "BENCH_TOOL_CALLS": "1"}
        docker = Mock(return_value=SimpleNamespace(returncode=1, stdout="", stderr=""))
        popen = Mock()
        with self.assertRaises(sandbox.UsageError) as raised:
            sandbox.run_sandbox(args, env, docker=docker, popen=popen, out=io.StringIO())
        popen.assert_not_called()
        return str(raised.exception), docker

    def test_launcher_sends_codex_credentials_only_to_the_fixed_origin(self):
        # 対照: 正しい接続先は引数検査を通り、image の確認まで進む。
        message, docker = self.launch()
        self.assertIn("sandbox image", message)
        docker.assert_called()
        for endpoint, auth_style in (
                ("https://192.0.2.10", "bearer"), ("https://api.openai.com.example.test", "bearer"),
                ("http://api.openai.com:443", "bearer"), ("https://api.openai.com:8443", "bearer"),
                ("https://api.openai.com", "x-api-key"), ("https://api.openai.com", "both")):
            with self.subTest(endpoint=endpoint, auth_style=auth_style):
                message, docker = self.launch(endpoint, auth_style)
                self.assertIn("requires https://api.openai.com with bearer auth", message)
                docker.assert_not_called()

    def test_gateway_serves_openai_only_for_the_fixed_origin(self):
        def stop_at_once(signum, handler):
            handler(signum, None)

        for route, code in (("api.openai.com:443", 0), ("example.test:443", 2),
                            ("api.openai.com:8443", 2), ("api.openai.com.example.test:443", 2)):
            with self.subTest(route=route), \
                    patch.object(egress, "_serve",
                                 return_value=Mock(server_address=("localhost", 18888))) as serve, \
                    patch.object(egress, "read_key", return_value="fixture") as read_key, \
                    patch.object(egress.signal, "signal", side_effect=stop_at_once), \
                    patch.object(egress.sys, "stdout", new=io.StringIO()), \
                    patch.object(egress.sys, "stderr", new=io.StringIO()), \
                    patch.object(egress, "_write_log"):
                self.assertEqual(egress.main([
                    "--https", "18888=" + route, "--key-file", "fixture", "--openai-model", "model",
                    "--reasoning-effort", "xhigh", "--request-limit", "1", "--auth-style", "bearer",
                ]), code)
                if code:
                    read_key.assert_not_called()
                    serve.assert_not_called()


class IsolationAndVersionTest(unittest.TestCase):
    def test_only_an_isolated_bridge_network_is_accepted(self):
        for internal, driver, expected in ((True, "bridge", True), (False, "bridge", False),
                                           (None, "bridge", False), (True, "host", False),
                                           (True, "macvlan", False)):
            with self.subTest(internal=internal, driver=driver):
                out = json.dumps([{"Internal": internal, "Driver": driver, "IPAM": {"Config": [{}]}}])
                docker = Mock(return_value=SimpleNamespace(returncode=0, stdout=out))
                self.assertIs(sandbox._network_isolated(docker, "net"), expected)

    def version(self, client, output):
        docker = Mock(return_value=SimpleNamespace(returncode=0, stdout=output + "\n"))
        return sandbox._client_version(docker, client, "image"), docker.call_args.args[0]

    def test_pinned_clients_reject_any_other_version(self):
        for client, template, pinned in (("codex", "codex-cli %s", codex.VERSION),
                                         ("opencode", "opencode v%s", sandbox.opencode.VERSION)):
            with self.subTest(client=client):
                self.assertEqual(self.version(client, template % pinned)[0], pinned)
                major, minor, patch_number = map(int, pinned.split("."))
                for other in ((major, minor, patch_number - 1), (major, minor, patch_number + 1),
                              (major, minor - 1, patch_number), (major, minor + 1, patch_number),
                              (major + 1, minor, patch_number)):
                    if min(other) < 0:
                        continue
                    with self.subTest(client=client, other=other), \
                            self.assertRaisesRegex(sandbox.UsageError, "client version"):
                        self.version(client, template % ".".join(map(str, other)))

    def test_version_probe_container_clears_every_proxy_variable(self):
        argv = self.version("codex", "codex-cli " + codex.VERSION)[1]
        passed = [argv[index + 1] for index, arg in enumerate(argv) if arg == "-e"]
        for name in ("HTTP_PROXY", "HTTPS_PROXY", "FTP_PROXY", "NO_PROXY", "ALL_PROXY"):
            for alias in (name, name.lower()):
                with self.subTest(alias=alias):
                    self.assertIn(alias + "=", passed)
                    # docker run の option は image より前に置かないと効かない。
                    self.assertLess(argv.index(alias + "="), argv.index("image"))

    def test_codex_web_search_is_disabled(self):
        argv = codex.command("model", "http://egress:18888/v1", "xhigh")
        self.assertEqual(argv[argv.index('web_search="disabled"') - 1], "-c")

    def test_codex_image_verifies_the_download_before_unpacking_it(self):
        text = (ROOT / "cases/env/agent-codex/Dockerfile").read_text(encoding="utf-8")
        # Docker は RUN の継続行に挟んだコメント行を捨てるので、先に除いてから連結する。
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
        steps = [step.strip() for step in code.replace("\\\n", " ").split("&&")]
        verify = 'echo "${checksum}  /tmp/codex.tar.gz" | sha256sum -c -'
        self.assertIn(verify, steps)
        unpack = next(index for index, step in enumerate(steps) if step.startswith("tar -x"))
        self.assertLess(steps.index(verify), unpack)
        self.assertEqual(len(re.findall(r"checksum=[0-9a-f]{64}\b", text)), 2)


if __name__ == "__main__":
    unittest.main()
