"""Pins that ``bench.workspace.make_patch`` ends a line at LF and nowhere else.

``str.splitlines`` also breaks at CR, VT, FF, FS, GS, RS, NEL, U+2028 and
U+2029, which made the patch record show a missing final newline and blank
lines that the files do not have. Like diff(1), the patch keeps all of those
inside the line. Every input is synthetic text in a temporary directory.
"""
import tempfile
import unittest
from pathlib import Path

import bench.workspace as ws

NO_EOL = "\\ No newline at end of file\n"
FORM_FEED = "\x0c"
OTHER_SEPARATORS = ("\x0b", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")

MODIFIED = "--- a/f\n+++ b/f\n"
ADDED = "--- /dev/null\n+++ b/f\n"
DELETED = "--- a/f\n+++ /dev/null\n"


class PatchCase(unittest.TestCase):
    def patch(self, old, new):
        """Patch for file ``f`` going from ``old`` to ``new``; None means absent."""
        with tempfile.TemporaryDirectory() as tmp:
            base, work = Path(tmp, "base"), Path(tmp, "work")
            for root, text in ((base, old), (work, new)):
                root.mkdir()
                if text is not None:
                    Path(root, "f").write_bytes(text.encode("utf-8"))
            kind = "added" if old is None else "deleted" if new is None else "modified"
            changes = {"added": [], "modified": [], "deleted": []}
            changes[kind] = ["f"]
            return ws.make_patch(base, work, changes)


class SeparatorStaysInLineTests(PatchCase):
    def assert_in_line(self, sep):
        old = "int a;%s\nint b;\n" % sep
        new = "int a;%s\nint c;\n" % sep
        with self.subTest("modified, context line"):
            self.assertEqual(self.patch(old, new), MODIFIED + (
                "@@ -1,2 +1,2 @@\n int a;%s\n-int b;\n+int c;\n" % sep))
        with self.subTest("added"):
            self.assertEqual(self.patch(None, old), ADDED + (
                "@@ -0,0 +1,2 @@\n+int a;%s\n+int b;\n" % sep))
        with self.subTest("deleted"):
            self.assertEqual(self.patch(old, None), DELETED + (
                "@@ -1,2 +0,0 @@\n-int a;%s\n-int b;\n" % sep))
        with self.subTest("modified, only the old side has it"):
            self.assertEqual(self.patch("a%sb\n" % sep, "ab\n"), MODIFIED + (
                "@@ -1 +1 @@\n-a%sb\n+ab\n" % sep))
        with self.subTest("modified, only the new side has it"):
            self.assertEqual(self.patch("ab\n", "a%sb\n" % sep), MODIFIED + (
                "@@ -1 +1 @@\n-ab\n+a%sb\n" % sep))

    def test_ac01_form_feed_stays_in_the_line(self):
        self.assert_in_line(FORM_FEED)

    def test_ac02_other_separators_stay_in_the_line(self):
        for sep in OTHER_SEPARATORS:
            with self.subTest(sep=repr(sep)):
                self.assert_in_line(sep)

    def test_lone_cr_is_part_of_the_line_as_in_diff1(self):
        self.assert_in_line("\r")

    def test_lone_cr_stays_in_the_line_of_added_and_deleted_files(self):
        # assert_in_line puts an LF right after ``sep``, which makes a CR a CRLF.
        self.assertEqual(self.patch(None, "a\rb\n"), ADDED + "@@ -0,0 +1 @@\n+a\rb\n")
        self.assertEqual(self.patch("a\rb\n", None), DELETED + "@@ -1 +0,0 @@\n-a\rb\n")

    def test_separator_at_end_of_file_without_lf_is_marked_once(self):
        for sep in (FORM_FEED, "\r") + OTHER_SEPARATORS:
            with self.subTest(sep=repr(sep)):
                self.assertEqual(self.patch(None, "x" + sep), ADDED + (
                    "@@ -0,0 +1 @@\n+x%s\n" % sep) + NO_EOL)


class CrlfAndFinalNewlineTests(PatchCase):
    """AC-03: behaviour that must not change."""

    def test_crlf_lines_stay_whole_and_unmarked(self):
        self.assertEqual(self.patch("a\r\nb\r\n", "a\r\nc\r\n"), MODIFIED + (
            "@@ -1,2 +1,2 @@\n a\r\n-b\r\n+c\r\n"))

    def test_crlf_file_without_final_newline_marks_only_the_last_line(self):
        self.assertEqual(self.patch("a\r\nb", "a\r\nc"), MODIFIED + (
            "@@ -1,2 +1,2 @@\n a\r\n-b\n" + NO_EOL + "+c\n" + NO_EOL))

    def test_only_the_side_without_final_newline_is_marked(self):
        with self.subTest("new side"):
            self.assertEqual(self.patch("a\nb\n", "a\nb"), MODIFIED + (
                "@@ -1,2 +1,2 @@\n a\n-b\n+b\n" + NO_EOL))
        with self.subTest("old side"):
            self.assertEqual(self.patch("a\nb", "a\nb\n"), MODIFIED + (
                "@@ -1,2 +1,2 @@\n a\n-b\n" + NO_EOL + "+b\n"))


class UnchangedShapeTests(PatchCase):
    """AC-04: empty, add-only and delete-only patches are byte for byte as before."""

    def test_empty_files(self):
        self.assertEqual(self.patch(None, ""), "")
        self.assertEqual(self.patch("", None), "")
        self.assertEqual(self.patch("", "a\n"), MODIFIED + "@@ -0,0 +1 @@\n+a\n")
        self.assertEqual(self.patch("a\n", ""), MODIFIED + "@@ -1 +0,0 @@\n-a\n")

    def test_add_only(self):
        self.assertEqual(self.patch(None, "a\n\nb\n"), ADDED + "@@ -0,0 +1,3 @@\n+a\n+\n+b\n")
        self.assertEqual(self.patch(None, "\n"), ADDED + "@@ -0,0 +1 @@\n+\n")

    def test_delete_only(self):
        self.assertEqual(self.patch("a\n\nb\n", None), DELETED + "@@ -1,3 +0,0 @@\n-a\n-\n-b\n")


if __name__ == "__main__":
    unittest.main()
