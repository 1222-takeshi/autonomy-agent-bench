"""Pins the bench.catalog command-line entry point (exit codes, stdout, stderr)."""
import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bench.catalog import main, validate

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / "cases/catalog.json").read_text(encoding="utf-8"))
READY_LINE = "validated 4 cases (4 ready); metadata only, execution not checked\n"


def draft_document():
    """One draft case derived from the shipped catalog; independent of its current status."""
    case = copy.deepcopy(CATALOG["cases"][0])
    case.update(status="draft", limits=None, editable_paths=[])
    case["source"].update(revision=None, kind="candidate", license=None)
    for section in ("runtime", "artifacts", "controls"):
        case[section] = dict.fromkeys(case[section])
    return {"schema_version": 1, "cases": [case]}


def run_main(argv):
    """Call main() with a fake argv; return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(sys, "argv", ["bench.catalog", *argv]), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main()
        except SystemExit as exit_:
            code = exit_.code
    return code, out.getvalue(), err.getvalue()


class CatalogCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def write(self, document, name="catalog.json"):
        path = self.tmp / name
        path.write_text(document if isinstance(document, str) else json.dumps(document), encoding="utf-8")
        return str(path)

    def test_shipped_catalog_is_valid(self):
        self.assertEqual(run_main([str(ROOT / "cases/catalog.json")]), (0, READY_LINE, ""))

    def test_draft_catalog_counts_zero_ready(self):
        code, out, err = run_main([self.write(draft_document())])
        self.assertEqual((code, out, err), (0, "validated 1 cases (0 ready); metadata only, execution not checked\n", ""))

    def test_require_ready_fails_on_draft(self):
        code, out, err = run_main([self.write(draft_document()), "--require-ready"])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "cases[0].status (ready required) is invalid or incomplete\n")

    def test_require_ready_passes_on_ready_only_catalog(self):
        self.assertEqual(run_main([str(ROOT / "cases/catalog.json"), "--require-ready"]), (0, READY_LINE, ""))

    def test_invalid_catalog_reports_every_error_on_stderr(self):
        document = draft_document()
        document["cases"].append(copy.deepcopy(document["cases"][0]))
        document["cases"][0]["title"] = " "
        code, out, err = run_main([self.write(document)])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err.splitlines(), ["cases[0].title is invalid or incomplete", "cases[1].id (duplicate) is invalid or incomplete"])
        self.assertEqual(err.splitlines(), validate(document))

    def test_missing_file_is_reported_not_raised(self):
        code, out, err = run_main([str(self.tmp / "absent.json")])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("absent.json", err)
        self.assertEqual(len(err.splitlines()), 1)

    def test_malformed_json_is_reported_not_raised(self):
        code, out, err = run_main([self.write("{not json")])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("Expecting property name", err)

    def test_non_object_document_is_rejected(self):
        self.assertEqual(run_main([self.write("[]")]), (2, "", "catalog must be an object\n"))

    def test_non_string_id_is_invalid_and_not_a_duplicate(self):
        document = draft_document()
        document["cases"][0]["id"] = 7
        code, out, err = run_main([self.write(document)])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "cases[0].id is invalid or incomplete\n")

    def test_unhashable_id_is_invalid_without_crashing(self):
        document = draft_document()
        document["cases"][0]["id"] = ["ALG-001"]
        code, out, err = run_main([self.write(document)])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "cases[0].id is invalid or incomplete\n")

    def test_non_list_editable_paths_is_invalid(self):
        document = draft_document()
        document["cases"][0]["editable_paths"] = "src/a.py"
        code, out, err = run_main([self.write(document)])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "cases[0].editable_paths is invalid or incomplete\n")

    def test_missing_required_argument_exits_2_with_usage(self):
        code, out, err = run_main([])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("usage:", err)
        self.assertIn("the following arguments are required: catalog", err)

    def test_unknown_option_exits_2_with_usage(self):
        code, out, err = run_main([str(ROOT / "cases/catalog.json"), "--bogus"])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("unrecognized arguments: --bogus", err)

    def test_help_exits_0_and_lists_options(self):
        code, out, err = run_main(["--help"])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("--require-ready", out)

    def run_module(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", "bench.catalog", *args], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)

    def test_module_guard_success(self):
        result = self.run_module(str(ROOT / "cases/catalog.json"))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, READY_LINE, ""))

    def test_module_guard_failure_exit_code(self):
        result = self.run_module(self.write(draft_document()), "--require-ready")
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertEqual(result.stderr, "cases[0].status (ready required) is invalid or incomplete\n")


if __name__ == "__main__":
    unittest.main()
