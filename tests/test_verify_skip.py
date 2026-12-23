"""A test that did not run its checks must not count as passed.

The XML shapes mirror what gtest 1.10 (attributes only), gtest 1.11+ and pytest
(a ``<skipped>`` child) write. Every input is synthetic: no container, network or
model is used.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bench.verify as verify

RAN = 'status="run" result="completed"'
# How each producer marks a testcase that did not run: (attributes, children).
NOT_RUN_SHAPES = {
    "gtest-1.10 runtime skip": ('status="run" result="skipped"', ""),
    "gtest-1.11 runtime skip": ('status="run" result="skipped"', '<skipped message="synthetic"/>'),
    "gtest disabled": ('status="notrun" result="suppressed"', ""),
    "result only (suppressed)": ('result="suppressed"', ""),
    "status only (no result attribute)": ('status="notrun"', ""),
    "pytest skip": ("", '<skipped type="pytest.skip" message="synthetic"/>'),
    "pytest xfail": ("", '<skipped type="pytest.xfail" message="synthetic"/>'),
}


def case(suite, name, attributes=RAN, children=""):
    return f'<testcase classname="{suite}" name="{name}" {attributes}>{children}</testcase>'


def skipped(suite, name):
    return case(suite, name, 'status="run" result="skipped"')


def disabled(suite, name):
    return case(suite, name, 'status="notrun" result="suppressed"')


# gtest 1.10 leaves no marker on a test it never started: it reads as completed,
# and only the start time gives it away (epoch 0, written in local time).
EPOCH_TIMESTAMPS = ("1970-01-01T00:00:00", "1970-01-01T09:00:00", "1969-12-31T16:00:00")


def never_started(suite, name, timestamp=EPOCH_TIMESTAMPS[0]):
    return case(suite, name, f'{RAN} time="0" timestamp="{timestamp}"')


def failed(suite, name):
    return case(suite, name, children='<failure message="synthetic"/>')


class NotRunClassificationTests(unittest.TestCase):
    def collect(self, *testcases):
        with tempfile.TemporaryDirectory(prefix="verify-skip-") as tmp:
            Path(tmp, "r.xml").write_text("<testsuite>" + "".join(testcases) + "</testsuite>")
            return verify.collect_tests(tmp)

    def test_every_not_run_shape_is_skip(self):
        for label, (attributes, children) in NOT_RUN_SHAPES.items():
            with self.subTest(label):
                self.assertEqual(self.collect(case("S", "t", attributes, children)),
                                 [dict(suite="S", name="t", status="skip")])

    def test_failure_and_error_beat_every_not_run_shape(self):
        for label, (attributes, children) in NOT_RUN_SHAPES.items():
            for marker in ("<failure/>", "<error/>"):
                with self.subTest(label=label, marker=marker):
                    records = self.collect(case("S", "t", attributes, children + marker))
                    self.assertEqual(records[0]["status"], "fail")

    def test_completed_testcase_is_pass(self):
        self.assertEqual(self.collect(case("S", "t"))[0]["status"], "pass")

    def test_completed_testcase_that_never_started_is_skip(self):
        for timestamp in EPOCH_TIMESTAMPS:
            with self.subTest(timestamp):
                self.assertEqual(self.collect(never_started("S", "t", timestamp))[0]["status"], "skip")

    def test_completed_testcase_with_a_real_start_time_is_pass(self):
        real = case("S", "t", RAN + ' time="0" timestamp="2026-12-22T20:40:56.000"')
        self.assertEqual(self.collect(real)[0]["status"], "pass")

    def test_duplicate_keeps_the_worst_status_in_either_order(self):
        ran, skip, fail = case("S", "t"), skipped("S", "t"), failed("S", "t")
        for first, second, status in ((ran, skip, "skip"), (ran, fail, "fail"), (skip, fail, "fail")):
            for order in ((first, second), (second, first)):
                with self.subTest(status=status, first=order[0]):
                    self.assertEqual(self.collect(*order), [dict(suite="S", name="t", status=status)])

    def test_skip_text_outside_the_markers_is_pass(self):
        noise = '<system-out>skipped</system-out><properties><property name="result" value="skipped"/></properties>'
        self.assertEqual(self.collect(case("S", "skipped", children=noise))[0]["status"], "pass")


class GraderSkipDecisionTests(unittest.TestCase):
    """``main()`` with the container replaced by one that only drops result XML."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="verify-skip-main-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        package = self.tmp / "ws" / "src" / "pkg"
        package.mkdir(parents=True)
        (package / "package.xml").write_text("<package><name>pkg</name></package>")

    def run_main(self, testcases, grader=(), require=(), exit_code=0):
        tests = self.tmp / "grader"
        tests.mkdir(exist_ok=True)
        (tests / "g.cpp").write_text("".join(f"TEST({suite}, {name}) {{}}\n" for suite, name in grader))

        def container(argv, timeout):
            mount = argv[argv.index("--mount") + 1]
            copy = Path(mount.split("source=")[1].split(",target=")[0])
            results = copy / "build" / "pkg" / "test_results"
            results.mkdir(parents=True)
            (results / "r.gtest.xml").write_text(
                "<testsuites><testsuite>" + "".join(testcases) + "</testsuite></testsuites>")
            return mock.Mock(returncode=exit_code, stdout=b"Finished <<< pkg", stderr=b"")

        out = self.tmp / "verify.json"
        argv = ["--image", "synthetic", "--workspace", str(self.tmp / "ws"), "--package", "pkg",
                "--tests", str(tests), "--out", str(out)]
        for suite in require:
            argv += ["--require-suite", suite]
        with mock.patch.object(verify, "run_in_docker", side_effect=container):
            code = verify.main(argv)
        return code, json.loads(out.read_text())

    def assert_decision(self, result, status, note):
        code, record = result
        self.assertEqual((code, record["status"], record["note"]),
                         (0 if status == "pass" else 1, status, note))

    def test_skipped_grader_test_beside_passing_tests_is_invalid(self):
        result = self.run_main([case("pkg.G", "ran"), skipped("pkg.G", "hidden")],
                               grader=[("G", "ran"), ("G", "hidden")])
        self.assert_decision(result, "invalid_submission", "grader tests were skipped: pkg.G.hidden")
        self.assertEqual(result[1]["phase"], "test")
        self.assertEqual(result[1]["counts"], {"total": 2, "pass": 1, "fail": 0, "skip": 1})

    def test_grader_test_that_never_started_is_invalid(self):
        result = self.run_main([never_started("pkg.G", "hidden")], grader=[("G", "hidden")])
        self.assert_decision(result, "invalid_submission", "grader tests were skipped: pkg.G.hidden")

    def test_skipped_grader_test_wins_over_another_failure(self):
        result = self.run_main([failed("pkg.G", "ran"), skipped("pkg.G", "hidden")],
                               grader=[("G", "ran"), ("G", "hidden")], exit_code=1)
        self.assert_decision(result, "invalid_submission", "grader tests were skipped: pkg.G.hidden")

    def test_skip_in_a_required_suite_is_invalid_without_a_declaration(self):
        result = self.run_main([case("pkg.R", "ran"), skipped("pkg.R", "hidden")], require=["R"])
        self.assert_decision(result, "invalid_submission", "grader tests were skipped: pkg.R.hidden")

    def test_required_suite_with_only_not_run_cases_did_not_run(self):
        result = self.run_main([case("pkg.S", "ran"), disabled("pkg.R", "DISABLED_x")], require=["R"])
        self.assert_decision(result, "invalid_submission", "required grader tests did not run: R")

    def test_skip_outside_the_grader_tests_does_not_block_a_pass(self):
        result = self.run_main([case("pkg.G", "ran"), skipped("pkg.Upstream", "env"),
                                disabled("pkg.Upstream", "DISABLED_benchmark")],
                               grader=[("G", "ran")])
        self.assert_decision(result, "pass", "build ok and all tests passed")
        self.assertEqual(result[1]["counts"], {"total": 3, "pass": 1, "fail": 0, "skip": 2})

    def test_grader_test_disabled_by_its_author_is_not_required_to_run(self):
        result = self.run_main(
            [case("pkg.G", "ran"), disabled("pkg.G", "DISABLED_later"), disabled("pkg.DISABLED_H", "t")],
            grader=[("G", "ran"), ("G", "DISABLED_later"), ("DISABLED_H", "t")])
        self.assert_decision(result, "pass", "build ok and all tests passed")

    def test_only_not_run_tests_is_not_a_pass(self):
        result = self.run_main([skipped("pkg.S", "a")])
        self.assert_decision(result, "task_fail", "tests ran but none passed")

    def test_absent_grader_test_is_reported_before_a_skipped_one(self):
        result = self.run_main([skipped("pkg.G", "hidden")], grader=[("G", "hidden"), ("G", "gone")])
        self.assert_decision(result, "invalid_submission", "grader tests did not run: G.gone")

    def test_record_names_the_grading_rules_version(self):
        self.assertEqual(self.run_main([case("pkg.S", "a")])[1]["grading_version"], 2)


if __name__ == "__main__":
    unittest.main()
