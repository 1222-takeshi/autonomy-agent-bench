"""Pins how bench.report treats integers that are too large for a float.

``json.loads`` accepts an integer of any size, so a run.json can carry a
``duration_seconds`` or usage count such as ``10 ** 400``. Python ints are exact
but ``seconds / 60`` and the even-count median ``(a + b) / 2`` raise
``OverflowError`` once the result does not fit a float, which used to stop the
whole table and JSON from being written; with an odd count the huge integer
itself became the median. Such a value must not reach the medians, in line with
the NaN/inf/negative handling in test_report_numeric_filter. The run itself is
still counted. Every input is a synthetic run directory in a temporary directory
(real ``run.json`` files, read back through ``json.loads``); no model, container
or network is involved.

As in test_report_numeric_filter, 60 s / 120 s are the "good" durations (median
1.5 minutes) and usage 100 / 300 the "good" counts (median 200).
"""
import sys
import unittest

from test_report import usage
from test_report_numeric_filter import USAGE_ROWS, NumericFilterCase, strict_loads

HUGE = 10 ** 400
# float(n) and n / d round to nearest and raise OverflowError once the result
# reaches this halfway point above the largest float.
FLOAT_OVERFLOW = 2 ** 1024 - 2 ** 970
MAX_FLOAT_INT = int(1.7e308)  # close to the largest float, and still convertible


class HugeIntCase(NumericFilterCase):
    def put_usage_runs(self, case, bad_field, bad_value):
        """r1/r2 are good (100, 300); r3 holds ``bad_value`` in ``bad_field`` and
        500 in the other two fields."""
        self.put_run("r1", "pass", 60, usage(100, 100, 100), case=case)
        self.put_run("r2", "task_fail", 60, usage(300, 300, 300), case=case)
        values = {name: 500 for name in USAGE_ROWS}
        values[bad_field] = bad_value
        self.put_run("r3", "invalid_submission", 60, usage(
            values["output_tokens"], values["input_tokens"], values["tool_calls"]), case=case)


class PythonLimitTests(unittest.TestCase):
    """The boundary the tests below rely on is Python's, not bench.report's."""

    def test_float_overflow_boundary_is_where_python_raises(self):
        self.assertEqual(float(FLOAT_OVERFLOW - 1), sys.float_info.max)
        self.assertEqual((60 * FLOAT_OVERFLOW - 1) / 60, sys.float_info.max)
        with self.assertRaises(OverflowError):
            float(FLOAT_OVERFLOW)
        with self.assertRaises(OverflowError):
            (60 * FLOAT_OVERFLOW) / 60
        with self.assertRaises(OverflowError):
            HUGE / 60


class HugeDurationTests(HugeIntCase):
    def test_huge_duration_is_ignored_and_does_not_overflow(self):
        self.put_good_durations()
        self.put_run("r3", "invalid_submission", HUGE)
        self.assertEqual(self.median_minutes(), 1.5)

    def test_only_huge_duration_leaves_no_median(self):
        self.put_run("r1", "pass", HUGE)
        row = self.row("A", "alpha")
        self.assertIsNone(row["median_minutes"])
        self.assertEqual((row["pass"], row["scored"]), (1, 1))

    def test_huge_duration_just_past_the_float_limit_is_ignored(self):
        for index, seconds in enumerate((60 * FLOAT_OVERFLOW, 60 * FLOAT_OVERFLOW + 1,
                                         10 ** 311, 10 ** 400)):
            with self.subTest(seconds=seconds):
                case = "past%d" % index
                self.put_good_durations(case)
                self.put_run("r3", "invalid_submission", seconds, case=case)
                self.assertEqual(self.median_minutes(case), 1.5)

    def test_run_with_a_huge_duration_still_counts_and_keeps_its_usage(self):
        self.put_good_durations()
        self.put_run("r3", "invalid_submission", HUGE, usage(500, 500, 500))
        row = self.row("A", "alpha")
        self.assertEqual((row["runs"], row["scored"], row["incomplete"]), (3, 3, 0))
        self.assertEqual((row["pass"], row["task_fail"], row["invalid_submission"]), (1, 1, 1))
        self.assertAlmostEqual(row["pass_rate"], 1 / 3)
        self.assertEqual(row["median_output_tokens"], 500)

    def test_unscored_runs_with_a_huge_duration_are_still_not_aggregated(self):
        self.put_good_durations()
        self.put_run("r3", "infra_error", HUGE)
        row = self.row("A", "alpha")
        self.assertEqual((row["runs"], row["scored"], row["infra_error"]), (3, 2, 1))
        self.assertEqual(row["median_minutes"], 1.5)

    def test_negative_huge_duration_is_still_ignored(self):
        self.put_good_durations()
        self.put_run("r3", "invalid_submission", -HUGE)
        self.assertEqual(self.median_minutes(), 1.5)


class HugeUsageTests(HugeIntCase):
    def test_two_huge_usage_items_do_not_overflow_and_leave_no_median(self):
        for field, row_key in USAGE_ROWS.items():
            with self.subTest(field=field):
                self.put_run("r1", "pass", 60, usage(HUGE, HUGE, HUGE), case=field)
                self.put_run("r2", "task_fail", 60, usage(HUGE, HUGE, HUGE), case=field)
                row = self.row(field, "alpha")
                self.assertIsNone(row[row_key])
                self.assertEqual(row["scored"], 2)

    def test_single_huge_usage_item_leaves_no_median(self):
        # With an odd count the huge integer itself used to become the median.
        self.put_run("r1", "pass", 60, usage(HUGE, HUGE, HUGE))
        row = self.row("A", "alpha")
        for row_key in USAGE_ROWS.values():
            self.assertIsNone(row[row_key], row_key)
        self.assertEqual(row["median_minutes"], 1.0)

    def test_huge_usage_item_is_ignored_per_field(self):
        for field, row_key in USAGE_ROWS.items():
            with self.subTest(field=field):
                self.put_usage_runs(field, field, HUGE)
                row = self.row(field, "alpha")
                self.assertEqual(row[row_key], 200)  # the huge run is skipped for this field
                for other, other_key in USAGE_ROWS.items():
                    if other != field:
                        self.assertEqual(row[other_key], 300)  # but still counts for the rest

    def test_two_huge_usage_items_with_good_ones_keep_the_good_median(self):
        for field, row_key in USAGE_ROWS.items():
            with self.subTest(field=field):
                case = "two_" + field
                self.put_usage_runs(case, field, HUGE)
                self.put_run("r4", "pass", 60, usage(HUGE, HUGE, HUGE), case=case)
                self.assertEqual(self.row(case, "alpha")[row_key], 200)

    def test_negative_huge_usage_is_still_ignored(self):
        for field, row_key in USAGE_ROWS.items():
            with self.subTest(field=field):
                self.put_usage_runs(field, field, -HUGE)
                self.assertEqual(self.row(field, "alpha")[row_key], 200)


class FloatLimitBoundaryTests(HugeIntCase):
    """Values that still fit a float keep being adopted, right up to the limit."""

    def test_duration_close_to_the_largest_float_is_adopted(self):
        self.put_run("r1", "pass", 60)
        self.put_run("r2", "task_fail", MAX_FLOAT_INT)
        self.assertEqual(self.median_minutes(), round((1.0 + MAX_FLOAT_INT / 60) / 2, 1))

    def test_single_duration_close_to_the_largest_float_is_adopted(self):
        self.put_run("r1", "pass", MAX_FLOAT_INT)
        self.assertEqual(self.median_minutes(), round(MAX_FLOAT_INT / 60, 1))

    def test_duration_10_pow_309_is_adopted(self):
        self.put_run("r1", "pass", 10 ** 309)
        self.assertEqual(self.median_minutes(), round(10 ** 309 / 60, 1))

    def test_float_duration_at_the_largest_float_is_adopted(self):
        self.put_run("r1", "pass", sys.float_info.max)
        self.assertEqual(self.median_minutes(), round(sys.float_info.max / 60, 1))

    def test_duration_right_below_the_limit_is_adopted(self):
        self.put_run("r1", "pass", 60 * FLOAT_OVERFLOW - 1)
        self.assertEqual(self.median_minutes(), sys.float_info.max)

    def test_duration_exactly_at_the_limit_is_ignored(self):
        self.put_good_durations()
        self.put_run("r3", "invalid_submission", 60 * FLOAT_OVERFLOW)
        self.assertEqual(self.median_minutes(), 1.5)

    def test_usage_close_to_the_largest_float_is_adopted_for_even_and_odd_counts(self):
        for field, row_key in USAGE_ROWS.items():
            with self.subTest(field=field, count="odd"):
                case = "odd_" + field
                self.put_run("r1", "pass", 60, usage(MAX_FLOAT_INT, MAX_FLOAT_INT, MAX_FLOAT_INT),
                             case=case)
                self.assertEqual(self.row(case, "alpha")[row_key], MAX_FLOAT_INT)
            with self.subTest(field=field, count="even"):
                case = "even_" + field
                self.put_run("r1", "pass", 60, usage(100, 100, 100), case=case)
                self.put_run("r2", "task_fail", 60, usage(MAX_FLOAT_INT, MAX_FLOAT_INT,
                                                          MAX_FLOAT_INT), case=case)
                self.assertEqual(self.row(case, "alpha")[row_key],
                                 round((100 + MAX_FLOAT_INT) / 2))

    def test_two_usage_items_right_below_the_limit_have_an_even_count_median(self):
        for field, row_key in USAGE_ROWS.items():
            with self.subTest(field=field):
                limit = FLOAT_OVERFLOW - 1
                self.put_run("r1", "pass", 60, usage(limit, limit, limit), case=field)
                self.put_run("r2", "task_fail", 60, usage(limit, limit, limit), case=field)
                self.assertEqual(self.row(field, "alpha")[row_key], round(float(limit)))

    def test_usage_exactly_at_the_limit_is_ignored(self):
        for field, row_key in USAGE_ROWS.items():
            with self.subTest(field=field):
                self.put_usage_runs(field, field, FLOAT_OVERFLOW)
                self.assertEqual(self.row(field, "alpha")[row_key], 200)


class OutputTests(HugeIntCase):
    """The table and the JSON are still produced, with the good medians."""

    def put_mixed_runs(self):
        self.put_run("r1", "pass", 60, usage(100, 100, 100))
        self.put_run("r2", "task_fail", 120, usage(300, 300, 300))
        self.put_run("r3", "invalid_submission", HUGE, usage(HUGE, HUGE, HUGE))

    def test_json_output_is_written_with_the_good_medians(self):
        self.put_mixed_runs()
        code, out, err = self.run_main("--runs-dir", str(self.runs), "--format", "json")
        self.assertEqual(code, 0, err)
        rows = strict_loads(out)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["runs"], 3)
        self.assertEqual(rows[0]["median_minutes"], 1.5)
        for row_key in USAGE_ROWS.values():
            self.assertEqual(rows[0][row_key], 200, row_key)

    def test_markdown_output_is_written_with_the_good_medians(self):
        self.put_mixed_runs()
        code, out, err = self.run_main("--runs-dir", str(self.runs))
        self.assertEqual(code, 0, err)
        lines = out.splitlines()
        line = next(ln for ln in lines if ln.startswith("| A |"))
        columns = [cell.strip() for cell in lines[0].strip("|").split("|")]
        cells = dict(zip(columns, (cell.strip() for cell in line.strip("|").split("|"))))
        self.assertEqual(cells["runs"], "3")
        self.assertEqual(cells["median min"], "1.5")
        self.assertEqual(cells["median out tokens"], "200")
        self.assertEqual(cells["median in tokens"], "200")
        self.assertEqual(cells["median cache read tokens"], "-")
        self.assertEqual(cells["median tools"], "200")

    def test_only_huge_values_give_null_medians_in_json_and_dashes_in_markdown(self):
        self.put_run("r1", "pass", HUGE, usage(HUGE, HUGE, HUGE))
        code, out, err = self.run_main("--runs-dir", str(self.runs), "--format", "json")
        self.assertEqual(code, 0, err)
        row = strict_loads(out)[0]
        for key in ("median_minutes", *USAGE_ROWS.values()):
            self.assertIsNone(row[key], key)
        code, out, err = self.run_main("--runs-dir", str(self.runs))
        self.assertEqual(code, 0, err)
        line = [ln for ln in out.splitlines() if ln.startswith("| A |")][0]
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        self.assertEqual(cells[-4:], ["-", "-", "-", "-"])
        self.assertNotIn("1" + "0" * 20, out)

    def test_out_file_is_written(self):
        self.put_mixed_runs()
        target = self.runs.parent / "report.json"
        code, _, err = self.run_main("--runs-dir", str(self.runs), "--format", "json",
                                     "--out", str(target))
        self.assertEqual(code, 0, err)
        self.assertEqual(strict_loads(target.read_text(encoding="utf-8"))[0]["median_minutes"], 1.5)


if __name__ == "__main__":
    unittest.main()
