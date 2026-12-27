"""Pins which saved run records bench.report refuses to count.

A run is held as incomplete when its run.json differs from run.json.sha256, sits
in a directory other than the one it names, or claims a pass that the runner
never produces (ungraded, with violations or over budget). Every record is
synthetic or written by the runner with a fake agent and grader; no model,
container or network is involved.
"""
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import bench.report as report
from test_run import RunnerCase

COPIED_RUN = "run_id does not match the directory name"
OTHER_CASE = "case_id does not match the directory name"
BAD_CHECKSUM = "run.json.sha256 does not match run.json"
UNGRADED = "pass without graded=true"
VIOLATIONS = "pass with violations"
OVER_BUDGET = "pass with budget_exceeded"
ABSENT = object()


def manifest(**changes):
    record = {"schema_version": 1, "run_id": "r1", "case_id": "ALG-001", "status": "pass",
              "graded": True, "agent": {"name": "a"}, "violations": [], "budget_exceeded": []}
    record.update(changes)
    return {key: value for key, value in record.items() if value is not ABSENT}


def checksum_line(data, name="run.json"):
    return f"{hashlib.sha256(data).hexdigest()}  {name}\n".encode()


class IntegrityCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name)
        self.runs = self.tmp / "runs"
        self.runs.mkdir()

    def put(self, record, run_id="r1", case="ALG-001", checksum=True):
        """Write a run directory the way the runner does; ``checksum`` may be
        True (matching), False (no file) or the exact bytes of the file."""
        run_dir = self.runs / case / run_id
        run_dir.mkdir(parents=True)
        data = json.dumps(record).encode()
        (run_dir / "run.json").write_bytes(data)
        if checksum is True:
            checksum = checksum_line(data)
        if checksum is not False:
            (run_dir / "run.json.sha256").write_bytes(checksum)
        return run_dir

    def loaded(self, record, **kwargs):
        self.put(record, **kwargs)
        (run,) = report.load_runs(self.runs)
        return run

    def assert_held(self, run, note):
        self.assertEqual((run["complete"], run["status"], run["note"]), (False, None, note))

    def assert_counted(self, run, status="pass"):
        self.assertEqual((run["complete"], run["status"], run["note"]), (True, status, ""))

    def fresh(self):
        self.setUp()


class DirectoryNameTests(IntegrityCase):
    def test_a_copied_run_directory_is_counted_once(self):
        self.put(manifest())
        self.put(manifest(), run_id="r1-copy")
        runs = report.load_runs(self.runs)
        self.assert_counted(runs[0])
        self.assert_held(runs[1], COPIED_RUN)
        (row,) = report.summarize(runs)
        self.assertEqual((row["runs"], row["pass"], row["scored"], row["incomplete"]), (2, 1, 1, 1))

    def test_a_run_under_another_case_is_held(self):
        self.assert_held(self.loaded(manifest(), case="ALG-002"), OTHER_CASE)

    def test_a_missing_or_non_string_identity_is_held(self):
        for changes, note in (({"run_id": ABSENT}, COPIED_RUN), ({"run_id": 1}, COPIED_RUN),
                              ({"case_id": ABSENT}, OTHER_CASE), ({"case_id": None}, OTHER_CASE)):
            with self.subTest(changes=changes):
                self.fresh()
                self.assert_held(self.loaded(manifest(**changes)), note)

    def test_identity_is_required_for_every_status(self):
        for status in report.STATUSES:
            with self.subTest(status=status):
                self.fresh()
                self.assert_held(self.loaded(manifest(status=status), run_id="other"), COPIED_RUN)


class ChecksumTests(IntegrityCase):
    def test_a_matching_checksum_is_counted(self):
        self.assert_counted(self.loaded(manifest()))

    def test_a_record_rewritten_after_publication_is_held(self):
        run_dir = self.put(manifest(status="task_fail"))
        (run_dir / "run.json").write_text(json.dumps(manifest()), encoding="utf-8")
        (run,) = report.load_runs(self.runs)
        self.assert_held(run, BAD_CHECKSUM)
        self.assertEqual(run["agent"], "a")

    def test_a_malformed_checksum_file_is_held(self):
        data = json.dumps(manifest()).encode()
        digest = hashlib.sha256(data).hexdigest().encode()
        for name, content in (("empty", b""), ("digest only", digest),
                              ("other file", checksum_line(data, "verify.json")),
                              ("extra line", checksum_line(data) * 2),
                              ("not utf-8", b"\xff\xfe")):
            with self.subTest(name):
                self.fresh()
                self.assert_held(self.loaded(manifest(), checksum=content), BAD_CHECKSUM)

    def test_a_checksum_that_is_not_a_regular_file_is_held(self):
        target = self.tmp / "elsewhere.sha256"
        target.write_bytes(checksum_line(json.dumps(manifest()).encode()))
        run_dir = self.put(manifest(), checksum=False)
        (run_dir / "run.json.sha256").symlink_to(target)
        (run,) = report.load_runs(self.runs)
        self.assert_held(run, BAD_CHECKSUM)
        (run_dir / "run.json.sha256").rename(self.tmp / "moved-link")
        (run_dir / "run.json.sha256").mkdir()
        (run,) = report.load_runs(self.runs)
        self.assert_held(run, BAD_CHECKSUM)

    def test_a_record_from_before_the_checksum_existed_is_still_counted(self):
        # run.json.sha256 は後から追加したので、無い記録は従来どおり数える。
        for status in report.STATUSES:
            with self.subTest(status=status):
                self.fresh()
                self.assert_counted(self.loaded(manifest(status=status), checksum=False), status)


class PassClaimTests(IntegrityCase):
    def check(self, note, key, values):
        for checksum in (True, False):
            for value in values:
                with self.subTest(value=value, checksum=checksum):
                    self.fresh()
                    self.assert_held(self.loaded(manifest(**{key: value}), checksum=checksum), note)

    def test_an_ungraded_pass_is_held(self):
        self.check(UNGRADED, "graded", (False, None, 1, "true", ABSENT))

    def test_a_pass_with_violations_is_held(self):
        self.check(VIOLATIONS, "violations", (["src/x"], {"path": "src/x"}, "src/x", False, 0))

    def test_an_over_budget_pass_is_held(self):
        self.check(OVER_BUDGET, "budget_exceeded", (["output_tokens"], "output_tokens", True, 0))

    def test_a_pass_without_any_recorded_violation_or_excess_is_counted(self):
        for value in ([], None, ABSENT):
            with self.subTest(value=value):
                self.fresh()
                self.assert_counted(self.loaded(manifest(violations=value, budget_exceeded=value)))

    def test_other_statuses_keep_their_ungraded_violating_or_over_budget_records(self):
        for status in ("task_fail", "invalid_submission", "infra_error"):
            with self.subTest(status=status):
                self.fresh()
                record = manifest(status=status, graded=False, violations=["src/x"],
                                  budget_exceeded=["tool_calls"])
                self.assert_counted(self.loaded(record), status)


class NoteOutputTests(IntegrityCase):
    def main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = report.main(["--runs-dir", str(self.runs), *argv])
        self.assertEqual(code, 0)
        return out.getvalue(), err.getvalue()

    def test_the_reason_for_each_held_run_goes_to_stderr_only(self):
        self.put(manifest())
        self.put(manifest(), run_id="r1-copy")
        out, err = self.main("--format", "json")
        self.assertEqual(err, "incomplete: ALG-001/r1-copy: " + COPIED_RUN + "\n")
        self.assertEqual([row["incomplete"] for row in json.loads(out)], [1])
        self.assertNotIn(str(self.tmp), out + err)

    def test_notes_follow_the_case_and_agent_filters(self):
        self.put(manifest(graded=False))
        self.put(manifest(case_id="ALG-002", graded=False, agent={"name": "b"}), case="ALG-002")
        for argv in (("--case", "ALG-002"), ("--agent", "b")):
            with self.subTest(argv=argv):
                self.assertEqual(self.main(*argv)[1], "incomplete: ALG-002/r1: " + UNGRADED + "\n")

    def test_a_directory_name_cannot_forge_a_second_line(self):
        self.put(manifest(), run_id="x\nincomplete: y")
        err = self.main()[1]
        self.assertEqual(err.count("\n"), 1)

    def test_counted_and_already_incomplete_runs_write_nothing_to_stderr(self):
        self.put(manifest())
        self.put(manifest(run_id="bad", status="maybe"), run_id="bad")
        (self.runs / "ALG-001" / "empty").mkdir()
        self.assertEqual(self.main()[1], "")


class RunnerRecordTests(RunnerCase):
    """Records written by the runner itself must all stay counted."""

    def test_runner_records_of_each_outcome_are_counted(self):
        self.assertEqual(self.cli("fixer", run_id="pass"), 0)
        self.assertEqual(self.cli("noop", run_id="fail", verify_mode="task_fail"), 1)
        self.assertEqual(self.cli("sandbox_start_failed", run_id="infra"), 3)
        runs = report.load_runs(self.runs)
        self.assertEqual({run["run_id"]: (run["status"], run["note"]) for run in runs},
                         {"pass": ("pass", ""), "fail": ("task_fail", ""),
                          "infra": ("infra_error", "")})


if __name__ == "__main__":
    unittest.main()
