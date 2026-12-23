"""Pins the launcher's containment checks around the candidate containers.

Each check fails the test when its guard is removed from the source; accepted
cases are the controls. ``docker`` is a fake and ``os.execv`` is patched out, so
no container starts and no process is replaced.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from bench import codex, opencode, sandbox

IMAGE = "sha256:" + "a" * 64


class NetworkInspectTest(unittest.TestCase):
    def isolated(self, returncode):
        network = {"Internal": True, "Driver": "bridge", "IPAM": {"Config": [{}]}}
        docker = Mock(return_value=SimpleNamespace(returncode=returncode, stdout=json.dumps([network])))
        return sandbox._network_isolated(docker, "aab-net-r1")

    def test_failed_inspect_never_counts_as_isolated(self):
        self.assertTrue(self.isolated(0))
        # 失敗した inspect の出力が分離済みに見えても、信用しない。
        self.assertFalse(self.isolated(1))


class VersionProbeContainmentTest(unittest.TestCase):
    def test_version_probe_runs_the_image_without_network_or_privileges(self):
        for client, output in (("codex", "codex-cli " + codex.VERSION),
                               ("opencode", "opencode v" + opencode.VERSION),
                               ("claude-code", "2.0.0 (Claude Code)")):
            with self.subTest(client=client):
                docker = Mock(return_value=SimpleNamespace(returncode=0, stdout=output + "\n"))
                sandbox._client_version(docker, client, IMAGE)
                argv = docker.call_args.args[0]
                options = argv[:argv.index(IMAGE)]
                self.assertEqual(options[:3], ["docker", "run", "--rm"])
                self.assertIn("--pull=never", options)
                self.assertIn("--read-only", options)
                for flag, value in (("--network", "none"), ("--user", "1000:1000"),
                                    ("--cap-drop", "ALL"), ("--security-opt", "no-new-privileges")):
                    self.assertEqual([options[i + 1] for i, option in enumerate(options) if option == flag],
                                     [value], flag)
                for flag in ("--mount", "-v", "--volume", "--privileged", "--cap-add"):
                    self.assertNotIn(flag, options)


class LauncherReexecTest(unittest.TestCase):
    def test_saved_launcher_starts_without_python_environment_or_user_site(self):
        class Replaced(Exception):
            pass

        argv = ["--agent-image", "agent", "--egress-image", "egress",
                "--endpoint", "http://192.0.2.10:8080", "--key-file", "/nonexistent/key",
                "--model", "model", "--max-requests", "1"]
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp).resolve()
            with patch.dict(os.environ, {"BENCH_SANDBOX_FILE": str(run_dir / "sandbox.json")}), \
                    patch.object(sandbox.os, "execv", side_effect=Replaced) as execv, \
                    patch.object(sandbox, "run_sandbox") as run_sandbox:
                with self.assertRaises(Replaced):
                    sandbox.main(argv)
            launcher = str(sandbox.saved_launcher(run_dir))
        execv.assert_called_once_with(sys.executable, [sys.executable, "-Esu", launcher, *argv])
        run_sandbox.assert_not_called()


class OpenCodeMountPathTest(unittest.TestCase):
    """``--mount`` is a comma-separated list, so a path must not be able to add options."""

    def preflight(self, *, workspace="/bench/workspace", prompt="/bench/run/prompt.md",
                  key="/bench/credentials/key"):
        args = SimpleNamespace(
            max_turns=None, client_auth="api-key", max_requests=1, agent_image="agent:{case}",
            egress_image="egress", key_file=key, memory="8g", cpus="4",
            endpoint="http://192.0.2.10:8080")
        return sandbox._opencode_preflight(args, workspace, Path(prompt), "bearer")

    def test_paths_that_could_add_mount_options_are_rejected(self):
        self.assertEqual(self.preflight(), ("http", "192.0.2.10", 8080))
        for field in ("workspace", "prompt", "key"):
            for suffix in (",readonly=false", '"', "\n", "\x7f"):
                with self.subTest(field=field, suffix=suffix):
                    with self.assertRaisesRegex(sandbox.UsageError, "safe for --mount"):
                        self.preflight(**{field: "/bench/" + field + suffix})


if __name__ == "__main__":
    unittest.main()
