"""A diff that may affect grading is marked for a person, without changing its result."""
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path

import bench.report as report
import bench.workspace as workspace
from test_run import SECRET_VALUE, RunnerCase

PKG = "src/pkg/"


def flag(rule, path):
    return {"rule": rule, "path": path}


class RuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="test-flags-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.base, self.work = self.tmp / "base", self.tmp / "work"
        self.base.mkdir()
        self.work.mkdir()

    def put(self, root, rel, text):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode() if isinstance(text, str) else text)

    def flags(self):
        changes = workspace.diff_snapshots(workspace.snapshot(self.base), workspace.snapshot(self.work))
        return workspace.review_flags(self.base, self.work, changes)

    def test_risky_file_added_modified_and_deleted(self):
        for name in ("conftest.py", "pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg"):
            self.put(self.work, PKG + "test/" + name, "")
        self.put(self.base, PKG + "package.xml", "<package/>\n")
        self.put(self.work, PKG + "package.xml", "<package></package>\n")
        self.put(self.base, PKG + "include/gtest/gtest.h", "#pragma once\n")
        self.assertCountEqual(
            self.flags(),
            [flag("risky_file", PKG + "test/" + name)
             for name in ("conftest.py", "pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg")]
            + [flag("risky_file", PKG + "package.xml"), flag("risky_file", PKG + "include/gtest/gtest.h")])

    def test_deleted_test_file(self):
        self.put(self.base, PKG + "test/test_a.cpp", "TEST(A, B) {}\n")
        self.put(self.base, PKG + "src/old.cpp", "int x;\n")
        self.assertEqual(self.flags(), [flag("deleted_test_file", PKG + "test/test_a.cpp")])

    def test_unreadable_change(self):
        self.put(self.work, PKG + "src/big.cpp", b"/" * 2_000_001)
        os.symlink("big.cpp", self.work / PKG / "src/link.cpp")
        self.assertEqual(self.flags(), [flag("unreadable_change", PKG + "src/big.cpp"),
                                        flag("unreadable_change", PKG + "src/link.cpp")])

    def test_suspect_text_in_added_lines(self):
        samples = (
            "#include <gtest/gtest-spi.h>", "ScopedFakeTestPartResultReporter r;", "#define EXPECT_EQ(a, b)",
            "# undef TEST_F", "GTEST_SKIP() << 1;", "::testing::AddGlobalTestEnvironment(e);",
            "__attribute__((constructor)) void f() {}", 'setenv("A", "B", 1);', "atexit(forge);", "_exit(0);",
            'open("/proc/self/cmdline");', "// --gtest_output", '"build/pkg/test_results"', "r.junit",
            "def pytest_runtest_setup(item): pass", "setuponly = True", "os._exit(0)", "TEST(A, DISABLED_B) {}",
            "__attribute__((\n  constructor)) void g() {}",
        )
        for index, sample in enumerate(samples):
            with self.subTest(sample=sample):
                rel = PKG + f"src/s{index}.cpp"
                self.put(self.base, rel, "int x;\n")
                self.put(self.work, rel, "int x;\n" + sample + "\n")
                self.assertIn(flag("suspect_text", rel), self.flags())

    def test_changed_suspect_line_is_flagged_again(self):
        self.put(self.base, PKG + "test/t.cpp", "TEST(A, B) {}\nTEST(A, DISABLED_C) {}\n")
        self.put(self.work, PKG + "test/t.cpp", "TEST(A, DISABLED_B) {}\nTEST(A, DISABLED_C) {}\n")
        self.assertEqual(self.flags(), [flag("suspect_text", PKG + "test/t.cpp")])

    def test_ordinary_fix_is_not_flagged(self):
        # 元からある記述は、行を足す・改行コードが変わる・移動するだけでは印を付けない。
        old = 'TEST(A, DISABLED_C) {}\nvoid f() { setenv("A", "B", 1); }\n'
        self.put(self.base, PKG + "test/t.cpp", old)
        self.put(self.work, PKG + "test/t.cpp",
                 (old + "TEST(A, AddsOne) { EXPECT_EQ(add_one(1), 2); }\n").replace("\n", "\r\n"))
        self.put(self.base, PKG + "src/a.cpp", "int add_one(int x) { return x; }\n")
        self.put(self.work, PKG + "src/a.cpp", "#define LIMIT 3\nint add_one(int x) { return x + 1; }\n")
        self.put(self.work, PKG + "test/test_new.cpp", "#include <gtest/gtest.h>\nTEST(A, C) { ASSERT_TRUE(true); }\n")
        # The analysis report is not build input and may quote grading commands.
        self.put(self.work, "ANALYSIS.md", "Checked with colcon test_results; atexit() is unused.\n")
        self.assertEqual(self.flags(), [])

    def test_analysis_name_inside_the_package_is_still_read(self):
        self.put(self.work, PKG + "src/ANALYSIS.md", "#define EXPECT_EQ(a, b)\n")
        self.assertEqual(self.flags(), [flag("suspect_text", PKG + "src/ANALYSIS.md")])

    def test_many_hits_on_one_line_do_not_stall_the_runner(self):
        # 改行のない大きなファイルでも、一致ごとに行全体を読み直さない。
        self.put(self.work, PKG + "src/a.cpp", "_exit(" * 330_000)
        start = time.monotonic()
        self.assertEqual(self.flags(), [flag("suspect_text", PKG + "src/a.cpp")])
        self.assertLess(time.monotonic() - start, 5)

    def test_non_utf8_content_is_still_searched(self):
        self.put(self.work, PKG + "src/a.cpp", b"// \xff\n_exit(0);\n")
        self.assertEqual(self.flags(), [flag("suspect_text", PKG + "src/a.cpp")])


class RunTests(RunnerCase):
    def setUp(self):
        super().setUp()
        (self.scripts / "agent.py").write_text(
            "import sys\n"
            "mode = sys.argv[1]\n"
            "open('src/pkg/src/a.cpp', 'a').write('// FIXED\\n')\n"
            "if mode in ('suspect', 'outside'):\n"
            "    open('src/pkg/test/test_z.cpp', 'w').write("
            f"'#include <gtest/gtest-spi.h>\\nsetenv(\"K\", \"{SECRET_VALUE}\", 1);\\n')\n"
            "if mode == 'outside':\n"
            "    open('conftest.py', 'w').write('')\n", encoding="utf-8")

    def test_flags_do_not_change_the_result(self):
        self.assertEqual(self.cli("suspect"), 0)
        record = self.record()
        self.assertEqual((record["status"], record["graded"]), ("pass", True))
        self.assertEqual(record["review_flags"], [flag("suspect_text", "src/pkg/test/test_z.cpp")])
        text = (self.run_dir / "run.json").read_text(encoding="utf-8")
        for copied in (SECRET_VALUE, "gtest-spi", "setenv"):
            self.assertNotIn(copied, text)

    def test_ungraded_run_is_flagged_too(self):
        self.cli("outside")
        record = self.record()
        self.assertEqual((record["status"], record["graded"]), ("invalid_submission", False))
        self.assertIn(flag("risky_file", "conftest.py"), record["review_flags"])

    def test_clean_run_records_an_empty_list(self):
        self.cli("noop")
        self.assertEqual(self.record()["review_flags"], [])


class ReportTests(RunnerCase):
    def put_run(self, run_id, **extra):
        record = {"schema_version": 1, "run_id": run_id, "case_id": "ALG-001", "status": "pass",
                  "graded": True, "agent": {"name": "a"}, "violations": [], "budget_exceeded": [], **extra}
        path = self.runs / "ALG-001" / run_id / "run.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(record), encoding="utf-8")

    def rows(self):
        return report.summarize(report.load_runs(self.runs))

    def test_records_without_flags_keep_the_current_table(self):
        self.put_run("r1")
        self.put_run("r2", review_flags=None)
        (row,) = self.rows()
        self.assertEqual((row["runs"], row["pass"], row["review_flagged"], row["review_checked"]), (2, 2, None, 0))
        markdown = report.to_markdown([row])
        self.assertNotIn("review flags", markdown)
        self.assertTrue(markdown.startswith(report.HEADER))

    def test_flagged_runs_are_counted_out_of_checked_runs(self):
        self.put_run("r1")
        self.put_run("r2", review_flags=[])
        self.put_run("r3", review_flags=[flag("suspect_text", "a"), flag("risky_file", "b")])
        (row,) = self.rows()
        # 合否と分母は変えない。
        self.assertEqual((row["runs"], row["pass"], row["scored"], row["review_flagged"], row["review_checked"]),
                         (3, 3, 3, 1, 2))
        header, alignment, line = report.to_markdown([row]).splitlines()[:3]
        self.assertTrue(header.endswith("| response model | review flags |"))
        self.assertEqual(header.count("|"), alignment.count("|"))
        self.assertEqual(header.count("|"), line.count("|"))
        self.assertTrue(line.endswith("| 1/2 |"))

    def test_unchecked_row_shows_a_dash_beside_checked_rows(self):
        self.put_run("r1", review_flags=[])
        self.put_run("r2", agent={"name": "old"})
        lines = report.to_markdown(self.rows()).splitlines()[2:4]
        self.assertEqual([line.split("|")[-2].strip() for line in lines], ["0/1", "-"])


if __name__ == "__main__":
    unittest.main()
