"""Tests that read_key rejects line breaks and NUL inside the key file.

Only synthetic values in temporary files are used; no real credentials or
network connections are touched.
"""
import contextlib
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bench.egress as egress


class ReadKeyLineBreakTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def _write_key(self, name, content, *, private=False):
        path = self.dir / name
        path.write_bytes(content.encode("latin-1"))
        if private:
            os.chmod(path, 0o600)
        return path

    def test_ac01_rejects_lf_cr_crlf_and_nul_inside_key(self):
        cases = [
            ("lf_header_injection", "k1\nX-Injected: 1\n"),
            ("lf_only", "k1\nk2"),
            ("cr_header_injection", "k1\rX-Injected: 1"),
            ("crlf_header_injection", "k1\r\nX-Injected: 1\r\n"),
            ("nul_middle", "k1\x00X-Injected: 1"),
            ("nul_leading", "\x00k1"),
            ("nul_trailing", "k1\x00"),
            ("nul_only", "\x00"),
        ]
        for label, content in cases:
            for private in (False, True):
                with self.subTest(case=label, private=private):
                    path = self._write_key(f"{label}_{private}", content, private=private)
                    with self.assertRaises(egress.UsageError) as caught:
                        egress.read_key(path, private=private)
                    self.assertEqual(
                        str(caught.exception), "key file contains line break or NUL")

    def test_ac02_error_message_and_stderr_do_not_leak_key_content(self):
        cases = [
            ("lf", "k1\nX-Injected: 1\n"),
            ("cr", "k1\rX-Injected: 1"),
            ("nul", "k1\x00X-Injected: 1"),
        ]
        for label, content in cases:
            with self.subTest(case=label):
                path = self._write_key(f"leak_{label}", content)
                stderr_buf = io.StringIO()
                with contextlib.redirect_stderr(stderr_buf):
                    with self.assertRaises(egress.UsageError) as caught:
                        egress.read_key(path)
                msg = str(caught.exception)
                self.assertNotIn("k1", msg)
                self.assertNotIn("X-Injected", msg)
                self.assertNotIn("k1", stderr_buf.getvalue())
                self.assertNotIn("X-Injected", stderr_buf.getvalue())

                # ルートは有効にして鍵の読み込みまで到達させる。start は、検査が
                # 抜けたときにサーバが起動してテストが止まらないよう差し替える。
                main_stderr = io.StringIO()
                with contextlib.redirect_stderr(main_stderr), mock.patch.object(
                        egress, "start", side_effect=AssertionError("server started")):
                    rc = egress.main(
                        ["--http", "39199=up.example:8080", "--key-file", str(path)])
                self.assertEqual(rc, 2)
                self.assertEqual(
                    main_stderr.getvalue(), "key file contains line break or NUL\n")

    def test_ac03_strips_surrounding_whitespace_and_trailing_newline(self):
        cases = [
            ("single_trailing_lf", "k1\n"),
            ("leading_and_trailing_spaces", "  k1  "),
            ("tab_and_crlf", "\tk1 \r\n"),
            ("leading_newline_and_trailing_newline", "\nk1\n"),
        ]
        for label, content in cases:
            for private in (False, True):
                with self.subTest(case=label, private=private):
                    path = self._write_key(f"ok_{label}_{private}", content, private=private)
                    self.assertEqual(egress.read_key(path, private=private), "k1")

    def test_ac04_empty_and_whitespace_only_keep_existing_message(self):
        cases = [
            ("empty", ""),
            ("spaces", "   "),
            ("whitespace_and_newlines", " \r\n\t \n"),
        ]
        for label, content in cases:
            with self.subTest(case=label):
                path = self._write_key(f"empty_{label}", content)
                with self.assertRaises(egress.UsageError) as caught:
                    egress.read_key(path)
                self.assertEqual(str(caught.exception), "key file missing or empty")


if __name__ == "__main__":
    unittest.main()
