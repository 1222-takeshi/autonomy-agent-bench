"""条件の違う run を bench.report が 1 つの合格率に合算しないことを固定する。"""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import bench.report as report

BASE = {
    "image": "sha256:" + "1" * 64,
    "bundle_sha256": "b" * 64,
    "grader_tests_sha256": "c" * 64,
    "package": "pkg",
    "limits": {"wall_seconds": 1800, "output_tokens": 50000, "tool_calls": 200},
}
CHANGED = {
    "image": "sha256:" + "2" * 64,
    "bundle_sha256": "d" * 64,
    "grader_tests_sha256": "e" * 64,
    "package": "other",
    "limits": {"wall_seconds": 3600, "output_tokens": 50000, "tool_calls": 200},
}


class ConditionCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runs = Path(tmp.name)
        self.count = 0

    def add(self, status="pass", scoring=5, verify_file="ok", drop=(), sandbox=None, case="A",
            **changes):
        """run.json を 1 件書く。scoring が None なら採点記録なしの試行。"""
        self.count += 1
        run_id = "r%02d" % self.count
        run_dir = self.runs / case / run_id
        run_dir.mkdir(parents=True)
        record = {"schema_version": 1, "run_id": run_id, "case_id": case, "status": status,
                  "graded": True, "agent": {"name": "alpha"}, "duration_seconds": 60,
                  "verify": None, **BASE, **changes}
        if sandbox is not None:
            record["agent"]["sandbox"] = sandbox
        for key in drop:
            del record[key]
        if scoring is not None:
            saved = {"status": status}
            if scoring != "absent":
                saved["scoring_version"] = scoring
            content = json.dumps(saved).encode()
            record["verify"] = {"record_sha256": hashlib.sha256(content).hexdigest()}
            if verify_file == "ok":
                (run_dir / "verify.json").write_bytes(content)
            elif verify_file == "tampered":
                (run_dir / "verify.json").write_bytes(content + b" ")
            elif verify_file == "symlink":
                (self.runs / "outside.json").write_bytes(content)
                (run_dir / "verify.json").symlink_to(self.runs / "outside.json")
        (run_dir / "run.json").write_text(json.dumps(record), encoding="utf-8")

    def rows(self):
        return report.summarize(report.load_runs(self.runs))

    def markdown(self):
        return report.to_markdown(self.rows())

    def tallies(self, field):
        return sorted(((row[field], row["pass"], row["scored"]) for row in self.rows()), key=repr)


class SplitTests(ConditionCase):
    def test_each_run_json_condition_splits_the_row(self):
        for field, value in CHANGED.items():
            with self.subTest(field=field):
                self.setUp()
                self.add("pass")
                self.add("task_fail", **{field: value})
                self.assertEqual(len(self.rows()), 2)
                self.assertEqual(self.tallies(field),
                                 sorted([(BASE[field], 1, 1), (value, 0, 1)], key=repr))

    def test_scoring_version_splits_the_row(self):
        self.add("pass", scoring=4)
        self.add("task_fail", scoring=5)
        self.assertEqual(self.tallies("scoring_version"), [(4, 1, 1), (5, 0, 1)])

    def test_verify_record_without_a_version_is_version_one(self):
        self.add("pass", scoring="absent")
        self.add("pass", scoring=1)
        self.assertEqual(self.tallies("scoring_version"), [(1, 2, 2)])

    def test_identical_conditions_keep_one_row_and_the_same_table(self):
        self.add("pass")
        self.add("task_fail")
        (row,) = self.rows()
        self.assertEqual((row["pass"], row["scored"], row["pass_rate"]), (1, 2, 0.5))
        self.assertEqual({field: row[field] for field in BASE}, BASE)
        self.assertEqual(row["scoring_version"], 5)
        self.assertNotIn("conditions", self.markdown())


class UngradedTests(ConditionCase):
    def test_ungraded_runs_join_the_only_graded_version(self):
        self.add("pass")
        self.add("task_fail", scoring=None)
        self.add("invalid_submission", scoring=None)
        self.add("infra_error", scoring=None)
        (row,) = self.rows()
        self.assertEqual((row["scoring_version"], row["runs"], row["scored"], row["infra_error"]),
                         (5, 4, 3, 1))

    def test_ungraded_runs_are_not_guessed_between_two_versions(self):
        self.add("pass", scoring=4)
        self.add("pass", scoring=5)
        self.add("task_fail", scoring=None)
        self.assertEqual(self.tallies("scoring_version"), [(4, 1, 1), (5, 1, 1), (None, 0, 1)])
        self.assertIn("scoring=-", self.markdown())

    def test_ungraded_runs_stay_in_their_own_conditions(self):
        self.add("pass")
        self.add("task_fail", scoring=None, image=CHANGED["image"])
        self.assertEqual(self.tallies("scoring_version"), [(5, 1, 1), (None, 0, 1)])

    def test_unscored_runs_do_not_move_a_failure_out_of_the_pass_rate(self):
        for unscored in ({"status": "infra_error"}, {"status": "pass", "graded": False}):
            with self.subTest(unscored=unscored):
                self.setUp()
                self.add("pass")
                self.add("task_fail", scoring=None)
                self.add(scoring=4, **unscored)
                self.assertEqual(self.tallies("scoring_version"), [(4, 0, 0), (5, 1, 2)])

    def test_ungraded_runs_follow_an_unscored_version_when_no_scored_run_has_one(self):
        self.add("task_fail", scoring=None)
        self.add("infra_error")
        (row,) = self.rows()
        self.assertEqual((row["scoring_version"], row["runs"], row["scored"]), (5, 2, 1))

    def test_ungraded_runs_join_the_readable_version_beside_an_unreadable_one(self):
        self.add("pass")
        self.add("pass", verify_file="missing")
        self.add("invalid_submission", scoring=None)
        self.assertEqual(self.tallies("scoring_version"), [("unknown", 1, 1), (5, 1, 2)])

    def test_runs_without_an_agent_name_stay_in_one_row(self):
        self.add("pass", agent={}, scoring=4)
        self.add("pass", agent={}, scoring=5, image=CHANGED["image"])
        (row,) = self.rows()
        self.assertEqual((row["agent"], row["runs"], row["scoring_version"], row["image"]),
                         ("?", 2, None, None))

    def test_only_ungraded_runs_report_no_version_without_a_column(self):
        self.add("infra_error", scoring=None)
        (row,) = self.rows()
        self.assertIsNone(row["scoring_version"])
        self.assertEqual((row["scored"], row["pass_rate"]), (0, None))
        self.assertNotIn("conditions", self.markdown())


class UnreadableVerifyTests(ConditionCase):
    def test_unreadable_record_is_kept_apart_and_marked(self):
        for broken in ("missing", "tampered", "symlink"):
            with self.subTest(verify=broken):
                self.setUp()
                self.add("pass")
                self.add("pass", verify_file=broken)
                self.assertEqual(self.tallies("scoring_version"),
                                 [("unknown", 1, 1), (5, 1, 1)])
                self.assertIn("scoring=unknown", self.markdown())

    def test_malformed_version_is_unknown(self):
        for bad in ("5", True, 0, None, [5]):
            with self.subTest(version=bad):
                self.setUp()
                self.add("pass", scoring=bad if bad is not None else "null")
                self.assertEqual(self.tallies("scoring_version"), [("unknown", 1, 1)])

    def test_verify_record_that_is_not_an_object_is_unknown(self):
        self.add("pass")
        run_dir = self.runs / "A" / "r01"
        record = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        record["verify"] = {"record_sha256": hashlib.sha256(b"[5]").hexdigest()}
        (run_dir / "verify.json").write_bytes(b"[5]")
        (run_dir / "run.json").write_text(json.dumps(record), encoding="utf-8")
        self.assertEqual(self.tallies("scoring_version"), [("unknown", 1, 1)])

    def test_all_unreadable_runs_stay_in_one_marked_row(self):
        self.add("pass", verify_file="missing")
        self.add("task_fail", scoring=None)
        (row,) = self.rows()
        self.assertEqual((row["scoring_version"], row["pass"], row["scored"]), ("unknown", 1, 2))
        self.assertIn("scoring=unknown", self.markdown())


class MissingFieldTests(ConditionCase):
    def test_record_without_a_field_is_not_merged_into_a_known_value(self):
        for field in BASE:
            with self.subTest(field=field):
                self.setUp()
                self.add("pass")
                self.add("task_fail", drop=(field,))
                self.assertEqual(self.tallies(field),
                                 sorted([(BASE[field], 1, 1), (None, 0, 1)], key=repr))
                self.assertIn("=unrecorded", self.markdown())

    def test_uniformly_missing_fields_keep_one_row_and_no_column(self):
        self.add("pass", drop=tuple(BASE))
        self.add("task_fail", drop=tuple(BASE))
        (row,) = self.rows()
        self.assertEqual({field: row[field] for field in BASE}, dict.fromkeys(BASE))
        self.assertNotIn("conditions", self.markdown())

    def test_run_without_a_manifest_adds_no_column(self):
        self.add("pass")
        (self.runs / "A" / "empty").mkdir()
        self.assertNotIn("conditions", self.markdown())


    def test_malformed_values_are_reported_as_unrecorded(self):
        for field, value in (("image", 1), ("package", ["a"]), ("limits", "1800"),
                             ("limits", {"wall_seconds": "1800"})):
            with self.subTest(field=field, value=value):
                self.setUp()
                self.add("pass", **{field: value})
                (row,) = self.rows()
                self.assertIsNone(row[field])


class MarkdownTests(ConditionCase):
    def test_conditions_that_differ_only_between_cases_add_no_column(self):
        self.add("pass")
        self.add("pass", case="B", scoring=4, **CHANGED)
        self.assertEqual(len(self.rows()), 2)
        self.assertNotIn("conditions", self.markdown())

    def test_column_names_only_the_fields_that_differ(self):
        self.add("pass")
        self.add("task_fail", image=CHANGED["image"], limits=CHANGED["limits"])
        lines = self.markdown().splitlines()
        self.assertTrue(lines[0].endswith("| response model | conditions |"))
        self.assertTrue(lines[1].endswith("|---|---|"))
        self.assertEqual([line.split("|")[-2].strip() for line in lines[2:4]], [
            "image=111111111111 limits=wall:1800,out:50000,tools:200",
            "image=222222222222 limits=wall:3600,out:50000,tools:200",
        ])

    def test_column_follows_review_flags(self):
        self.add("pass", review_flags=[])
        self.add("pass", review_flags=[], package="other")
        lines = self.markdown().splitlines()
        self.assertTrue(lines[0].endswith("| review flags | conditions |"))
        self.assertTrue(lines[2].endswith("| 0/1 | package=other |"))

    def test_cell_cannot_add_columns_or_lines(self):
        self.add("pass")
        self.add("pass", package="a|b\nc")
        lines = self.markdown().splitlines()
        self.assertEqual(len(lines), 6)
        self.assertIn("a\\|b\\nc", self.markdown())


class VersionBorrowTests(ConditionCase):
    def test_infra_error_borrows_the_client_version_of_the_same_conditions(self):
        self.add("pass", sandbox={"client": "codex", "client_version": "1.0"})
        self.add("pass", sandbox={"client": "codex", "client_version": "2.0"},
                 image=CHANGED["image"])
        self.add("infra_error", scoring=None, sandbox={"client": "codex"},
                 image=CHANGED["image"])
        self.assertEqual(sorted((row["client_version"], row["runs"]) for row in self.rows()),
                         [("1.0", 1), ("2.0", 2)])


if __name__ == "__main__":
    unittest.main()
