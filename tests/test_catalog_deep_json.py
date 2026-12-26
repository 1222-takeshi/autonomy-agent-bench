"""深くネストした JSON の catalog を、両 CLI が読込み失敗(終了コード 2)として扱うことを固定する。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEEP = {"array": "[" * 100000, "object": '{"a":' * 100000}
BASE = "ros@sha256:" + "b" * 64


class DeepCatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.catalog = self.tmp / "catalog.json"

    def run_module(self, module, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", module, *args], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)

    def assert_rejected(self, result):
        self.assertNotIn("Traceback", result.stderr)
        for path in (str(ROOT), str(self.tmp), sys.base_prefix):
            self.assertNotIn(path, result.stderr)
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertEqual(len(result.stderr.splitlines()), 1)

    def test_catalog_cli_rejects_deep_nesting(self):
        for name, text in DEEP.items():
            with self.subTest(name):
                with self.assertRaises(RecursionError):
                    json.loads(text)  # 前提: この入力は構文エラーより先に再帰上限に達する
                self.catalog.write_text(text, encoding="utf-8")
                result = self.run_module("bench.catalog", str(self.catalog))
                self.assert_rejected(result)
                self.assertIn("while decoding a JSON", result.stderr)

    def test_host_env_commands_reject_deep_nesting_without_output(self):
        absent = str(self.tmp / "absent")
        commands = {
            "check-cache": ["--cache-dir", absent],
            "export-cache": ["--cache-dir", absent, "--dest", str(self.tmp / "dest")],
            "render-catalog": ["--output", str(self.tmp / "out.json"), "--image", "ALG-001=x"],
            "build-images": ["--base-image", BASE, "--tag", "t", "--dry-run"],
        }
        for name, text in DEEP.items():
            self.catalog.write_text(text, encoding="utf-8")
            for command, args in commands.items():
                with self.subTest(command=command, nesting=name):
                    result = self.run_module("bench.host_env", command, "--catalog", str(self.catalog), *args)
                    self.assert_rejected(result)
                    self.assertEqual(result.stderr, f"host-env: ValueError: operation failed ({command})\n")
                    self.assertEqual(list(self.tmp.iterdir()), [self.catalog])

    def test_shallow_nesting_keeps_the_existing_message(self):
        self.catalog.write_text("[" * 100 + "]" * 100, encoding="utf-8")
        result = self.run_module("bench.catalog", str(self.catalog))
        self.assertEqual((result.returncode, result.stderr), (2, "catalog must be an object\n"))


if __name__ == "__main__":
    unittest.main()
