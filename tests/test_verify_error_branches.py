"""Pins the malformed-record / bad-input rejection branches of bench.verify.

Every input is a synthetic value built in a temporary directory; no container,
network or model is used. Assertions compare exact return values, messages and
exception types.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bench.verify as verify

ROOT = Path(__file__).resolve().parents[1]


def package_xml(directory, name):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    directory.joinpath("package.xml").write_text(f"<package><name>{name}</name></package>")


def suite_xml(*cases):
    """cases: (classname, name, marker) with marker in '', 'failure', 'skip', 'error'."""
    body = ""
    for classname, name, marker in cases:
        inner = f"<{marker}/>" if marker else ""
        body += f'<testcase classname="{classname}" name="{name}">{inner}</testcase>'
    return f"<testsuite>{body}</testsuite>"


class TempDirCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="verify-branches-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def sub(self, name):
        path = self.tmp / name
        path.mkdir(parents=True, exist_ok=True)
        return path


class HashingAndSymlinkTests(TempDirCase):
    def test_sha256_tree_ignores_skipped_directories(self):
        base = self.sub("a")
        (base / "src").mkdir()
        (base / "src" / "f.txt").write_text("x")
        before = verify.sha256_tree(base)
        for skipped in ("build", "install", "log", ".git"):
            (base / skipped).mkdir()
            (base / skipped / "junk").write_text(skipped)
        self.assertEqual(verify.sha256_tree(base), before)
        (base / "src" / "g.txt").write_text("y")
        self.assertNotEqual(verify.sha256_tree(base), before)

    def test_sha256_tree_missing_root_is_none(self):
        self.assertIsNone(verify.sha256_tree(self.tmp / "absent"))

    def test_dirpath_has_symlink_detects_linked_component(self):
        root = self.sub("root")
        (root / "real").mkdir()
        os.symlink(root / "real", root / "link")
        self.assertTrue(verify._dirpath_has_symlink(str(root), str(root / "link")))
        self.assertTrue(verify._dirpath_has_symlink(str(root), str(root / "link" / "deeper")))
        self.assertFalse(verify._dirpath_has_symlink(str(root), str(root / "real")))
        self.assertFalse(verify._dirpath_has_symlink(str(root), str(root)))

    def test_list_workspace_symlinks_reports_links_and_does_not_descend(self):
        root = self.sub("root")
        (root / "real").mkdir()
        (root / "real" / "inner").write_text("x")
        os.symlink(root / "real", root / "dlink")
        os.symlink(root / "real" / "inner", root / "flink")
        self.assertEqual(verify.list_workspace_symlinks(root), ["dlink", "flink"])


class PackageDiscoveryTests(TempDirCase):
    def test_unparseable_or_nameless_package_xml_never_matches(self):
        src = self.sub("ws") / "src"
        package_xml(src / "good", "good_pkg")
        (src / "broken").mkdir()
        (src / "broken" / "package.xml").write_text("<package><name>")
        (src / "nameless").mkdir()
        (src / "nameless" / "package.xml").write_text("<package/>")
        (src / "empty").mkdir()
        (src / "empty" / "package.xml").write_text("<package><name></name></package>")
        ws = src.parent
        self.assertEqual(verify.find_package_dirs(ws, "good_pkg"), [src / "good"])
        self.assertIsNone(verify._read_name(src / "broken" / "package.xml"))
        self.assertIsNone(verify._read_name(src / "nameless" / "package.xml"))
        self.assertIsNone(verify._read_name(src / "empty" / "package.xml"))
        self.assertIsNone(verify._read_name(src / "absent" / "package.xml"))
        self.assertEqual(verify._read_name(src / "good" / "package.xml"), "good_pkg")


class PrepareWorkspaceTests(TempDirCase):
    def make(self, *names):
        ws = self.sub("ws")
        for name in names:
            package_xml(ws / "src" / name, "dup_pkg")
        (self.sub("grader") / "t.cpp").write_text("// x")
        return ws, self.tmp / "grader"

    def test_ambiguous_package_with_tests_lists_both_dirs_sorted(self):
        ws, grader = self.make("one", "two")
        with self.assertRaises(verify.InfraError) as caught:
            verify.prepare_workspace(ws, "dup_pkg", grader)
        message = str(caught.exception)
        self.assertTrue(message.startswith("package name is ambiguous; "))
        first, second = message[len("package name is ambiguous; "):].split(", ")
        self.assertTrue(first.endswith("/src/one") and second.endswith("/src/two"))

    def test_unknown_package_with_tests_is_infra_error(self):
        ws, grader = self.make("one")
        with self.assertRaises(verify.InfraError) as caught:
            verify.prepare_workspace(ws, "other_pkg", grader)
        self.assertEqual(str(caught.exception), "no package named other_pkg found under src/")

    def test_tests_dir_missing_is_usage_error(self):
        ws, _ = self.make("one")
        with self.assertRaises(verify.UsageError) as caught:
            verify.prepare_workspace(ws, "dup_pkg", self.tmp / "nope")
        self.assertEqual(str(caught.exception), "--tests directory does not exist: " + str(self.tmp / "nope"))

    def test_entry_resolving_outside_test_dir_is_usage_error(self):
        # Defence in depth: not reachable with a real filesystem (symlinks are refused first),
        # so the resolution step is forced to point outside the package test dir.
        ws, grader = self.make("one")
        outside = str(self.sub("outside") / "t.cpp")
        with mock.patch.object(verify.os.path, "realpath", side_effect=lambda p: outside if p.endswith("t.cpp") else p):
            with self.assertRaises(verify.UsageError) as caught:
                verify.prepare_workspace(ws, "dup_pkg", grader)
        self.assertEqual(str(caught.exception), "--tests entry escapes the test dir: " + str(grader / "t.cpp"))


class DockerHelperTests(unittest.TestCase):
    def test_kill_container_without_name_flag_does_nothing(self):
        with mock.patch.object(verify.subprocess, "run") as run:
            self.assertIsNone(verify._kill_container(["docker", "run", "img"]))
        run.assert_not_called()

    def test_kill_container_with_missing_or_empty_name_does_nothing(self):
        for argv in (["docker", "run", "--name"], ["docker", "run", "--name", ""]):
            with self.subTest(argv=argv), mock.patch.object(verify.subprocess, "run") as run:
                self.assertIsNone(verify._kill_container(argv))
            run.assert_not_called()

    def test_kill_container_targets_named_container(self):
        with mock.patch.object(verify.subprocess, "run") as run:
            verify._kill_container(["docker", "run", "--name", "c1", "img"])
        self.assertEqual(run.call_args.args[0], ["docker", "kill", "c1"])

    def test_kill_container_swallows_docker_errors(self):
        for error in (FileNotFoundError("docker"), subprocess.SubprocessError("boom")):
            with self.subTest(error=type(error).__name__), \
                    mock.patch.object(verify.subprocess, "run", side_effect=error):
                self.assertIsNone(verify._kill_container(["docker", "run", "--name", "c1"]))

    def test_run_in_docker_returns_completed_process(self):
        sentinel = object()
        with mock.patch.object(verify.subprocess, "run", return_value=sentinel) as run:
            self.assertIs(verify.run_in_docker(["docker", "x"], 5), sentinel)
        run.assert_called_once_with(["docker", "x"], timeout=5, capture_output=True)

    def test_run_in_docker_missing_docker_is_infra_error(self):
        with mock.patch.object(verify.subprocess, "run", side_effect=FileNotFoundError()):
            with self.assertRaises(verify.InfraError) as caught:
                verify.run_in_docker(["docker", "x"], 5)
        self.assertEqual(str(caught.exception), "docker executable not found on host")

    def test_run_in_docker_timeout_propagates(self):
        error = subprocess.TimeoutExpired(["docker"], 5)
        with mock.patch.object(verify.subprocess, "run", side_effect=error):
            with self.assertRaises(subprocess.TimeoutExpired):
                verify.run_in_docker(["docker", "x"], 5)


class CollectTestsTests(TempDirCase):
    def write(self, rel, text):
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_skip_error_and_pass_are_classified(self):
        self.write("r.xml", suite_xml(("S", "a", ""), ("S", "b", "skip"), ("S", "c", "error"), ("S", "d", "failure")))
        self.assertEqual(
            verify.collect_tests(self.tmp),
            [dict(suite="S", name="a", status="pass"), dict(suite="S", name="b", status="skip"),
             dict(suite="S", name="c", status="fail"), dict(suite="S", name="d", status="fail")],
        )

    def test_non_result_hidden_and_ctest_files_are_ignored(self):
        bad = "<testsuite><testcase"  # would raise InfraError if it were parsed
        self.write("notes.txt", bad)
        self.write(".hidden.xml", bad)
        self.write("CTestTestfile.xml", bad)
        self.write("CTestTestfile.cmake.xml", bad)
        self.write("good.xml", suite_xml(("S", "a", "")))
        self.assertEqual(verify.collect_tests(self.tmp), [dict(suite="S", name="a", status="pass")])
        self.assertFalse(verify._looks_like_result_xml(".x.xml"))
        self.assertFalse(verify._looks_like_result_xml("CTestTestfile.xml"))
        self.assertTrue(verify._looks_like_result_xml("a.gtest.xml"))
        self.assertFalse(verify._looks_like_result_xml("a.txt"))

    def test_unparseable_result_names_the_relative_path(self):
        self.write("sub/bad.xml", "<testsuite><testcase")
        with self.assertRaises(verify.InfraError) as caught:
            verify.collect_tests(self.tmp)
        self.assertEqual(str(caught.exception), "result XML could not be parsed: sub/bad.xml")

    def test_unrelated_root_element_is_skipped_but_testsuites_is_read(self):
        self.write("a.xml", "<report><testcase classname='X' name='y'/></report>")
        self.write("b.xml", "<testsuites>" + suite_xml(("S", "a", "")) + "</testsuites>")
        self.assertEqual(verify.collect_tests(self.tmp), [dict(suite="S", name="a", status="pass")])

    def test_duplicate_suite_name_pairs_are_reported_once_first_wins(self):
        # one file only: os.walk order across files is filesystem dependent, order within a file is not
        self.write("a.xml", suite_xml(("S", "a", ""), ("S", "a", "failure"), ("S", "a", "failure")))
        self.assertEqual(verify.collect_tests(self.tmp), [dict(suite="S", name="a", status="pass")])

    def test_missing_attributes_become_empty_strings(self):
        self.write("a.xml", "<testsuite><testcase/></testsuite>")
        self.assertEqual(verify.collect_tests(self.tmp), [dict(suite="", name="", status="pass")])

    def test_missing_root_returns_empty_list(self):
        self.assertEqual(verify.collect_tests(self.tmp / "absent"), [])

    def test_symlinked_file_is_skipped_not_parsed(self):
        results = self.sub("results")
        outside = self.sub("outside") / "evil.xml"
        outside.write_text("<testsuite><testcase")  # would raise InfraError if followed
        os.symlink(outside, results / "link.xml")
        (results / "ok.xml").write_text(suite_xml(("S", "a", "")))
        self.assertEqual(verify.collect_tests(results), [dict(suite="S", name="a", status="pass")])

    def test_present_suites_includes_full_and_last_component_and_skips_empty(self):
        tests = [dict(suite="pkg.Suite", name="a", status="pass"), dict(suite="", name="b", status="pass")]
        self.assertEqual(verify._present_suites(tests), {"pkg.Suite", "Suite", ""})


class GraderExtractionTests(TempDirCase):
    def test_none_or_missing_dir_yields_no_pairs(self):
        self.assertEqual(verify.extract_expected_grader_tests(None), [])
        self.assertEqual(verify.extract_expected_grader_tests(self.tmp / "absent"), [])

    def test_pairs_are_deduplicated_and_non_source_files_ignored(self):
        (self.tmp / "a.cpp").write_text("TEST(S, one) {}\nTEST_F(S, two) {}\nTEST(S, one) {}\n")
        (self.tmp / "b.txt").write_text("TEST(Ignored, x)")
        self.assertEqual(sorted(verify.extract_expected_grader_tests(self.tmp)), [("S", "one"), ("S", "two")])

    def test_symlinked_source_is_not_read(self):
        outside = self.sub("outside") / "o.cpp"
        outside.write_text("TEST(Linked, x) {}")
        grader = self.sub("grader")
        os.symlink(outside, grader / "l.cpp")
        (grader / "real.cpp").write_text("TEST(Real, y) {}")
        self.assertEqual(verify.extract_expected_grader_tests(grader), [("Real", "y")])

    def test_unreadable_source_is_infra_error(self):
        grader = self.sub("grader")
        (grader / "a.cpp").write_text("TEST(S, one) {}")
        with mock.patch.object(Path, "read_text", side_effect=OSError("denied")):
            with self.assertRaises(verify.InfraError):
                verify.extract_expected_grader_tests(grader)


class MissingGraderTestsTests(unittest.TestCase):
    def test_same_name_in_other_suite_does_not_satisfy_pair(self):
        tests = [dict(suite="Other", name="a", status="pass")]
        self.assertEqual(verify.expected_grader_tests_missing(tests, [("S", "a")]), ["S.a"])

    def test_dotted_classname_last_component_satisfies_pair(self):
        tests = [dict(suite="pkg.S", name="a", status="pass")]
        self.assertEqual(verify.expected_grader_tests_missing(tests, [("S", "a")]), [])

    def test_repeated_pair_reported_once_and_capped_at_five(self):
        self.assertEqual(verify.expected_grader_tests_missing([], [("S", "a"), ("S", "a")]), ["S.a"])
        pairs = [("S", f"t{i}") for i in range(8)]
        self.assertEqual(verify.expected_grader_tests_missing([], pairs), [f"S.t{i}" for i in range(5)])


class EvaluateTests(unittest.TestCase):
    def test_nonzero_exit_with_passing_tests_is_test_phase_task_fail(self):
        tests = [dict(suite="S", name="a", status="pass")]
        self.assertEqual(verify.evaluate(1, tests, ""),
                         dict(status="task_fail", phase="test", note="container exited with test output present"))

    def test_only_skipped_tests_is_task_fail(self):
        tests = [dict(suite="S", name="a", status="skip")]
        self.assertEqual(verify.evaluate(0, tests, ""),
                         dict(status="task_fail", phase="test", note="tests ran but none passed"))

    def test_failing_test_beats_nonzero_exit(self):
        tests = [dict(suite="S", name="a", status="fail"), dict(suite="S", name="b", status="pass")]
        self.assertEqual(verify.evaluate(1, tests, ""),
                         dict(status="task_fail", phase="test", note="1 test(s) failed"))

    def test_clean_run_passes(self):
        tests = [dict(suite="S", name="a", status="pass")]
        self.assertEqual(verify.evaluate(0, tests, ""),
                         dict(status="pass", phase="test", note="build ok and all tests passed"))


class ModuleEntryTests(TempDirCase):
    def run_module(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", "bench.verify", *args], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)

    def test_module_guard_exits_2_with_usage_when_args_missing(self):
        result = self.run_module()
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertIn("usage:", result.stderr)
        self.assertIn("--image", result.stderr)

    def test_module_guard_propagates_infra_exit_code_and_writes_record(self):
        out = self.tmp / "result.json"
        result = self.run_module("--image", "img@sha256:" + "a" * 64, "--workspace", str(self.tmp / "absent"),
                                 "--package", "p", "--out", str(out))
        self.assertEqual((result.returncode, result.stdout), (3, ""))
        record = json.loads(out.read_text())
        self.assertEqual((record["status"], record["phase"]), ("infra_error", "infra"))
        self.assertEqual(record["note"], "workspace path does not exist: " + str(self.tmp / "absent"))


if __name__ == "__main__":
    unittest.main()
