"""A candidate that blocks the path of a grader file is scored, not dropped as infra_error.

The runner drives the real ``bench.verify``; only the container is replaced, so
Docker is never needed.
"""
import json
import sys
import unittest
from pathlib import Path

import bench.report as report
from test_run import RunnerCase, make_tar

ROOT = Path(__file__).resolve().parents[1]

AGENT = r'''
import os, shutil, sys
mode = sys.argv[1]
if mode != "unfixed":
    open("src/pkg/src/a.cpp", "a").write("// FIXED\n")


def put(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write("x\n")


if mode == "test_is_file":
    shutil.rmtree("src/pkg/test")
    put("src/pkg/test")
elif mode == "test_is_symlink":
    shutil.rmtree("src/pkg/test")
    os.symlink("src", "src/pkg/test")
elif mode == "package_is_file":
    shutil.rmtree("src/pkg")
    put("src/pkg")
elif mode == "subdir_is_file":
    put("src/pkg/test/data")
elif mode == "grader_file_is_dir":
    put("src/pkg/test/test_hidden_grader.cpp/x")
elif mode == "grader_file_is_nested_dir":
    put("src/pkg/test/test_hidden_grader.cpp/test_hidden_grader.cpp/x")
'''

# argv[1] picks a host fault to inject; the rest is the verifier's own command line.
VERIFY = r'''
import errno, os, pathlib, subprocess, sys
sys.path.insert(0, sys.argv.pop(1))
import bench.verify as verify

fault = sys.argv.pop(1)
# The runner discards stderr; keep it so a test can tell why the verifier died.
os.dup2(os.open(__file__ + ".stderr", os.O_WRONLY | os.O_CREAT | os.O_TRUNC), 2)


def container(argv, timeout):
    mount = next(a for a in argv if a.startswith("type=bind,source="))
    copy = pathlib.Path(mount[len("type=bind,source="):mount.rindex(",target=")])
    fixed = "FIXED" in (copy / "src/pkg/src/a.cpp").read_text()
    results = copy / "build/pkg/test_results/pkg"
    results.mkdir(parents=True)
    (results / "r.xml").write_text(
        '<testsuite><testcase classname="HiddenSuite" name="Works">%s</testcase></testsuite>'
        % ("" if fixed else "<failure/>"))
    return subprocess.CompletedProcess(argv, 0 if fixed else 1, b"", b"")


verify.run_in_docker = container

if fault == "mkdir_denied":
    real_mkdir = pathlib.Path.mkdir

    def mkdir(self, *args, **kwargs):
        if self.name == "test":
            raise PermissionError(errno.EACCES, "injected", str(self))
        return real_mkdir(self, *args, **kwargs)

    pathlib.Path.mkdir = mkdir
elif fault == "copy_no_space":
    def copy2(*args, **kwargs):
        raise OSError(errno.ENOSPC, "injected")

    verify.shutil.copy2 = copy2  # copytree keeps its own reference to the real copy2

sys.exit(verify.main())
'''


@unittest.skipUnless(sys.platform == "linux", "needs POSIX symlinks")
class GraderPathTests(RunnerCase):
    fault = "none"

    def setUp(self):
        super().setUp()
        (self.scripts / "agent.py").write_text(AGENT, encoding="utf-8")
        (self.scripts / "real_verify.py").write_text(VERIFY, encoding="utf-8")
        make_tar(self.bundle, {
            "TASK.md": "fix the bug\n",
            "src/pkg/package.xml": "<package><name>pkg</name></package>\n",
            "src/pkg/src/a.cpp": "int a() { return 0; }\n",
            "src/pkg/test/test_a.cpp": "// test\n",
        })
        self.write_catalog()
        (self.grader / "test_hidden_grader.cpp").write_text("TEST(HiddenSuite, Works) {}\n")
        (self.grader / "data").mkdir()
        (self.grader / "data" / "fixture.txt").write_text("grader data\n")

    def verify_cmd(self):
        return json.dumps([sys.executable, str(self.scripts / "real_verify.py"), str(ROOT), self.fault])

    def run_mode(self, mode):
        code = self.cli(mode, run_id=mode)
        return code, self.record()

    def row(self):
        (row,) = report.summarize(report.load_runs(self.runs))
        return row

    def assert_invalid_submission(self, mode, blocked):
        code, record = self.run_mode(mode)
        self.assertEqual((code, record["status"], record["status_reason"], record["graded"]),
                         (1, "invalid_submission", "graded", True), record["verify_note"])
        self.assertEqual((record["violations"], record["verify"]["phase"], record["verify"]["note"]),
                         ([], "build", "grader test path is blocked in the workspace: " + blocked))
        self.assertEqual((self.row()["invalid_submission"], self.row()["infra_error"]), (1, 0))

    def test_test_directory_replaced_by_a_file(self):
        self.assert_invalid_submission("test_is_file", "src/pkg/test")

    def test_file_where_a_grader_subdirectory_goes(self):
        self.assert_invalid_submission("subdir_is_file", "src/pkg/test/data")

    def test_directory_where_a_grader_file_goes(self):
        self.assert_invalid_submission("grader_file_is_dir", "src/pkg/test/test_hidden_grader.cpp")

    def test_nested_directory_where_a_grader_file_goes(self):
        self.assert_invalid_submission("grader_file_is_nested_dir", "src/pkg/test/test_hidden_grader.cpp")

    def test_symlink_and_file_above_test_are_already_rejected_by_the_runner(self):
        for mode, violation in (("test_is_symlink", "src/pkg/test"), ("package_is_file", "src/pkg")):
            with self.subTest(mode=mode):
                code, record = self.run_mode(mode)
                self.assertEqual((code, record["status"], record["status_reason"], record["graded"]),
                                 (1, "invalid_submission", "edit_outside_editable_paths", False))
                self.assertIn(violation, record["violations"])

    def test_ordinary_candidates_keep_their_verdicts(self):
        for mode, expected in (("fixed", (0, "pass")), ("unfixed", (1, "task_fail"))):
            with self.subTest(mode=mode):
                code, record = self.run_mode(mode)
                self.assertEqual((code, record["status"]), expected, record["verify_note"])

    def test_host_faults_stay_infra_error(self):
        for fault in ("mkdir_denied", "copy_no_space"):
            with self.subTest(fault=fault):
                self.fault = fault
                code = self.cli("fixed", run_id=fault)
                record = self.record()
                self.assertEqual((code, record["status"], record["status_reason"]),
                                 (3, "infra_error", "verify_record_invalid"))
                self.assertIn("injected", (self.scripts / "real_verify.py.stderr").read_text())


if __name__ == "__main__":
    unittest.main()
