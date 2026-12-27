"""Pins the incomplete-record reasons, empty-input results and entry point of bench.report.

Every input is a synthetic run directory built in a temporary directory; no
model, container or network is involved. ``test_report`` only asserts that an
incomplete run carries *some* note, so the exact reason strings, the ``"?"``
agent fallback and the empty results are fixed here.
"""
import contextlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bench.report as report

ROOT = Path(__file__).resolve().parents[1]
NOT_A_MANIFEST = "record is not a manifest"
BAD_SCHEMA = "unsupported schema_version"
BAD_AGENT = "agent name missing or empty"
BAD_STATUS = "unknown status"


def record(**changes):
    doc = {"schema_version": 1, "status": "pass", "agent": {"name": "alpha"}}
    doc.update(changes)
    return doc


class ReportErrorCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name)
        self.runs = self.tmp / "runs"
        self.runs.mkdir()

    def put(self, run_id, doc=None, raw=None, case="CASE"):
        run_dir = self.runs / case / run_id
        run_dir.mkdir(parents=True)
        if doc is not None:
            raw = json.dumps(doc)
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if raw is not None:
            (run_dir / "run.json").write_bytes(raw)
        return run_dir

    def only_run(self):
        (run,) = report.load_runs(self.runs)
        return run


class AgentNameTests(unittest.TestCase):
    def test_a_non_empty_string_name_is_returned(self):
        self.assertEqual(report._agent_name(record()), "alpha")
        self.assertEqual(report._agent_name({"agent": {"name": "a|b"}}), "a|b")

    def test_everything_else_falls_back_to_a_question_mark(self):
        cases = [None, [], "alpha", 7, {}, {"agent": None}, {"agent": "alpha"}, {"agent": ["alpha"]},
                 {"agent": {}}, {"agent": {"name": ""}}, {"agent": {"name": None}}, {"agent": {"name": 5}},
                 {"agent": {"name": ["alpha"]}}, {"agent": {"nom": "alpha"}}]
        for case in cases:
            with self.subTest(record=case):
                self.assertEqual(report._agent_name(case), "?")


class CompletenessNoteTests(unittest.TestCase):
    def test_a_complete_record_has_no_note(self):
        for status in ("pass", "task_fail", "invalid_submission", "infra_error"):
            with self.subTest(status=status):
                self.assertIsNone(report._completeness_note(record(status=status)))

    def test_a_record_that_is_not_a_dict_is_not_a_manifest(self):
        for case in (None, [], [record()], "{}", 1, True):
            with self.subTest(record=case):
                self.assertEqual(report._completeness_note(case), NOT_A_MANIFEST)

    def test_a_missing_or_foreign_schema_version_is_unsupported(self):
        good = record()
        del good["schema_version"]
        for case in (good, record(schema_version=2), record(schema_version=0), record(schema_version="1"),
                     record(schema_version=None), record(schema_version=[1])):
            with self.subTest(schema_version=case.get("schema_version", "<absent>")):
                self.assertEqual(report._completeness_note(case), BAD_SCHEMA)
        self.assertEqual(report._completeness_note({}), BAD_SCHEMA)

    def test_the_schema_check_comes_before_the_agent_and_status_checks(self):
        self.assertEqual(report._completeness_note({"schema_version": 2, "agent": None, "status": "?"}), BAD_SCHEMA)

    def test_a_bad_agent_name_is_reported_before_a_bad_status(self):
        for agent in (None, "alpha", {}, {"name": ""}, {"name": 3}):
            with self.subTest(agent=agent):
                self.assertEqual(report._completeness_note(record(agent=agent, status="maybe")), BAD_AGENT)

    def test_a_status_outside_the_known_set_is_unknown(self):
        for status in ("maybe", "", None, "PASS", ["pass"], 0):
            with self.subTest(status=status):
                self.assertEqual(report._completeness_note(record(status=status)), BAD_STATUS)
        without = record()
        del without["status"]
        self.assertEqual(report._completeness_note(without), BAD_STATUS)


class LoadRunsInputTests(ReportErrorCase):
    def test_a_runs_dir_that_does_not_exist_or_is_a_file_has_no_runs(self):
        plain = self.tmp / "plain-file"
        plain.write_text("x", encoding="utf-8")
        for path in (self.tmp / "absent", plain):
            with self.subTest(path=path.name):
                self.assertEqual(report.load_runs(path), [])
        self.assertEqual(report.summarize([]), [])

    def test_an_incomplete_run_carries_the_exact_reason_and_fallback_fields(self):
        self.put("missing")
        self.put("not-json", raw="{broken")
        self.put("bad-utf8", raw=b"\xff\xfe{}")
        self.put("a-list", raw="[1]")
        self.put("no-version", doc={"status": "pass", "agent": {"name": "alpha"}})
        self.put("v2", doc=record(schema_version=2))
        runs = {run["run_id"]: run for run in report.load_runs(self.runs)}
        expected = {"missing": "run.json is missing", "not-json": "run.json could not be parsed",
                    "bad-utf8": "run.json could not be parsed", "a-list": BAD_SCHEMA,
                    "no-version": BAD_SCHEMA, "v2": BAD_SCHEMA}
        self.assertEqual({run_id: run["note"] for run_id, run in runs.items()}, expected)
        for run_id, run in runs.items():
            with self.subTest(run_id):
                self.assertEqual((run["agent"], run["status"], run["complete"], run["record"]),
                                 ("?", None, False, None))

    def test_a_run_json_that_is_a_symlink_or_a_directory_counts_as_missing(self):
        target = self.tmp / "elsewhere.json"
        target.write_text(json.dumps(record()), encoding="utf-8")
        link_dir = self.put("linked")
        os.symlink(target, link_dir / "run.json")
        self.put("dir-run-json").joinpath("run.json").mkdir()
        runs = {run["run_id"]: run for run in report.load_runs(self.runs)}
        self.assertEqual({k: v["note"] for k, v in runs.items()},
                         {"linked": "run.json is missing", "dir-run-json": "run.json is missing"})

    def test_a_run_json_that_cannot_be_read_counts_as_unparseable(self):
        self.put("denied", doc=record())
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError(13, "denied")):
            run = self.only_run()
        self.assertEqual((run["note"], run["agent"], run["complete"], run["record"]),
                         ("run.json could not be parsed", "?", False, None))

    def test_a_manifest_with_a_bad_agent_name_keeps_its_record_but_not_its_status(self):
        for index, agent in enumerate((None, "alpha", {}, {"name": ""}, {"name": 3})):
            self.put("r%d" % index, doc=record(agent=agent))
        runs = report.load_runs(self.runs)
        self.assertEqual([run["run_id"] for run in runs], ["r0", "r1", "r2", "r3", "r4"])
        for run in runs:
            with self.subTest(run=run["run_id"]):
                self.assertEqual((run["note"], run["agent"], run["status"], run["complete"]),
                                 (BAD_AGENT, "?", None, False))
                self.assertEqual(run["record"]["status"], "pass")

    def test_a_manifest_with_an_unknown_status_keeps_its_agent_name(self):
        self.put("r1", doc=record(status="maybe"))
        run = self.only_run()
        self.assertEqual((run["note"], run["agent"], run["status"], run["complete"]), (BAD_STATUS, "alpha", None, False))

    def test_a_complete_manifest_has_an_empty_note(self):
        doc = record(run_id="r1", case_id="CASE", graded=True)
        self.put("r1", doc=doc)
        run = self.only_run()
        self.assertEqual((run["note"], run["agent"], run["status"], run["complete"]), ("", "alpha", "pass", True))
        self.assertEqual(run["record"], doc)


class ModuleEntryTests(ReportErrorCase):
    def run_module(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", "bench.report", *args], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)

    def run_guard(self, *args):
        # coverage does not follow a subprocess, so the guard also runs in-process
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", ["bench.report", *args]), mock.patch.dict(sys.modules), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            sys.modules.pop("bench.report")
            with self.assertRaises(SystemExit) as caught:
                runpy.run_module("bench.report", run_name="__main__")
        return caught.exception.code, out.getvalue(), err.getvalue()

    def test_module_guard_exits_2_when_the_runs_dir_is_absent(self):
        absent = self.tmp / "absent"
        result = self.run_module("--runs-dir", str(absent))
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertEqual(result.stderr, "runs dir does not exist: " + str(absent) + "\n")
        self.assertEqual(self.run_guard("--runs-dir", str(absent)),
                         (2, "", "runs dir does not exist: " + str(absent) + "\n"))

    def test_module_guard_exits_2_when_the_runs_dir_is_a_file(self):
        plain = self.tmp / "plain-file"
        plain.write_text("x", encoding="utf-8")
        self.assertEqual(self.run_guard("--runs-dir", str(plain)),
                         (2, "", "runs dir does not exist: " + str(plain) + "\n"))

    def test_module_guard_exits_0_and_prints_no_runs_for_an_empty_runs_dir(self):
        result = self.run_module("--runs-dir", str(self.runs))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "no runs\n", ""))
        self.assertEqual(self.run_guard("--runs-dir", str(self.runs), "--format", "json"), (0, "no runs\n", ""))

    def test_module_guard_reports_a_filter_that_matches_nothing_as_no_runs(self):
        self.put("r1", doc=record())
        code, out, err = self.run_guard("--runs-dir", str(self.runs), "--case", "OTHER")
        self.assertEqual((code, out, err), (0, "no runs\n", ""))


if __name__ == "__main__":
    unittest.main()
