"""Pins the special-file, vanished-entry and oversize paths of bench.workspace.

Every input is a synthetic value built in a temporary directory: FIFOs, a unix
socket, dangling symlinks, files with their permissions removed and sparse
oversize files. Nothing is opened that could block, and no real model, container
or network is used. Tests that need file permissions to bite skip themselves
when the process is root; every such branch also has a permission-free test
that makes ``lstat`` or the read fail through ``unittest.mock``.
"""
import hashlib
import io
import os
import socket
import stat
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bench.workspace as ws

TOP = "ALG-001"
NO_CHANGES = {"added": [], "modified": [], "deleted": []}


def _write(root, rel, data=b"x"):
    path = Path(root, rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _sparse(path, size):
    with open(path, "wb") as handle:
        handle.truncate(size)
    return path


def _sha(data):
    return hashlib.sha256(data).hexdigest()


class ErrorPathCase(unittest.TestCase):
    def tmp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Path(directory.name)

    def restrict(self, path, mode, probe, flag):
        """chmod ``path`` to ``mode``; skip unless ``os.access(probe, flag)`` is then denied (not root)."""
        original = os.stat(path).st_mode & 0o777
        os.chmod(path, mode)
        self.addCleanup(os.chmod, path, original)
        if os.access(probe, flag):
            self.skipTest("file permissions are not enforced for this user")

    def forbid_reading_fifos(self):
        """Make ``_read_bytes`` fail fast where a regression would block forever opening a FIFO."""
        real = ws._read_bytes

        def guarded(path):
            if stat.S_ISFIFO(os.lstat(str(path)).st_mode):
                raise AssertionError("opened a FIFO: %s" % path)
            return real(path)
        patcher = mock.patch.object(ws, "_read_bytes", guarded)
        patcher.start()
        self.addCleanup(patcher.stop)

    def lstat_fails_for(self, name):
        """Patch ``os.lstat`` so only paths ending in ``name`` fail, like a file that vanished."""
        real = os.lstat

        def flaky(path, *args, **kwargs):
            if str(path).endswith(name):
                raise FileNotFoundError(2, "vanished", str(path))
            return real(path, *args, **kwargs)
        return mock.patch.object(ws.os, "lstat", flaky)


class SpecialEntryTests(ErrorPathCase):
    def make_socket(self, path):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(sock.close)
        try:
            sock.bind(str(path))
        except OSError as exc:
            self.skipTest("cannot bind a unix socket here: %s" % exc)

    def test_socket_is_special_and_is_a_violation_even_when_untouched(self):
        root = self.tmp()
        _write(root, "src/ok.txt", b"ok")
        self.make_socket(root / "src" / "sock")
        snap = ws.snapshot(root)
        self.assertEqual(snap, {"src/ok.txt": _sha(b"ok"), "src/sock": "special"})
        self.assertEqual(ws.check_editable(NO_CHANGES, snap, ["src"]), ["src/sock"])

    def test_fifo_and_dangling_symlink_are_never_opened_for_hashing(self):
        root = self.tmp()
        os.mkfifo(root / "pipe")
        os.symlink("nowhere", root / "dangling")
        with mock.patch.object(ws, "sha256_file") as sha256_file:
            snap = ws.snapshot(root)
        self.assertEqual(snap, {"pipe": "special", "dangling": "symlink"})
        sha256_file.assert_not_called()

    def test_socket_is_never_opened_for_hashing(self):
        root = self.tmp()
        self.make_socket(root / "sock")
        with mock.patch.object(ws, "sha256_file") as sha256_file:
            self.assertEqual(ws.snapshot(root), {"sock": "special"})
        sha256_file.assert_not_called()

    def test_added_fifo_and_dangling_symlink_are_listed_without_reading_them(self):
        self.forbid_reading_fifos()
        root, base = self.tmp(), self.tmp()
        os.mkfifo(root / "pipe")
        os.symlink("nowhere", root / "dangling")
        changes = {"added": ["dangling", "pipe"], "modified": [], "deleted": []}
        self.assertEqual(ws.make_patch(base, root, changes),
                         "Non-regular file dangling\nNon-regular file pipe\n")

    def test_added_socket_is_listed_without_reading_it(self):
        root, base = self.tmp(), self.tmp()
        self.make_socket(root / "sock")
        self.assertEqual(ws.make_patch(base, root, {"added": ["sock"], "modified": [], "deleted": []}),
                         "Non-regular file sock\n")


class VanishedOrUnreadableEntryTests(ErrorPathCase):
    def test_entry_whose_lstat_fails_is_special(self):
        root = self.tmp()
        _write(root, "ghost", b"g")
        _write(root, "kept", b"k")
        with self.lstat_fails_for("ghost"):
            snap = ws.snapshot(root)
        self.assertEqual(snap, {"ghost": "special", "kept": _sha(b"k")})
        self.assertEqual(ws.check_editable(NO_CHANGES, snap, ["ghost", "kept"]), ["ghost"])

    def test_regular_file_that_cannot_be_read_is_special(self):
        root = self.tmp()
        _write(root, "locked", b"l")
        _write(root, "kept", b"k")
        for error in (PermissionError(13, "denied"), FileNotFoundError(2, "vanished"), IsADirectoryError(21, "dir")):
            with self.subTest(error=type(error).__name__):
                with mock.patch.object(ws, "sha256_file", side_effect=error) as sha256_file:
                    snap = ws.snapshot(root)
                self.assertEqual(sha256_file.call_count, 2)
                self.assertEqual(snap, {"locked": "special", "kept": "special"})
        self.assertEqual(ws.snapshot(root), {"locked": _sha(b"l"), "kept": _sha(b"k")})

    def test_file_with_permissions_removed_is_special_and_the_rest_is_hashed(self):
        root = self.tmp()
        locked = _write(root, "src/locked.txt", b"l")
        _write(root, "src/kept.txt", b"k")
        self.restrict(locked, 0o000, locked, os.R_OK)
        snap = ws.snapshot(root)
        self.assertEqual(snap, {"src/locked.txt": "special", "src/kept.txt": _sha(b"k")})
        self.assertEqual(ws.check_editable(NO_CHANGES, snap, ["src"]), ["src/locked.txt"])

    def test_entry_in_a_directory_that_cannot_be_searched_is_special(self):
        root = self.tmp()
        _write(root, "d/f.txt", b"f")
        self.restrict(root / "d", 0o444, root / "d" / "f.txt", os.F_OK)
        self.assertEqual(ws.snapshot(root), {"d/f.txt": "special"})

    def test_missing_path_is_neither_non_regular_nor_oversize(self):
        missing = self.tmp() / "missing"
        self.assertIs(ws._nonregular(missing), False)
        self.assertIs(ws._oversize(missing), False)

    def test_path_that_cannot_be_inspected_is_neither_non_regular_nor_oversize(self):
        path = _sparse(self.tmp() / "f", ws.PATCH_MAX_BYTES + 1)
        with mock.patch.object(ws.os, "lstat", side_effect=PermissionError(13, "denied")):
            self.assertIs(ws._nonregular(path), False)
            self.assertIs(ws._oversize(path), False)
        self.assertIs(ws._nonregular(path), False)
        self.assertIs(ws._oversize(path), True)

    def test_vanished_files_surface_as_oserror_and_never_as_special_or_large(self):
        base, work = self.tmp(), self.tmp()
        _write(base, "old.txt", b"old")
        for label, changes in (("added", {"added": ["new.txt"], "modified": [], "deleted": []}),
                               ("deleted", {"added": [], "modified": [], "deleted": ["gone.txt"]}),
                               ("modified", {"added": [], "modified": ["old.txt"], "deleted": []})):
            with self.subTest(label):
                with self.assertRaises(FileNotFoundError):
                    ws.make_patch(base, work, changes)


class OversizeTests(ErrorPathCase):
    def test_the_limit_is_256_kib(self):
        self.assertEqual(ws.PATCH_MAX_BYTES, 256 * 1024)

    def test_added_file_over_the_limit_is_not_diffed(self):
        base, work = self.tmp(), self.tmp()
        _sparse(work / "big.bin", ws.PATCH_MAX_BYTES + 1)
        self.assertEqual(ws.make_patch(base, work, {"added": ["big.bin"], "modified": [], "deleted": []}),
                         "Large file big.bin not diffed\n")

    def test_modified_or_deleted_file_over_the_limit_on_either_side_is_not_diffed(self):
        base, work = self.tmp(), self.tmp()
        _sparse(base / "d_gone", ws.PATCH_MAX_BYTES + 1)
        _sparse(base / "m_base_big", ws.PATCH_MAX_BYTES + 1)
        _write(work, "m_base_big", b"small")
        _write(base, "m_work_big", b"small")
        _sparse(work / "m_work_big", ws.PATCH_MAX_BYTES + 1)
        changes = {"added": [], "modified": ["m_base_big", "m_work_big"], "deleted": ["d_gone"]}
        self.assertEqual(ws.make_patch(base, work, changes),
                         "Large file d_gone not diffed\nLarge file m_base_big not diffed\n"
                         "Large file m_work_big not diffed\n")

    def test_limit_is_exclusive_and_later_paths_are_still_diffed_in_order(self):
        self.forbid_reading_fifos()
        base, work = self.tmp(), self.tmp()
        _write(work, "a_big", b"123456789")
        _write(work, "b_edge", b"12345678")
        os.mkfifo(work / "c_pipe")
        _write(work, "d_small", b"abc\n")
        changes = {"added": ["d_small", "c_pipe", "b_edge", "a_big"], "modified": [], "deleted": []}
        with mock.patch.object(ws, "PATCH_MAX_BYTES", 8):
            patch = ws.make_patch(base, work, changes)
        self.assertEqual(patch, (
            "Large file a_big not diffed\n"
            "--- /dev/null\n+++ b/b_edge\n@@ -0,0 +1 @@\n+12345678\n\\ No newline at end of file\n"
            "Non-regular file c_pipe\n"
            "--- /dev/null\n+++ b/d_small\n@@ -0,0 +1 @@\n+abc\n"))


class IsEditableEntryTests(unittest.TestCase):
    def test_empty_and_slash_only_entries_are_ignored(self):
        for entries in ([""], ["/"], ["", "/"], []):
            with self.subTest(entries=entries):
                self.assertIs(ws.is_editable("a.txt", entries), False)
                self.assertIs(ws.is_editable("", entries), False)
                self.assertIs(ws.is_editable("/etc/passwd", entries), False)

    def test_an_ignored_entry_does_not_stop_the_search(self):
        self.assertIs(ws.is_editable("src/a.txt", ["", "/", "src/"]), True)
        self.assertIs(ws.is_editable("src", ["/", "src/"]), True)
        self.assertIs(ws.is_editable("other/a.txt", ["", "src/"]), False)


class ExtractWithoutPayloadTests(ErrorPathCase):
    """``tarfile`` never returns no payload for a regular member; this pins the defensive skip."""

    def test_member_without_a_payload_is_skipped_and_the_rest_is_extracted(self):
        tar_path = self.tmp() / "bundle.tar"
        with tarfile.open(tar_path, "w") as tar:
            for name, data in (("skipped.txt", b"s"), ("kept.txt", b"k")):
                info = tarfile.TarInfo(TOP + "/" + name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        real = tarfile.TarFile.extractfile

        def extractfile(tar, member):
            return None if member.name.endswith("skipped.txt") else real(tar, member)

        dest = self.tmp() / "dest"
        dest.mkdir()
        with mock.patch.object(tarfile.TarFile, "extractfile", extractfile):
            ws.safe_extract(tar_path, dest, TOP)
        self.assertEqual(sorted(os.listdir(dest)), ["kept.txt"])
        self.assertEqual((dest / "kept.txt").read_bytes(), b"k")


if __name__ == "__main__":
    unittest.main()
