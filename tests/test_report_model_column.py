"""Pin how bench.report.summarize fills the model column.

A non-str model is reported as None, and the first complete run of a
(case, agent) group supplies the model. Runs are synthetic dicts shaped like
load_runs output (an incomplete run has status None and a note), so no files
are involved.
"""

import unittest

import bench.report as report


def run(model, complete=True, run_id="r"):
    return {
        "case_id": "c", "agent": "a", "run_id": run_id,
        "status": "pass" if complete else None, "complete": complete,
        "note": "" if complete else "unknown status",
        "record": {"agent": {"name": "a", "info": {"model": model}},
                   "duration_seconds": 60},
    }


def model_of(runs):
    (row,) = report.summarize(runs)
    return row["model"]


class ReportModelColumnTests(unittest.TestCase):
    def test_str_model_is_reported(self):
        self.assertEqual(model_of([run("m1")]), "m1")

    def test_non_str_model_is_reported_as_none(self):
        for bad in (123, 1.5, True, ["m1"], {"name": "m1"}):
            with self.subTest(model=bad):
                self.assertIsNone(model_of([run(bad)]))

    def test_first_complete_run_supplies_the_model(self):
        self.assertEqual(model_of([run("m1"), run("m2")]), "m1")

    def test_incomplete_run_does_not_supply_the_model(self):
        self.assertEqual(model_of([run("m0", complete=False), run("m1")]), "m1")


if __name__ == "__main__":
    unittest.main()
