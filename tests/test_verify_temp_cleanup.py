"""The verifier leaves no temporary workspace copy behind, on any way out.

TMPDIR points at a directory owned by the test, so whatever is left there came
from the verifier. The container is replaced; Docker is never needed.
"""
import contextlib
import io
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bench import verify

DONE = subprocess.CompletedProcess([], 0, b"", b"")


class TempCopyCleanupTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.base = Path(holder.name)
        self.tmpdir = self.base / "tmpdir"
        self.tmpdir.mkdir()
        self.ws = self.base / "ws"
        (self.ws / "src/pkg").mkdir(parents=True)
        (self.ws / "src/pkg/package.xml").write_text("<package><name>pkg</name></package>\n")
        self.grader = self.base / "grader"
        self.grader.mkdir()
        (self.grader / "test_grader.cpp").write_text("// grader\n")
        env = mock.patch.dict(os.environ, {"TMPDIR": str(self.tmpdir)})
        env.start()
        self.addCleanup(env.stop)
        cached = mock.patch.object(tempfile, "tempdir", None)   # read TMPDIR again
        cached.start()
        self.addCleanup(cached.stop)

    def left(self):
        return sorted(path.relative_to(self.tmpdir).as_posix() for path in self.tmpdir.rglob("*"))

    def verify(self, docker=DONE, tests=None):
        """Run the CLI entry point and return (exit code, recorded status)."""
        out = self.base / "verify.json"
        raises_or_runs = isinstance(docker, BaseException) or callable(docker)
        effect = {"side_effect": docker} if raises_or_runs else {"return_value": docker}
        with mock.patch.object(verify, "run_in_docker", **effect), \
                mock.patch.object(verify, "_kill_container"), \
                contextlib.redirect_stderr(io.StringIO()):
            code = verify.main([
                "--image", "image", "--workspace", str(self.ws), "--package", "pkg",
                "--tests", str(tests or self.grader), "--out", str(out)])
        return code, json.loads(out.read_text())["status"]

    def lock(self, directory, mode=0o500):
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "data").write_text("x")
        os.chmod(directory, mode)
        self.addCleanup(os.chmod, directory, 0o700)

    def leaves_tree(self, names, mode):
        """A container that nests ``names`` in the copy, through fds so any length works."""
        def container(argv, timeout):
            mount = next(arg for arg in argv if arg.startswith("type=bind,source="))
            fd = os.open(mount[len("type=bind,source="):mount.rindex(",target=")], os.O_RDONLY)
            for name in names:
                os.mkdir(name, dir_fd=fd)
                child = os.open(name, os.O_RDONLY, dir_fd=fd)
                os.close(fd)
                fd = child
            os.close(os.open("data", os.O_CREAT | os.O_WRONLY, 0o600, dir_fd=fd))
            os.fchmod(fd, mode)
            os.close(fd)
            return DONE
        return container

    def test_a_finished_run_leaves_nothing(self):
        self.assertEqual(self.verify(), (1, "task_fail"))
        self.assertEqual(self.left(), [])

    def test_a_timed_out_run_leaves_nothing(self):
        self.assertEqual(self.verify(subprocess.TimeoutExpired("docker", 1)), (3, "infra_error"))
        self.assertEqual(self.left(), [])

    def test_a_missing_docker_leaves_nothing(self):
        self.assertEqual(self.verify(verify.InfraError("no docker")), (3, "infra_error"))
        self.assertEqual(self.left(), [])

    def test_an_unexpected_error_from_the_container_step_leaves_nothing(self):
        with self.assertRaises(OSError):
            self.verify(OSError("boom"))
        self.assertEqual(self.left(), [])

    def test_a_rejected_symlink_leaves_nothing(self):
        os.symlink("src", self.ws / "link")
        self.assertEqual(self.verify(), (1, "invalid_submission"))
        self.assertEqual(self.left(), [])

    def test_a_blocked_grader_path_leaves_nothing(self):
        (self.ws / "src/pkg/test").write_text("x")
        self.assertEqual(self.verify(), (1, "invalid_submission"))
        self.assertEqual(self.left(), [])

    def test_a_missing_tests_directory_leaves_nothing(self):
        self.assertEqual(self.verify(tests=self.base / "nope"), (2, "infra_error"))
        self.assertEqual(self.left(), [])

    def test_a_missing_package_leaves_nothing(self):
        (self.ws / "src/pkg/package.xml").unlink()
        self.assertEqual(self.verify(), (3, "infra_error"))
        self.assertEqual(self.left(), [])

    def test_an_unreadable_grader_xml_leaves_nothing(self):
        (self.grader / "broken.xml").write_text("<a")
        self.assertEqual(self.verify(), (3, "infra_error"))
        self.assertEqual(self.left(), [])

    def test_a_copy_that_fails_part_way_leaves_nothing(self):
        os.mkfifo(self.ws / "pipe")
        with self.assertRaises(shutil.Error):
            self.verify()
        self.assertEqual(self.left(), [])

    def test_an_interrupted_copy_leaves_nothing(self):
        def copytree(source, target, **kwargs):
            os.makedirs(os.path.join(str(target), "src"))
            raise KeyboardInterrupt

        with mock.patch.object(verify.shutil, "copytree", side_effect=copytree):
            with self.assertRaises(KeyboardInterrupt):
                self.verify()
        self.assertEqual(self.left(), [])

    def test_read_only_directories_in_the_submission_do_not_keep_the_copy(self):
        self.lock(self.ws / "src/pkg/outer/inner")
        self.lock(self.ws / "src/pkg/outer")
        self.assertEqual(self.verify(), (1, "task_fail"))
        self.assertEqual(self.left(), [])

    def test_a_read_only_workspace_root_does_not_keep_the_copy(self):
        os.chmod(self.ws, 0o500)
        self.addCleanup(os.chmod, self.ws, 0o700)
        self.assertEqual(self.verify(), (1, "task_fail"))
        self.assertEqual(self.left(), [])

    def test_cleanup_does_not_follow_a_submitted_symlink(self):
        """Removing a locked copy restores owner access, but only inside the copy."""
        outside = self.base / "outside"
        self.lock(outside / "sub")
        self.lock(outside)
        # Inside a read-only directory the link survives the first removal pass.
        (self.ws / "src/pkg/locked").mkdir()
        os.symlink(outside, self.ws / "src/pkg/locked/link")
        self.lock(self.ws / "src/pkg/locked")
        self.assertEqual(self.verify(), (1, "invalid_submission"))
        self.assertEqual(self.left(), [])
        self.assertEqual(stat.S_IMODE(outside.stat().st_mode), 0o500)
        self.assertEqual(stat.S_IMODE((outside / "sub").stat().st_mode), 0o500)
        self.assertEqual((outside / "data").read_text(), "x")

    def test_a_locked_directory_past_the_path_limit_does_not_keep_the_copy(self):
        self.assertEqual(self.verify(self.leaves_tree(["n" * 200] * 25, 0o500)), (1, "task_fail"))
        self.assertEqual(self.left(), [])

    def test_a_tree_deeper_than_the_recursion_limit_does_not_keep_the_copy(self):
        self.assertEqual(self.verify(self.leaves_tree(["d"] * 1100, 0o700)), (1, "task_fail"))
        self.assertEqual(self.left(), [])

    def test_only_a_bench_ws_directory_is_ever_removed(self):
        keep = self.base / "not-ours"
        (keep / "workspace").mkdir(parents=True)
        verify._remove_copy(keep)
        self.assertTrue((keep / "workspace").is_dir())

    def test_a_copy_that_cannot_be_removed_is_reported_and_keeps_the_outcome(self):
        stderr = io.StringIO()
        with mock.patch.object(verify.os, "rmdir", side_effect=PermissionError("injected")):
            self.assertEqual(self.verify(), (1, "task_fail"))
            home = Path(tempfile.mkdtemp(prefix="bench-ws-"))
            with contextlib.redirect_stderr(stderr):
                verify._remove_copy(home)
        self.assertIn("left behind: " + str(home), stderr.getvalue())

    def test_other_copies_in_tmpdir_are_left_alone(self):
        other = self.tmpdir / "bench-ws-someone-else"
        (other / "workspace").mkdir(parents=True)
        self.assertEqual(self.verify(), (1, "task_fail"))
        (self.ws / "src/pkg/test").write_text("x")
        self.assertEqual(self.verify(), (1, "invalid_submission"))
        self.assertEqual(self.left(), ["bench-ws-someone-else", "bench-ws-someone-else/workspace"])


if __name__ == "__main__":
    unittest.main()
