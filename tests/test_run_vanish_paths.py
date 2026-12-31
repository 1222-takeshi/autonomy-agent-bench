"""Candidate file operations must not drop their run from the record."""
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

import bench.report as report
import bench.workspace as workspace
from test_run import RunnerCase, make_tar

AGENT = r'''
import os, sys
mode = sys.argv[1]
open("src/pkg/src/a.cpp", "a").write("// FIXED\n")
if mode == "file_to_dir":
    os.remove("src/pkg/test/test_a.cpp")
    os.mkdir("src/pkg/test/test_a.cpp")
    open("src/pkg/test/test_a.cpp/case.cpp", "w").write("x\n")
elif mode == "dir_to_file":
    os.remove("src/pkg/test/test_a.cpp")
    os.rmdir("src/pkg/test")
    open("src/pkg/test", "w").write("x\n")
elif mode == "unreadable_new":
    open("src/pkg/src/locked.cpp", "w").write("x\n")
    os.chmod("src/pkg/src/locked.cpp", 0)
elif mode == "unreadable_modified":
    os.chmod("src/pkg/src/a.cpp", 0)
elif mode == "unsearchable_dir":
    os.mkdir("src/pkg/src/d")
    open("src/pkg/src/d/b.cpp", "w").write("x\n")
    os.chmod("src/pkg/src/d", 0o600)
elif mode == "locked_dir":
    os.chmod("src/pkg/test", 0)
elif mode == "locked_new_dir":
    os.mkdir("src/pkg/src/d")
    open("src/pkg/src/d/b.cpp", "w").write("x\n")
    os.chmod("src/pkg/src/d", 0)
elif mode in ("deep", "deep_empty"):
    os.chdir("src/pkg/src")
    for _ in range(1100):
        os.mkdir("d")
        os.chdir("d")
    if mode == "deep":
        open("b.cpp", "w").write("x\n")
elif mode in ("long_path", "long_dir"):
    os.chdir("src/pkg/src")
    name = "n" * 200
    length = len(os.getcwd())
    while length + 201 < 4096:
        os.mkdir(name)
        os.chdir(name)
        length += 201
    if mode == "long_path":
        open("f" * 200, "w").write("x\n")
    else:
        os.mkdir("e" * 200)
        os.chdir("e" * 200)
        open("g", "w").write("x\n")
'''


def _remove_chain(top):
    """Remove the ``d/d/.../d`` chain; ``shutil.rmtree`` recurses once per level."""
    chain = [top]
    while os.path.isdir(os.path.join(chain[-1], "d")):
        chain.append(os.path.join(chain[-1], "d"))
    if os.path.lexists(os.path.join(chain[-1], "b.cpp")):
        os.remove(os.path.join(chain[-1], "b.cpp"))
    for path in reversed(chain[1:]):
        os.rmdir(path)


@unittest.skipUnless(sys.platform == "linux", "needs POSIX permissions and PATH_MAX")
class VanishingRunTests(RunnerCase):
    def setUp(self):
        super().setUp()
        (self.scripts / "agent.py").write_text(AGENT, encoding="utf-8")

    def run_mode(self, mode):
        code = self.cli(mode, run_id=mode)
        record = self.record()
        return code, record

    def assert_graded_pass(self, mode, added, deleted):
        code, record = self.run_mode(mode)
        self.assertEqual((code, record["status"], record["graded"], record["violations"]),
                         (0, "pass", True, []))
        self.assertEqual((record["changes"]["added"], record["changes"]["deleted"]), ([added], [deleted]))
        self.assertEqual((self.run_dir / "grading" / added).read_text(), "x\n")

    def assert_recorded_violation(self, mode, violation):
        code, record = self.run_mode(mode)
        self.assertEqual((code, record["status"], record["status_reason"], record["graded"]),
                         (1, "invalid_submission", "edit_outside_editable_paths", False))
        self.assertIn(violation, record["violations"])
        self.assertFalse(self.verify_called())
        self.assertEqual([run["complete"] for run in report.load_runs(self.runs)], [True])
        return (self.run_dir / "changes.patch").read_text(encoding="utf-8")

    def test_file_replaced_by_directory_is_graded(self):
        self.assert_graded_pass("file_to_dir", "src/pkg/test/test_a.cpp/case.cpp", "src/pkg/test/test_a.cpp")

    def test_directory_replaced_by_file_is_graded(self):
        # The fake verifier only shows the runner's part. ``bench.verify`` cannot add grader
        # tests when ``test`` itself is a file, which this case does not cover.
        self.assert_graded_pass("dir_to_file", "src/pkg/test", "src/pkg/test/test_a.cpp")

    def skip_if_root(self):
        if os.geteuid() == 0:
            self.skipTest("root ignores file permissions")

    def test_unreadable_new_file_is_recorded(self):
        self.skip_if_root()
        patch = self.assert_recorded_violation("unreadable_new", "src/pkg/src/locked.cpp")
        self.assertIn("Unreadable file src/pkg/src/locked.cpp not diffed\n", patch)

    def test_unreadable_modified_file_is_recorded(self):
        self.skip_if_root()
        patch = self.assert_recorded_violation("unreadable_modified", "src/pkg/src/a.cpp")
        self.assertIn("Unreadable file src/pkg/src/a.cpp not diffed\n", patch)

    def test_unsearchable_directory_is_recorded(self):
        self.skip_if_root()
        locked = self.runs / "ALG-001" / "unsearchable_dir" / "workspace" / "src" / "pkg" / "src" / "d"
        self.addCleanup(lambda: locked.is_dir() and locked.chmod(0o755))
        self.assert_recorded_violation("unsearchable_dir", "src/pkg/src/d/b.cpp")

    def deep_case(self, mode):
        top = self.runs / "ALG-001" / mode / "workspace" / "src" / "pkg" / "src"
        self.addCleanup(_remove_chain, str(top))
        self.cli(mode, run_id=mode)
        record = self.record()
        cut = "src/pkg/src" + "/d" * (workspace.MAX_DIR_DEPTH - 2)
        self.assertEqual((record["status"], record["violations"]), ("invalid_submission", [cut]))
        self.assertEqual([run["complete"] for run in report.load_runs(self.runs)], [True])
        self.assertIn("Non-regular file %s\n" % cut,
                      (self.run_dir / "changes.patch").read_text(encoding="utf-8"))

    def test_deep_directories_are_recorded(self):
        self.deep_case("deep")

    def test_deep_empty_directories_are_recorded(self):
        self.deep_case("deep_empty")

    def long_case(self, mode, leaf):
        code, record = self.run_mode(mode)
        self.assertEqual((code, record["status"], record["status_reason"]),
                         (1, "invalid_submission", "edit_outside_editable_paths"))
        self.assertEqual(len(record["violations"]), 1)
        self.assertTrue(record["violations"][0].startswith("src/pkg/src/nnn"))
        self.assertTrue(record["violations"][0].endswith("/" + leaf))
        self.assertEqual([run["complete"] for run in report.load_runs(self.runs)], [True])

    def test_too_long_file_path_is_recorded(self):
        self.long_case("long_path", "f" * 200)

    def test_too_long_directory_path_keeps_the_run(self):
        # The runner cannot list such a directory, so its files are not in ``changes``.
        code, record = self.run_mode("long_dir")
        self.assertEqual([run["complete"] for run in report.load_runs(self.runs)], [True])
        self.assertEqual((code, record["status"], record["violations"], record["changes"]["added"]),
                         (0, "pass", [], []))
        (flag,) = record["review_flags"]
        self.assertEqual(flag["rule"], "unlisted_dir")
        self.assertTrue(flag["path"].startswith("src/pkg/src/nnn"))
        self.assertTrue(flag["path"].endswith("/" + "e" * 200))
        self.assertIn("Unlisted directory %s not diffed\n" % flag["path"],
                      (self.run_dir / "changes.patch").read_text(encoding="utf-8"))

    def locked_case(self, mode, relative):
        self.skip_if_root()
        locked = self.runs / "ALG-001" / mode / "workspace" / relative
        self.addCleanup(lambda: locked.is_dir() and locked.chmod(0o755))
        code, record = self.run_mode(mode)
        # Recording only: the verdict and ``changes`` stay as they were.
        self.assertEqual((code, record["status"], record["graded"], record["violations"]),
                         (0, "pass", True, []))
        self.assertIn({"rule": "unlisted_dir", "path": relative}, record["review_flags"])
        patch = (self.run_dir / "changes.patch").read_text(encoding="utf-8")
        self.assertIn("Unlisted directory %s not diffed\n" % relative, patch)
        return record, patch

    def test_unlistable_directory_is_not_shown_as_a_deletion(self):
        record, patch = self.locked_case("locked_dir", "src/pkg/test")
        self.assertEqual(record["changes"]["deleted"], ["src/pkg/test/test_a.cpp"])
        self.assertIn("Unlisted file src/pkg/test/test_a.cpp not diffed\n", patch)
        self.assertNotIn("--- a/src/pkg/test/test_a.cpp", patch)
        self.assertFalse((self.run_dir / "grading" / "src/pkg/test/test_a.cpp").exists())

    def test_unlistable_new_directory_is_recorded(self):
        record, _patch = self.locked_case("locked_new_dir", "src/pkg/src/d")
        self.assertEqual(record["changes"]["added"], [])


class UnlistedDirectoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base, self.work = Path(temporary.name) / "base", Path(temporary.name) / "work"
        for root in (self.base, self.work):
            (root / "src").mkdir(parents=True)
            (root / "src" / "a").write_bytes(b"one\n")

    @unittest.skipUnless(sys.platform == "linux", "needs POSIX permissions")
    def test_unlistable_root_marks_every_deletion(self):
        if os.geteuid() == 0:
            self.skipTest("root ignores file permissions")
        before = workspace.snapshot(self.base)
        self.addCleanup(self.work.chmod, 0o755)
        self.work.chmod(0)
        unlisted = []
        changes = workspace.diff_snapshots(before, workspace.snapshot(self.work, unlisted))
        self.assertEqual((unlisted, changes["deleted"]), (["."], ["src/a"]))
        self.assertEqual(workspace.make_patch(self.base, self.work, changes, unlisted),
                         "Unlisted directory . not diffed\nUnlisted file src/a not diffed\n")

    def test_directory_that_is_gone_is_a_real_deletion(self):
        before = workspace.snapshot(self.base)
        (self.work / "src" / "a").unlink()
        (self.work / "src").rmdir()
        for root in (self.work / "src", self.work / "src" / "a-missing"):  # ENOENT
            unlisted = []
            self.assertEqual((workspace.snapshot(root, unlisted), unlisted), ({}, []))
        (self.work / "file").write_bytes(b"x")
        unlisted = []  # ENOTDIR: the directory was replaced by a file
        self.assertEqual((workspace.snapshot(self.work / "file", unlisted), unlisted), ({}, []))
        self.assertEqual(workspace.diff_snapshots(before, {})["deleted"], ["src/a"])

    def test_unlisted_directories_are_written_in_sorted_order(self):
        changes = {"added": [], "modified": [], "deleted": []}
        self.assertEqual(workspace.make_patch(self.base, self.work, changes, ["b", "a"]),
                         "Unlisted directory a not diffed\nUnlisted directory b not diffed\n")
        self.assertEqual([flag["path"] for flag in workspace.review_flags(self.base, self.work, changes, ["b", "a"])],
                         ["a", "b"])

    def test_deletion_outside_an_unlisted_directory_keeps_its_diff(self):
        # ``src/a`` only shares a name prefix with the unlisted ``src/a-dir`` and ``s``.
        (self.work / "src" / "a").unlink()
        changes = workspace.diff_snapshots(workspace.snapshot(self.base), workspace.snapshot(self.work))
        self.assertIn("--- a/src/a\n", workspace.make_patch(self.base, self.work, changes, ["s", "src/a-dir"]))


class DepthLimitTests(RunnerCase):
    def test_limit_is_the_number_of_directory_levels(self):
        root = self.tmp / "tree"
        limit = workspace.MAX_DIR_DEPTH
        deepest = root.joinpath(*["d"] * limit)
        deepest.mkdir(parents=True)
        (deepest / "in").write_bytes(b"x")
        self.assertEqual(list(workspace.snapshot(root)), ["d/" * limit + "in"])
        (deepest / "over").mkdir()
        self.assertEqual(workspace.snapshot(root)["d/" * limit + "over"], "special")

    def test_bundle_deeper_than_the_limit_is_refused(self):
        # Without this, deleting the unentered directory makes the runner read it as a file.
        deep = "src/pkg/src/" + "d/" * workspace.MAX_DIR_DEPTH
        make_tar(self.bundle, {"TASK.md": "fix bug\n", deep + "b.cpp": "int b() { return 0; }\n"})
        self.write_catalog()
        (self.scripts / "agent.py").write_text("import shutil\nshutil.rmtree('src/pkg/src')\n", encoding="utf-8")
        self.assertEqual(self.cli("remove", run_id="remove"), 2)
        self.assertFalse(self.run_dir.exists())
        self.assertIn("bundle is deeper than", self.err)


class OrdinaryCandidateTests(RunnerCase):
    """Snapshot values, patch text and the grading tree for ordinary edits stay as they were."""

    def test_snapshot_patch_and_applied_tree_are_unchanged(self):
        base, work, dest = self.tmp / "base", self.tmp / "work", self.tmp / "dest"
        for root in (base, dest):
            (root / "src" / "old").mkdir(parents=True)
            (root / "src" / "m.txt").write_bytes(b"one\n")
            (root / "src" / "old" / "gone.txt").write_bytes(b"bye\n")
        (work / "src" / "new" / "deep").mkdir(parents=True)
        (work / "src" / "m.txt").write_bytes(b"two\n")
        (work / "src" / "new" / "deep" / "run.sh").write_bytes(b"#!/bin/sh\n")
        (work / "src" / "new" / "deep" / "run.sh").chmod(0o755)

        def digest(data):
            return hashlib.sha256(data).hexdigest()

        before, after = workspace.snapshot(base), workspace.snapshot(work)
        self.assertEqual(before, {"src/m.txt": digest(b"one\n"), "src/old/gone.txt": digest(b"bye\n")})
        self.assertEqual(after, {"src/m.txt": digest(b"two\n"), "src/new/deep/run.sh": digest(b"#!/bin/sh\n")})
        changes = workspace.diff_snapshots(before, after)
        self.assertEqual(workspace.make_patch(base, work, changes), (
            "--- a/src/m.txt\n+++ b/src/m.txt\n@@ -1 +1 @@\n-one\n+two\n"
            "--- /dev/null\n+++ b/src/new/deep/run.sh\n@@ -0,0 +1 @@\n+#!/bin/sh\n"
            "--- a/src/old/gone.txt\n+++ /dev/null\n@@ -1 +0,0 @@\n-bye\n"))
        workspace.apply_changes(work, changes, dest)
        self.assertEqual(workspace.snapshot(dest), after)
        self.assertTrue((dest / "src" / "old").is_dir())
        self.assertEqual((dest / "src" / "new" / "deep" / "run.sh").stat().st_mode & 0o777, 0o755)


if __name__ == "__main__":
    unittest.main()
