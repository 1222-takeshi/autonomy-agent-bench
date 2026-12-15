"""Pins which directories bench.verify.sha256_tree leaves out of a digest.

``bench.workspace`` ignores ``build``/``install``/``log`` only at the workspace
root and ``.git`` at any depth, and tells the agent so. The digest must use the
same scope: ``bench.run`` compares the grader-test digest before and after a run
to detect tampering, so a nested ``log/`` or ``build/`` directory that the digest
skips would be both copied into grading and invisible to that check.

Every tree is a synthetic temporary directory; no container, network or model is
used.
"""
import os
import tempfile
import unittest
from pathlib import Path

import bench.verify as verify
import bench.workspace as workspace

# Directories that are ignored only when they sit directly under the tree root.
ROOT_ONLY_NAMES = ("build", "install", "log")

# Files under a nested directory whose name is a root-only ignored name.
NESTED_WORKSPACE_FILES = (
    "src/pkg/log/x.txt",
    "src/pkg/build/x.txt",
    "src/pkg/install/x.txt",
    "src/install/x.txt",
    "src/log/x.txt",
    "src/a/b/c/log/deep.txt",
)
NESTED_GRADER_FILES = (
    "test/log/case.cpp",
    "test/build/case.cpp",
    "test/install/case.cpp",
    "cases/log/expected.xml",
)


class TreeCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="digest-scope-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / "tree"
        self.root.mkdir()
        self.put("src/pkg/main.cpp", "int main() { return 0; }\n")

    def put(self, rel, text, root=None):
        path = (root or self.root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def digest(self):
        return verify.sha256_tree(self.root)

    def assertEdit(self, rel, changes):
        """Edit ``rel`` twice and require the digest to move (or stay put)."""
        self.put(rel, "v1\n")
        first = self.digest()
        self.put(rel, "v2\n")
        second = self.digest()
        if changes:
            self.assertNotEqual(first, second, rel + " is invisible to the digest")
        else:
            self.assertEqual(first, second, rel + " must not affect the digest")


class NestedIgnoredNamesAreHashedTests(TreeCase):
    def test_edit_below_nested_workspace_directory_changes_digest(self):
        for rel in NESTED_WORKSPACE_FILES:
            with self.subTest(rel=rel):
                self.assertEdit(rel, changes=True)

    def test_edit_below_nested_grader_directory_changes_digest(self):
        for rel in NESTED_GRADER_FILES:
            with self.subTest(rel=rel):
                self.assertEdit(rel, changes=True)

    def test_adding_a_file_below_a_nested_directory_changes_digest(self):
        for rel in NESTED_WORKSPACE_FILES + NESTED_GRADER_FILES:
            with self.subTest(rel=rel):
                before = self.digest()
                self.put(rel, "new\n")
                self.assertNotEqual(self.digest(), before)

    def test_grader_tamper_below_nested_log_is_detected_like_run_does(self):
        # Same before/after comparison as bench.run uses for grader_tests_sha256.
        self.put("test/log/case.cpp", "TEST(a, b) {}\n")
        recorded = self.digest()
        self.put("test/log/case.cpp", "TEST(a, b) { /* edited */ }\n")
        self.assertNotEqual(self.digest(), recorded)

    def test_deleting_a_nested_file_changes_digest(self):
        path = self.put("src/pkg/log/x.txt", "v1\n")
        before = self.digest()
        path.unlink()
        self.assertNotEqual(self.digest(), before)


class RootLevelNamesAndGitStayIgnoredTests(TreeCase):
    def test_edit_below_root_level_ignored_directory_keeps_digest(self):
        for name in ROOT_ONLY_NAMES:
            with self.subTest(name=name):
                self.assertEdit(name + "/x.txt", changes=False)

    def test_deep_files_below_root_level_ignored_directory_keep_digest(self):
        for name in ROOT_ONLY_NAMES:
            with self.subTest(name=name):
                self.assertEdit(name + "/pkg/log/build/deep.txt", changes=False)

    def test_adding_root_level_ignored_directories_keeps_digest(self):
        before = self.digest()
        for name in ROOT_ONLY_NAMES:
            self.put(name + "/x.txt", name)
        self.assertEqual(self.digest(), before)

    def test_tree_with_only_ignored_content_matches_an_empty_tree(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        only_ignored = self.tmp / "only-ignored"
        for name in ROOT_ONLY_NAMES + (".git",):
            self.put(name + "/x.txt", name, root=only_ignored)
        self.assertEqual(verify.sha256_tree(only_ignored), verify.sha256_tree(empty))

    def test_dot_git_is_ignored_at_any_depth(self):
        for rel in (".git/HEAD", "src/.git/HEAD", "src/pkg/test/.git/objects/ab", "a/b/c/.git/x"):
            with self.subTest(rel=rel):
                self.assertEdit(rel, changes=False)

    def test_workspace_ignore_constants_are_pinned(self):
        self.assertEqual(set(ROOT_ONLY_NAMES), set(workspace.IGNORED_TOP))
        self.assertEqual({".git"}, set(workspace.IGNORED_ANY))


class LookalikeNamesAreHashedTests(TreeCase):
    def test_names_that_only_resemble_ignored_ones_are_hashed(self):
        for rel in (
            "logs/x.txt", "builds/x.txt", "installs/x.txt", "build.txt", "log.txt",
            "Log/x.txt", "BUILD/x.txt", ".github/x.yml", ".gitignore", ".gitkeep",
            "src/pkg/logs/x.txt", "src/builder/x.txt", "src/install_notes/x.txt",
            "src/pkg/.gitmodules",
        ):
            with self.subTest(rel=rel):
                self.assertEdit(rel, changes=True)


class SymlinkTests(TreeCase):
    def test_file_symlink_is_neither_hashed_nor_followed(self):
        outside = self.put("outside/real.txt", "v1\n", root=self.tmp)
        baseline = self.digest()
        os.symlink(outside, self.root / "src" / "pkg" / "link.txt")
        self.assertEqual(self.digest(), baseline)
        outside.write_text("v2\n")
        self.assertEqual(self.digest(), baseline)

    def test_file_symlink_inside_the_tree_is_not_hashed(self):
        real = self.put("src/pkg/notes.txt", "v1\n")
        before_link = self.digest()
        os.symlink(real, self.root / "src" / "pkg" / "link.txt")
        self.assertEqual(self.digest(), before_link)

    def test_directory_symlink_is_not_followed(self):
        # Relies on Path.rglob not descending into symlinked directories; this
        # guards against a walker that follows links replacing it.
        outside_dir = self.tmp / "outside-dir"
        self.put("x.txt", "v1\n", root=outside_dir)
        baseline = self.digest()
        os.symlink(outside_dir, self.root / "src" / "linked", target_is_directory=True)
        self.assertEqual(self.digest(), baseline)
        self.put("x.txt", "v2\n", root=outside_dir)
        self.put("new.txt", "new\n", root=outside_dir)
        self.assertEqual(self.digest(), baseline)

    def test_symlink_named_like_an_ignored_directory_is_not_followed(self):
        outside_dir = self.tmp / "outside-log"
        self.put("x.txt", "v1\n", root=outside_dir)
        baseline = self.digest()
        os.symlink(outside_dir, self.root / "src" / "log", target_is_directory=True)
        self.put("x.txt", "v2\n", root=outside_dir)
        self.assertEqual(self.digest(), baseline)


class MatchesWorkspaceSnapshotTests(TreeCase):
    """For ordinary files below directories, the digest moves exactly when
    ``workspace.snapshot`` records the file.

    Not covered on purpose: files named build/install/log directly under the
    root and files named ``.git`` at any depth (the digest still skips them, the
    snapshot records them), and symlinks (the digest never hashes them, the
    snapshot records them as ``symlink``).
    """

    LAYOUT = (
        "src/pkg/main.cpp", "src/pkg/test/case.cpp",
        "build/out.o", "install/share/x", "log/latest/x.log", "build/log/x", "log/build/x",
        ".git/HEAD", "src/.git/HEAD", "src/pkg/test/.git/objects/ab",
        "src/pkg/log/x.txt", "src/pkg/build/x.txt", "src/pkg/install/x.txt",
        "src/log/x.txt", "src/a/b/build/deep/x.txt", "test/log/case.cpp",
        "logs/x.txt", "src/builder/x.txt",
    )

    def test_digest_moves_exactly_for_files_in_the_snapshot(self):
        for rel in self.LAYOUT:
            self.put(rel, "v1\n")
        recorded = set(workspace.snapshot(self.root))
        self.assertIn("src/pkg/log/x.txt", recorded)
        self.assertNotIn("log/latest/x.log", recorded)
        for rel in self.LAYOUT:
            with self.subTest(rel=rel):
                before = self.digest()
                self.put(rel, "v2\n")
                self.assertEqual(self.digest() != before, rel in recorded)


if __name__ == "__main__":
    unittest.main()
