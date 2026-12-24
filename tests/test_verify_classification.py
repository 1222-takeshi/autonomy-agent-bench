"""Pins how bench.verify classifies one gtest <testcase> that carries several markers.

Every input is a synthetic XML string written into a temporary directory; no
container, network or model is used. The classification must not depend on the
order of a testcase's child elements: a failure/error always wins over a skip,
and a skip only applies when nothing failed.
"""
import itertools
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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


def never_started(timestamp):
    """gtest writes a case it never started as completed, with an epoch 0 start time."""
    return f'status="run" result="completed" time="0" timestamp="{timestamp}"'


class NotExecutedFormTests(CollectCase):
    """Real output shapes of gtest 1.10 / 1.11+ and pytest for tests that did not run."""

    FORMS = {
        "gtest 1.10 GTEST_SKIP": ('status="run" result="skipped"', ""),
        "gtest 1.11+ GTEST_SKIP": ('status="run" result="skipped"', '<skipped message="synthetic"/>'),
        "gtest DISABLED_": ('status="notrun" result="suppressed"', ""),
        "pytest skip": ("", '<skipped type="pytest.skip" message="synthetic"/>'),
        "pytest xfail": ("", '<skipped type="pytest.xfail" message=""/>'),
        "status notrun only": ('status="notrun"', ""),
        "gtest --gtest_list_tests": ('file="t.cpp" line="2"', ""),
        # gtest prints local time, so epoch 0 falls in 1969 west of UTC.
        "never started, UTC": (never_started("1970-01-01T00:00:00"), ""),
        "never started, east of UTC": (never_started("1970-01-01T09:00:00"), ""),
        "never started, west of UTC": (never_started("1969-12-31T16:00:00"), ""),
    }

    def case(self, attributes, child):
        return f'<testcase classname="S" name="only" {attributes}>{child}</testcase>'

    def test_every_form_is_skip(self):
        for label, form in self.FORMS.items():
            with self.subTest(label):
                self.assertEqual(self.collect(self.case(*form)), [dict(suite="S", name="only", status="skip")])

    def test_failure_or_error_beats_every_form(self):
        for label, (attributes, child) in self.FORMS.items():
            for marker in (FAILURE, ERROR):
                with self.subTest(label, marker=marker):
                    self.assertEqual(self.collect(self.case(attributes, child + marker))[0]["status"], "fail")

    def test_completed_gtest_case_is_pass(self):
        for attributes in ("", ' time="0" timestamp="2026-01-01T00:00:00"', ' timestamp=""'):
            with self.subTest(attributes):
                tests = self.collect(self.case('status="run" result="completed"' + attributes, ""))
                self.assertEqual(tests[0]["status"], "pass")


# What --gtest_list_tests --gtest_output=xml writes (gtest 1.10.0 and 1.11.0):
# no status, result, time, timestamp or classname.
LISTING = """<testsuites tests="3" name="AllTests">
  <testsuite name="Grader" tests="1"><testcase name="checks" file="g.cpp" line="1" /></testsuite>
  <testsuite name="Ty/0" tests="1"><testcase name="t" type_param="int" file="g.cpp" line="2" /></testsuite>
  <testsuite name="N/P" tests="1"><testcase name="v/0" value_param="1" file="g.cpp" line="3" /></testsuite>
</testsuites>"""


class ExecutedFormRegressionTests(CollectCase):
    """Shapes written for tests that did run stay pass."""

    FORMS = {
        "gtest run": 'status="run" result="completed" time="0" timestamp="2026-01-01T00:00:00"',
        "gtest run with file and line": 'file="t.cpp" line="2" status="run" result="completed" '
                                        'time="0" timestamp="2026-01-01T00:00:00.000"',
        "pytest xunit1": 'file="test_t.py" line="2" time="0.001"',
        "pytest xunit2": 'time="0.001"',
        "ament lint": "",
    }

    def test_every_form_is_pass(self):
        for label, attributes in self.FORMS.items():
            with self.subTest(label):
                self.assertEqual(self.collect(f'<testcase classname="S" name="only" {attributes}/>'),
                                 [dict(suite="S", name="only", status="pass")])


class SkippedGraderTests(CollectCase):
    """End to end through main(): a required grader test that did not run is not a pass."""

    GRADER = "TEST(Grader, checks)\nTEST(Grader, DISABLED_off)\nTEST(DISABLED_Old, x)\n"
    RAN = ("Grader", "checks", "")
    SKIPPED = ("Grader", "checks", 'result="skipped"')
    OFF = [("Grader", "DISABLED_off", 'status="notrun"'), ("DISABLED_Old", "x", 'status="notrun"')]
    OTHER_SKIP = ("Own", "later", 'result="skipped"')

    def run_main(self, cases, *, grader=True, require=(), failure=False, raw=None):
        workspace, grader_dir = self.tmp / "ws", self.tmp / "grader"
        (workspace / "src").mkdir(parents=True, exist_ok=True)
        grader_dir.mkdir(exist_ok=True)
        (grader_dir / "g.cpp").write_text(self.GRADER)
        (workspace / "src" / "package.xml").write_text("<package><name>p</name></package>")
        # A case may carry child elements after its attributes, e.g. (suite, name, "", FAILURE).
        xml = suite_xml(*(f'<testcase classname="{s}" name="{n}" {a}>{"".join(children)}'
                          f'{FAILURE if failure and n == "later" else ""}</testcase>' for s, n, a, *children in cases))

        def container(argv, timeout):
            mount = argv[argv.index("--mount") + 1]
            results = Path(mount.split("source=")[1].split(",")[0]) / "build" / "p" / "test_results"
            results.mkdir(parents=True)
            (results / "r.xml").write_text(raw or xml)
            return subprocess.CompletedProcess(argv, 0, b"", b"")

        argv = ["--image", "i", "--workspace", str(workspace), "--package", "p", "--out", str(self.tmp / "v.json")]
        argv += ["--tests", str(grader_dir)] if grader else []
        for suite in require:
            argv += ["--require-suite", suite]
        with mock.patch.object(verify, "run_in_docker", container):
            code = verify.main(argv)
        return code, json.loads((self.tmp / "v.json").read_text())

    def assert_decision(self, result, code, status):
        self.assertEqual((result[0], result[1]["status"]), (code, status), result[1]["note"])

    def test_skipped_declared_test_is_invalid_submission(self):
        result = self.run_main([self.SKIPPED, *self.OFF, ("Own", "ok", "")])
        self.assert_decision(result, 1, "invalid_submission")
        self.assertEqual(result[1]["note"], "required grader tests were skipped: Grader.checks")

    def test_skipped_declared_test_wins_over_a_failure(self):
        result = self.run_main([self.SKIPPED, *self.OFF, self.OTHER_SKIP[:2] + ("",)], failure=True)
        self.assert_decision(result, 1, "invalid_submission")

    def test_namespaced_suite_is_matched_by_its_last_component(self):
        result = self.run_main([("ns.Grader", "checks", 'result="skipped"'), *self.OFF, ("Own", "ok", "")])
        self.assert_decision(result, 1, "invalid_submission")

    def test_required_suite_with_a_skip_beside_a_pass_is_invalid_submission(self):
        cases = [("Req", "a", ""), ("Req", "b", 'result="skipped"')]
        result = self.run_main(cases, grader=False, require=["Req"])
        self.assert_decision(result, 1, "invalid_submission")
        self.assertEqual(result[1]["note"], "required grader tests were skipped: Req")

    def test_required_suite_with_only_disabled_cases_is_invalid_submission(self):
        cases = [("Req", "DISABLED_a", 'status="notrun"'), ("Own", "ok", "")]
        self.assert_decision(self.run_main(cases, grader=False, require=["Req"]), 1, "invalid_submission")

    def test_author_disabled_declarations_and_other_skips_still_pass(self):
        cases = [self.RAN, *self.OFF, self.OTHER_SKIP,
                 ("Prefix/DISABLED_Suite", "p/0", 'status="notrun"')]
        result = self.run_main(cases, require=["Grader"])
        self.assert_decision(result, 0, "pass")
        self.assertEqual(result[1]["counts"], {"total": 5, "pass": 1, "fail": 0, "skip": 4})

    def test_never_started_declared_test_is_invalid_submission(self):
        unstarted = ("Grader", "checks", never_started("1970-01-01T09:00:00"))
        result = self.run_main([unstarted, *self.OFF, ("Own", "ok", "")])
        self.assert_decision(result, 1, "invalid_submission")
        self.assertEqual(result[1]["note"], "required grader tests were skipped: Grader.checks")

    def test_a_run_in_which_nothing_started_is_not_a_pass(self):
        unstarted = ("Own", "ok", never_started("1970-01-01T00:00:00"))
        result = self.run_main([unstarted], grader=False)
        self.assert_decision(result, 1, "task_fail")
        self.assertEqual(result[1]["note"], "tests ran but none passed")

    def test_a_test_listing_alone_is_not_a_pass(self):
        result = self.run_main([], grader=False, raw=LISTING)
        self.assert_decision(result, 1, "task_fail")
        self.assertEqual(result[1]["note"], "tests ran but none passed")
        self.assertEqual(result[1]["counts"], {"total": 3, "pass": 0, "fail": 0, "skip": 3})

    def test_a_same_named_pass_does_not_hide_a_skipped_grader_test(self):
        for cases in ([self.RAN, self.SKIPPED], [self.SKIPPED, self.RAN]):
            with self.subTest(first=cases[0][2]):
                result = self.run_main([*cases, *self.OFF])
                self.assert_decision(result, 1, "invalid_submission")
                self.assertEqual(result[1]["counts"], {"total": 3, "pass": 0, "fail": 0, "skip": 3})

    def test_a_failure_outranks_a_skip_of_the_same_grader_test(self):
        failed = (*self.RAN, FAILURE)
        for cases in ([failed, self.SKIPPED], [self.SKIPPED, failed]):
            with self.subTest(first=cases[0][2]):
                result = self.run_main([*cases, *self.OFF])
                self.assert_decision(result, 1, "task_fail")
                self.assertEqual(result[1]["counts"], {"total": 3, "pass": 0, "fail": 1, "skip": 2})

    def test_record_carries_the_scoring_version(self):
        result = self.run_main([self.RAN, *self.OFF])
        self.assertEqual((result[1]["schema_version"], result[1]["scoring_version"]), (1, 5))


class DuplicateTestcaseTests(CollectCase):
    """collect_tests keeps one record per (suite, name): fail over skip over pass, in any order."""

    CHILDREN = {"pass": (), "skip": (SKIP,), "fail": (FAILURE,)}
    WINNERS = (("pass", "skip", "skip"), ("pass", "fail", "fail"), ("skip", "fail", "fail"))

    def merged(self, *statuses, across_files=False):
        """Collect one duplicate per status from a fresh directory, in the given read order."""
        root = Path(tempfile.mkdtemp(dir=self.tmp))
        cases = [xml_testcase("dup", *self.CHILDREN[status]) for status in statuses]
        files = [suite_xml(case) for case in cases] if across_files else [suite_xml(*cases)]
        for index, content in enumerate(files):
            (root / f"{index}.xml").write_text(content)
        listing = [(str(root), [], [f"{index}.xml" for index in range(len(files))])]
        with mock.patch.object(verify.os, "walk", return_value=listing):
            return verify.collect_tests(root)

    def test_the_worst_duplicate_wins_in_either_order(self):
        for first, second, winner in self.WINNERS:
            for order in ((first, second), (second, first)):
                for across_files in (False, True):
                    with self.subTest(order=order, across_files=across_files):
                        self.assertEqual(self.merged(*order, across_files=across_files),
                                         [dict(suite="S", name="dup", status=winner)])

    def test_a_later_pass_does_not_replace_the_worst_of_three(self):
        self.assertEqual(self.merged("skip", "fail", "pass"), [dict(suite="S", name="dup", status="fail")])

    def test_the_same_name_in_two_suites_is_not_a_duplicate(self):
        passed = '<testcase classname="A" name="x"/>'
        skipped = f'<testcase classname="B" name="x">{SKIP}</testcase>'
        expected = [dict(suite="A", name="x", status="pass"), dict(suite="B", name="x", status="skip")]
        for cases, records in (((passed, skipped), expected), ((skipped, passed), expected[::-1])):
            with self.subTest(first=records[0]["suite"]):
                self.assertEqual(self.collect(*cases), records)

    def test_merging_keeps_first_seen_order(self):
        tests = self.collect(xml_testcase("a"), xml_testcase("b"), xml_testcase("a", SKIP))
        self.assertEqual([(test["name"], test["status"]) for test in tests], [("a", "skip"), ("b", "pass")])

    def test_first_duplicate_with_skip_then_failure_is_recorded_as_fail(self):
        tests = self.collect(xml_testcase("dup", SKIP, FAILURE), xml_testcase("dup"))
        self.assertEqual(tests, [dict(suite="S", name="dup", status="fail")])
        self.assertEqual(verify.evaluate(0, tests, ""),
                         dict(status="task_fail", phase="test", note="1 test(s) failed"))


if __name__ == "__main__":
    unittest.main()
