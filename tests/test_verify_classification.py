"""Pins how bench.verify classifies one gtest <testcase> that carries several markers.

Every input is a synthetic XML string written into a temporary directory; no
container, network or model is used. The classification must not depend on the
order of a testcase's child elements: a failure/error always wins over a skip,
and a skip only applies when nothing failed.
"""
import itertools
import tempfile
import unittest
from pathlib import Path

import bench.verify as verify

FAILURE = '<failure message="synthetic"/>'
ERROR = '<error message="synthetic"/>'
SKIP = "<skip/>"
SYSTEM_OUT = "<system-out>synthetic output</system-out>"


def xml_testcase(name, *children):
    return f'<testcase classname="S" name="{name}">{"".join(children)}</testcase>'


def suite_xml(*testcases):
    return "<testsuite>" + "".join(testcases) + "</testsuite>"


class CollectCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="verify-classification-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def collect(self, *testcases):
        (self.tmp / "r.xml").write_text(suite_xml(*testcases))
        return verify.collect_tests(self.tmp)

    def classify(self, *children):
        records = self.collect(xml_testcase("t", *children))
        self.assertEqual(len(records), 1)
        return records[0]["status"]


class MarkerPriorityTests(CollectCase):
    def test_failure_then_skip_is_fail(self):
        self.assertEqual(self.classify(FAILURE, SKIP), "fail")

    def test_skip_then_failure_is_fail(self):
        self.assertEqual(self.classify(SKIP, FAILURE), "fail")

    def test_error_and_skip_are_fail_in_both_orders(self):
        for children in ((ERROR, SKIP), (SKIP, ERROR)):
            with self.subTest(children=children):
                self.assertEqual(self.classify(*children), "fail")

    def test_failure_and_error_together_are_fail_in_both_orders(self):
        for children in ((FAILURE, ERROR), (ERROR, FAILURE)):
            with self.subTest(children=children):
                self.assertEqual(self.classify(*children), "fail")

    def test_every_ordering_of_all_three_markers_is_fail(self):
        for children in itertools.permutations((FAILURE, ERROR, SKIP)):
            with self.subTest(children=children):
                self.assertEqual(self.classify(*children), "fail")

    def test_failure_after_skip_and_unrelated_children_is_fail(self):
        self.assertEqual(self.classify(SKIP, SYSTEM_OUT, FAILURE), "fail")


class SingleMarkerRegressionTests(CollectCase):
    def test_no_marker_is_pass(self):
        self.assertEqual(self.classify(), "pass")

    def test_unrelated_children_only_are_pass(self):
        self.assertEqual(self.classify(SYSTEM_OUT, "<system-err>failure</system-err>"), "pass")

    def test_failure_alone_is_fail(self):
        self.assertEqual(self.classify(FAILURE), "fail")

    def test_error_alone_is_fail(self):
        self.assertEqual(self.classify(ERROR), "fail")

    def test_skip_alone_is_skip(self):
        self.assertEqual(self.classify(SKIP), "skip")

    def test_repeated_skip_is_still_skip(self):
        self.assertEqual(self.classify(SKIP, SKIP), "skip")


class NestedMarkerCharacterizationTests(CollectCase):
    """Pins that markers are searched in every descendant of the testcase.

    gtest writes its markers as direct children, so this is incidental to
    ``testcase.iter()``; it is fixed here so that narrowing the search to direct
    children is a deliberate change rather than a silent one.
    """

    def test_characterization_nested_failure_is_fail(self):
        self.assertEqual(self.classify("<properties>" + FAILURE + "</properties>"), "fail")

    def test_characterization_nested_skip_is_skip(self):
        self.assertEqual(self.classify("<properties>" + SKIP + "</properties>"), "skip")

    def test_characterization_nested_failure_beats_a_direct_skip(self):
        self.assertEqual(self.classify(SKIP, "<properties>" + FAILURE + "</properties>"), "fail")


class AggregationTests(CollectCase):
    """A hidden failure must not let the whole run pass (collect_tests -> evaluate)."""

    def test_skip_first_failure_beside_a_pass_is_not_an_overall_pass(self):
        tests = self.collect(xml_testcase("ok"), xml_testcase("hidden", SKIP, FAILURE))
        self.assertEqual([test["status"] for test in tests], ["pass", "fail"])
        self.assertEqual(verify.evaluate(0, tests, ""),
                         dict(status="task_fail", phase="test", note="1 test(s) failed"))

    def test_skip_first_error_beside_a_pass_is_not_an_overall_pass(self):
        tests = self.collect(xml_testcase("ok"), xml_testcase("hidden", SKIP, ERROR))
        self.assertEqual([test["status"] for test in tests], ["pass", "fail"])
        self.assertEqual(verify.evaluate(0, tests, ""),
                         dict(status="task_fail", phase="test", note="1 test(s) failed"))

    def test_marker_order_does_not_change_records_or_decision(self):
        outcomes = []
        for children in ((FAILURE, SKIP), (SKIP, FAILURE)):
            tests = self.collect(xml_testcase("ok"), xml_testcase("mixed", *children))
            outcomes.append((tests, verify.evaluate(0, tests, "")))
        self.assertEqual(outcomes[0], outcomes[1])

    def test_a_skip_alone_beside_a_pass_does_not_fail_the_run(self):
        tests = self.collect(xml_testcase("ok"), xml_testcase("later", SKIP))
        self.assertEqual([test["status"] for test in tests], ["pass", "skip"])
        self.assertEqual(verify.evaluate(0, tests, ""),
                         dict(status="pass", phase="test", note="build ok and all tests passed"))


class GtestSkipFormTests(CollectCase):
    """gtest's real skip output is a skip, never a pass (see Issue for the history).

    gtest 1.11+ writes a ``<skipped/>`` child for GTEST_SKIP(), while 1.10.x
    (ROS 2 Humble's gtest_vendor) only sets ``result="skipped"`` on the
    testcase. These replace the characterization tests that pinned both as pass.
    """

    def test_skipped_tag_is_classified_skip(self):
        for marker in ("<skipped/>", '<skipped message="synthetic"/>'):
            with self.subTest(marker=marker):
                self.assertEqual(self.classify(marker), "skip")

    def test_skipped_tag_alone_does_not_pass_the_run(self):
        tests = self.collect(xml_testcase("only", "<skipped/>"))
        self.assertEqual(tests, [dict(suite="S", name="only", status="skip")])
        self.assertEqual(verify.evaluate(0, tests, ""),
                         dict(status="task_fail", phase="test", note="tests ran but none passed"))

    def test_skipped_tag_never_hides_a_failure(self):
        for children in (("<skipped/>", FAILURE), (FAILURE, "<skipped/>")):
            with self.subTest(children=children):
                self.assertEqual(self.classify(*children), "fail")

    def test_result_skipped_attribute_is_classified_skip(self):
        tests = self.collect('<testcase classname="S" name="only" status="run" result="skipped"/>')
        self.assertEqual(tests, [dict(suite="S", name="only", status="skip")])

    def test_result_skipped_attribute_never_hides_a_failure(self):
        tests = self.collect(
            '<testcase classname="S" name="only" status="run" result="skipped">' + FAILURE + "</testcase>")
        self.assertEqual(tests, [dict(suite="S", name="only", status="fail")])


class DuplicateTestcaseTests(CollectCase):
    """collect_tests keeps the first record per (suite, name); that record must be order independent."""

    def test_first_duplicate_with_skip_then_failure_is_recorded_as_fail(self):
        tests = self.collect(xml_testcase("dup", SKIP, FAILURE), xml_testcase("dup"))
        self.assertEqual(tests, [dict(suite="S", name="dup", status="fail")])
        self.assertEqual(verify.evaluate(0, tests, ""),
                         dict(status="task_fail", phase="test", note="1 test(s) failed"))


if __name__ == "__main__":
    unittest.main()
