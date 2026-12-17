"""Pins which durations and usage counts bench.report feeds into its medians.

``json.loads`` accepts ``NaN``, ``Infinity`` and negative numbers, so a run.json
can carry a duration or usage count that is not a real measurement. Such a value
must not reach the medians: a single one used to turn a table cell into ``nan``
or a negative number. Every input is a synthetic run directory in a temporary
directory; no model, container or network is involved.

In the helpers below, 60 s and 120 s are the "good" durations (1.0 and 2.0
minutes, median 1.5) and usage 100 / 300 the "good" counts (median 200), so a
median that differs from them shows an ignored value leaked in.
"""
import json
import unittest

from test_report import ReportTestCase, make_record, usage

USAGE_ROWS = {
    "output_tokens": "median_output_tokens",
    "input_tokens": "median_input_tokens",
    "tool_calls": "median_tool_calls",
}
SENTINEL = "__SECONDS__"


def strict_loads(text):
    """``json.loads`` that rejects the non-standard NaN/Infinity constants."""
    def reject(name):
        raise ValueError("non-standard JSON constant " + name)
    return json.loads(text, parse_constant=reject)


class NumericFilterCase(ReportTestCase):
    def put_run(self, run_id, status, seconds, usage_value=None, case="A"):
        self.put(case, run_id, make_record(case, run_id, "alpha", status, seconds, usage_value))

    def put_good_durations(self, case="A"):
        self.put_run("r1", "pass", 60, case=case)
        self.put_run("r2", "task_fail", 120, case=case)

    def median_minutes(self, case="A"):
        return self.row(case, "alpha")["median_minutes"]


class DurationFilterTests(NumericFilterCase):
    def test_nan_duration_is_ignored(self):
        self.put_good_durations()
        self.put_run("r3", "invalid_submission", float("nan"))
        self.assertEqual(self.median_minutes(), 1.5)

    def test_negative_duration_is_ignored(self):
        self.put_good_durations()
        self.put_run("r3", "invalid_submission", -30)
        self.assertEqual(self.median_minutes(), 1.5)

    def test_infinite_duration_is_ignored(self):
        for index, bad in enumerate((float("inf"), float("-inf"))):
            with self.subTest(bad=bad):
                case = "inf%d" % index
                self.put_good_durations(case)
                self.put_run("r3", "invalid_submission", bad, case=case)
                self.assertEqual(self.median_minutes(case), 1.5)

    def test_literals_that_json_parses_to_bad_numbers_are_ignored(self):
        for index, literal in enumerate(
                ("NaN", "Infinity", "-Infinity", "1e400", "-1e400", "-5", "-0.5")):
            with self.subTest(literal=literal):
                case = "lit%d" % index
                self.put_good_durations(case)
                record = make_record(case, "r3", "alpha", "task_fail", SENTINEL)
                raw = json.dumps(record).replace(json.dumps(SENTINEL), literal)
                self.assertIn(literal, raw)  # the sentinel was really replaced
                self.put(case, "r3", raw=raw)
                self.assertEqual(self.median_minutes(case), 1.5)

    def test_only_bad_durations_leave_no_median(self):
        self.put_run("r1", "pass", float("nan"))
        self.put_run("r2", "task_fail", -30)
        self.put_run("r3", "invalid_submission", float("inf"))
        row = self.row("A", "alpha")
        self.assertIsNone(row["median_minutes"])
        self.assertEqual((row["pass"], row["task_fail"], row["invalid_submission"],
                          row["scored"]), (1, 1, 1, 3))

    def test_run_with_a_bad_duration_still_counts_and_keeps_its_usage(self):
        self.put_good_durations()
        self.put_run("r3", "invalid_submission", float("nan"), usage(500, 500, 500))
        row = self.row("A", "alpha")
        self.assertEqual((row["runs"], row["scored"], row["incomplete"]), (3, 3, 0))
        self.assertEqual((row["pass"], row["task_fail"], row["invalid_submission"]), (1, 1, 1))
        self.assertAlmostEqual(row["pass_rate"], 1 / 3)
        self.assertEqual(row["median_output_tokens"], 500)

    def test_zero_duration_is_adopted(self):
        self.put_run("r1", "pass", 0)
        self.put_run("r2", "task_fail", 120)
        self.assertEqual(self.median_minutes(), 1.0)

    def test_single_zero_duration_is_zero_not_none(self):
        for index, zero in enumerate((0, 0.0)):
            with self.subTest(zero=zero):
                case = "zero%d" % index
                self.put_run("r1", "pass", zero, case=case)
                median = self.median_minutes(case)
                self.assertIsNotNone(median)
                self.assertEqual(median, 0.0)

    def test_int_and_float_durations_are_adopted(self):
        self.put_run("r1", "pass", 30.0)
        self.put_run("r2", "task_fail", 90)
        self.assertEqual(self.median_minutes(), 1.0)

    def test_huge_int_duration_within_float_range_is_still_adopted(self):
        # An int is always finite, but math.isfinite(int) overflows above ~1.8e308,
        # and 10 ** 310 / 60 is still a representable float.
        self.put_good_durations()
        self.put_run("r3", "invalid_submission", 10 ** 310)
        self.assertEqual(self.median_minutes(), 2.0)

    def test_non_numeric_durations_are_still_ignored(self):
        for index, bad in enumerate(("slow", None, [60], {"s": 60}, "__missing__")):
            with self.subTest(bad=bad):
                case = "odd%d" % index
                self.put_good_durations(case)
                record = make_record(case, "r3", "alpha", "task_fail", bad)
                if bad == "__missing__":
                    del record["duration_seconds"]
                self.put(case, "r3", record)
                self.assertEqual(self.median_minutes(case), 1.5)

    def test_boolean_durations_are_still_ignored(self):
        for index, bad in enumerate((True, False)):
            with self.subTest(bad=bad):
                case = "bool%d" % index
                self.put_good_durations(case)
                self.put_run("r3", "invalid_submission", bad, case=case)
                self.assertEqual(self.median_minutes(case), 1.5)


class UsageFilterTests(NumericFilterCase):
    def put_usage_runs(self, case, bad_field, bad_value):
        """r1/r2 are good (100, 300); r3 holds ``bad_value`` in ``bad_field`` and
        500 in the other two fields."""
        self.put_run("r1", "pass", 60, usage(100, 100, 100), case=case)
        self.put_run("r2", "task_fail", 60, usage(300, 300, 300), case=case)
        values = {name: 500 for name in USAGE_ROWS}
        values[bad_field] = bad_value
        self.put_run("r3", "invalid_submission", 60, usage(
            values["output_tokens"], values["input_tokens"], values["tool_calls"]), case=case)

    def test_negative_usage_item_is_ignored_per_field(self):
        for field, row_key in USAGE_ROWS.items():
            with self.subTest(field=field):
                self.put_usage_runs(field, field, -1)
                row = self.row(field, "alpha")
                self.assertEqual(row[row_key], 200)  # the -1 run is skipped for this field
                for other, other_key in USAGE_ROWS.items():
                    if other != field:
                        self.assertEqual(row[other_key], 300)  # but still counts for the rest

    def test_only_negative_usage_leaves_no_median(self):
        self.put_run("r1", "pass", 60, usage(-1, -10 ** 9, -1))
        row = self.row("A", "alpha")
        for row_key in USAGE_ROWS.values():
            self.assertIsNone(row[row_key], row_key)
        self.assertEqual(row["scored"], 1)

    def test_zero_usage_is_adopted(self):
        self.put_run("r1", "pass", 60, usage(0, 0, 0))
        self.put_run("r2", "task_fail", 60, usage(100, 100, 100))
        row = self.row("A", "alpha")
        for row_key in USAGE_ROWS.values():
            self.assertEqual(row[row_key], 50, row_key)

    def test_single_zero_usage_is_zero_not_none(self):
        self.put_run("r1", "pass", 60, usage(0, 0, 0))
        row = self.row("A", "alpha")
        for row_key in USAGE_ROWS.values():
            self.assertIsNotNone(row[row_key], row_key)
            self.assertEqual(row[row_key], 0)

    def test_boolean_usage_is_still_ignored(self):
        for field, row_key in USAGE_ROWS.items():
            for bad in (True, False):
                with self.subTest(field=field, bad=bad):
                    case = "%s_%s" % (field, bad)
                    self.put_usage_runs(case, field, bad)
                    self.assertEqual(self.row(case, "alpha")[row_key], 200)

    def test_non_finite_usage_is_ignored(self):
        for field, row_key in USAGE_ROWS.items():
            for bad in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(field=field, bad=bad):
                    case = "%s_%s" % (field, bad)
                    self.put_usage_runs(case, field, bad)
                    self.assertEqual(self.row(case, "alpha")[row_key], 200)


class OutputTests(NumericFilterCase):
    """The table and the JSON must carry no nan/inf/negative median."""

    def put_bad_run(self):
        self.put_run("r1", "pass", float("nan"), usage(-1, -1, -1))

    def test_json_output_is_strict_json_with_null_medians(self):
        self.put_bad_run()
        code, out, err = self.run_main("--runs-dir", str(self.runs), "--format", "json")
        self.assertEqual(code, 0, err)
        try:
            rows = strict_loads(out)
        except ValueError as exc:
            self.fail("json output is not strict JSON: %s" % exc)
        self.assertEqual(len(rows), 1)
        for key in ("median_minutes", *USAGE_ROWS.values()):
            self.assertIsNone(rows[0][key], key)

    def test_markdown_output_shows_dashes_for_the_medians(self):
        self.put_bad_run()
        code, out, err = self.run_main("--runs-dir", str(self.runs))
        self.assertEqual(code, 0, err)
        line = [ln for ln in out.splitlines() if ln.startswith("| A |")][0]
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        self.assertEqual(cells[-5:], ["-", "-", "-", "-", "-"])
        self.assertNotIn("nan", out)


if __name__ == "__main__":
    unittest.main()
