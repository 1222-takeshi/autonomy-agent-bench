"""A candidate's non-UTF-8 file name must not drop its run from the record."""
import hashlib
import sys
import unittest

import bench.report as report
import bench.workspace as workspace
from test_run import RunnerCase

# b"\xff" is never valid UTF-8; Python shows it as the lone surrogate U+DCFF.
AGENT = r'''
import os, sys
mode = sys.argv[1]
open("src/pkg/src/a.cpp", "a").write("// FIXED\n")
if mode == "editable":
    open(b"src/pkg/src/bad-\xff.cpp", "w").write("x\n")
elif mode == "outside":
    open(b"bad-\xff.txt", "w").write("x\n")
elif mode == "directory":
    os.mkdir(b"src/pkg/src/bad-\xff")
    open(b"src/pkg/src/bad-\xff/b.cpp", "w").write("x\n")
elif mode == "symlink":
    os.symlink("a.cpp", b"src/pkg/src/bad-\xff.cpp")
elif mode == "japanese":
    open("src/pkg/src/日本語.cpp".encode(), "wb").write(b"x\n")
'''


@unittest.skipUnless(sys.platform == "linux", "needs a filesystem that accepts any bytes in a name")
class NonUtf8NameRunTests(RunnerCase):
    def setUp(self):
        super().setUp()
        (self.scripts / "agent.py").write_text(AGENT, encoding="utf-8")

    def test_non_utf8_name_is_recorded_as_an_edit_violation(self):
        cases = {
            "editable": "src/pkg/src/bad-\udcff.cpp",
            "outside": "bad-\udcff.txt",
            "directory": "src/pkg/src/bad-\udcff/b.cpp",
            "symlink": "src/pkg/src/bad-\udcff.cpp",
        }
        for mode, name in cases.items():
            with self.subTest(mode=mode):
                code = self.cli(mode, run_id=mode)
                record = self.record()
                self.assertEqual((code, record["status"], record["status_reason"], record["graded"]),
                                 (1, "invalid_submission", "edit_outside_editable_paths", False))
                self.assertEqual(record["violations"], [name])
                self.assertIn(name, record["changes"]["added"])
                self.assertFalse(self.verify_called())
                patch = (self.run_dir / "changes.patch").read_text(encoding="utf-8")
                self.assertIn(name.replace("\udcff", "\\udcff"), patch)
                self.assertIn("+// FIXED\n", patch)
        # Every attempt stays in the denominator.
        self.assertEqual([run["complete"] for run in report.load_runs(self.runs)], [True] * len(cases))

    def test_non_ascii_utf8_name_is_still_editable(self):
        code = self.cli("japanese")
        record = self.record()
        self.assertEqual((code, record["status"], record["violations"]), (0, "pass", []))
        self.assertIn("+++ b/src/pkg/src/日本語.cpp\n",
                      (self.run_dir / "changes.patch").read_text(encoding="utf-8"))


class NonUtf8NameWorkspaceTests(unittest.TestCase):
    def test_only_changed_non_utf8_paths_are_violations(self):
        # A name the bundle shipped and the candidate left alone is not its edit.
        after = {"src/shipped-\udcff": "1", "src/new-\udcff": "2"}
        changes = {"added": ["src/new-\udcff"], "modified": [], "deleted": ["src/gone-\udcff"]}
        self.assertEqual(workspace.check_editable(changes, after, ["src"]),
                         ["src/gone-\udcff", "src/new-\udcff"])


class NormalNameRegressionTests(RunnerCase):
    """Snapshot values and patch text for ordinary names stay as they were."""

    def test_snapshot_and_patch_are_unchanged(self):
        base, work = self.tmp / "base", self.tmp / "work"
        base.mkdir()
        (work / "src").mkdir(parents=True)
        (work / "src" / "a b.txt").write_bytes(b"one\n")
        (work / "src" / "日本語.txt").write_bytes("二\n".encode())
        snapshot = workspace.snapshot(work)
        self.assertEqual(snapshot, {
            "src/a b.txt": hashlib.sha256(b"one\n").hexdigest(),
            "src/日本語.txt": hashlib.sha256("二\n".encode()).hexdigest(),
        })
        changes = workspace.diff_snapshots({}, snapshot)
        self.assertEqual(workspace.check_editable(changes, snapshot, ["src"]), [])
        self.assertEqual(
            workspace.make_patch(base, work, changes),
            "--- /dev/null\n+++ b/src/a b.txt\n@@ -0,0 +1 @@\n+one\n"
            "--- /dev/null\n+++ b/src/日本語.txt\n@@ -0,0 +1 @@\n+二\n")


if __name__ == "__main__":
    unittest.main()
