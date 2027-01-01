"""比較 runner が bench.report の判定(保留・行分け・review_flags)に従うことを確かめる。"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from bench import report
from scripts import run_comparative_bench as comparative

HEX = "a" * 64
EXPECTED = {"catalog_sha256": HEX, "grader_tests_sha256": HEX, "bundle_sha256": HEX,
            "image": "sha256:" + HEX, "package": "p"}


def record(run_id="r1", client_version="1", response_model="m", **extra):
    return {
        "schema_version": 1, "case_id": "ALG-001", "run_id": run_id, "status": "pass", "graded": True,
        "agent": {"name": "codex-work", "sandbox": {
            "client": "codex", "client_version": client_version, "response_model": response_model}},
        **EXPECTED, **extra,
    }


# 次の 2 つは main の bench.report にある判定。未取り込みの枝では該当するテストだけを飛ばす。
REPORT_HOLDS_PASSES = hasattr(report, "_consistency_note")
REPORT_COUNTS_FLAGS = "review_checked" in report.summarize(
    [{"case_id": "c", "agent": "a", "status": None, "complete": False, "record": None}])[0]
# 版比較(main の scripts/compare_baselines.py)がある版だけ、試行内の割れを読める。
HAS_BASELINE_COMPARE = (comparative.ROOT / "scripts/compare_baselines.py").is_file()


class ComparativeReportGuardTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.raw = Path(temporary.name) / "raw"

    def batch(self, *records):
        trials = []
        for data in records:
            directory = self.raw / "ALG-001" / data["run_id"]
            directory.mkdir(parents=True)
            content = json.dumps(data).encode()
            (directory / "run.json").write_bytes(content)
            (directory / "run.json.sha256").write_text(hashlib.sha256(content).hexdigest() + "  run.json\n")
            trial = {"case_id": "ALG-001", "backend": "codex-work", "run_id": data["run_id"], "attempt": 1,
                     "client": "codex", "requested_model": "m", "state": "planned",
                     "manifest": f"raw/ALG-001/{data['run_id']}/run.json"}
            comparative.read_result(directory / "run.json", trial, EXPECTED)
            trials.append(trial)
        row, = comparative.summarize(trials, report.load_runs(self.raw))
        text = comparative.markdown({"mode": "live", "catalog_sha256": HEX, "trials": trials, "summary": [row]})
        return trials, row, text

    def test_same_conditions_are_pooled(self):
        _, row, text = self.batch(record("r1"), record("r2", status="task_fail"))
        self.assertEqual((row["passed"], row["scored"]), (1, 2))
        self.assertIn("| ALG-001 | codex-work | 1 / 2 | 2 / 2 |\n", text)
        self.assertNotIn("mixed_conditions", row)
        self.assertNotIn("要確認", text)

    def test_mixed_client_version_is_not_pooled(self):
        _, row, text = self.batch(record("r1"), record("r2", client_version="2"))
        self.assertIsNone(row["passed"])
        self.assertEqual(row["mixed_conditions"], ["client_version"])
        self.assertIn("| ALG-001 | codex-work | 条件混在: client_version | 2 / 2 |", text)

    def test_mixed_response_model_is_not_pooled(self):
        # 実応答モデルの未記録も、bench.report が行を分けるので合算しない。
        for other in ("other", None):
            with self.subTest(other=other):
                self.setUp()
                _, row, text = self.batch(record("r1"), record("r2", response_model=other))
                self.assertIsNone(row["passed"])
                self.assertEqual(row["mixed_conditions"], ["response_model"])
                self.assertIn("条件混在: response_model", text)

    def test_split_response_models_from_compare_are_not_pooled(self):
        with mock.patch.object(comparative, "response_models", lambda _record: ["m", "x"]):
            _, row, _ = self.batch(record())
        self.assertEqual((row["passed"], row["mixed_conditions"]), (None, ["response_model"]))

    @unittest.skipUnless(HAS_BASELINE_COMPARE, "版比較がまだない")
    def test_split_within_one_trial_is_not_pooled(self):
        responses = [{"response_model": "m"}, {"response_model": "x"}]
        _, row, text = self.batch(record(response_model=None, usage={"egress_responses": responses}))
        self.assertIsNone(row["passed"])
        self.assertIn("条件混在: response_model", text)

    def test_unscored_trial_does_not_mix_conditions(self):
        _, row, _ = self.batch(record("r1"), record(
            "r2", client_version="2", response_model=None, status="infra_error", graded=False))
        self.assertEqual((row["passed"], row["scored"], row["scheduled"]), (1, 1, 2))
        self.assertNotIn("mixed_conditions", row)

    def test_trial_held_by_report_is_not_counted(self):
        load_runs = report.load_runs

        def held(root):
            return [{**run, "complete": False, "status": None, "note": "held by report"}
                    for run in load_runs(root)]

        with mock.patch.object(report, "load_runs", held):
            (trial,), row, _ = self.batch(record())
        self.assertEqual((trial["state"], trial["reason"]), ("incomplete", "held by report"))
        self.assertEqual((row["passed"], row["scored"]), (0, 0))
        self.assertNotIn("manifest_sha256", trial)

    def test_review_counts_from_report_are_shown(self):
        summarize = report.summarize

        def flagged(runs):
            return [{**row, "review_flagged": 1, "review_checked": 1} for row in summarize(runs)]

        with mock.patch.object(report, "summarize", flagged):
            _, row, text = self.batch(record())
        self.assertEqual((row["review_flagged"], row["review_checked"]), (1, 1))
        self.assertIn("| 判定済み / 予定 | 要確認 / 検査済み |\n|---|---|---:|---:|---:|\n", text)
        self.assertIn("| ALG-001 | codex-work | 1 / 1 | 1 / 1 | 1 / 1 |\n", text)

    @unittest.skipUnless(REPORT_HOLDS_PASSES, "bench.report がまだ pass の整合を確認しない")
    def test_inconsistent_pass_is_not_counted(self):
        for extra in ({"graded": False}, {"violations": ["x"]}, {"budget_exceeded": ["tool_calls"]},
                      {"agent_result": {"timed_out": True}},
                      {"agent_result": {"budget_metrics_missing": ["tool_calls"]}}):
            with self.subTest(**extra):
                self.setUp()
                (trial,), row, _ = self.batch(record(**extra))
                self.assertEqual((trial["state"], row["passed"]), ("incomplete", 0))

    @unittest.skipUnless(REPORT_COUNTS_FLAGS, "bench.report がまだ review_flags を集計しない")
    def test_recorded_review_flags_are_visible(self):
        _, row, text = self.batch(record("r1", review_flags=[{"rule": "probe", "path": "a.cpp"}]),
                                  record("r2", review_flags=[]))
        self.assertEqual((row["passed"], row["review_flagged"], row["review_checked"]), (2, 1, 2))
        self.assertIn("| ALG-001 | codex-work | 2 / 2 | 2 / 2 | 1 / 2 |\n", text)


if __name__ == "__main__":
    unittest.main()
