import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bench.report import summarize
from scripts.build_dashboard import _write_report, build_html, load_results
from test_run import RunnerCase, make_tar

ROOT = Path(__file__).resolve().parents[1]


def row(case_id="ALG-001", **fields):
    return {
        "case_id": case_id, "agent": "example", "model": "requested",
        "response_model": "observed", "client": "example-client", "client_version": "1.0",
        "runs": 4, "scored": 3, "pass": 2, "median_minutes": 1.0,
        "median_input_tokens": 1000, "median_output_tokens": 500, **fields,
    }


class DashboardTests(unittest.TestCase):
    def test_model_metrics_pool_counts_and_show_coverage(self):
        rows = [row(), row("ALG-002", runs=2, scored=2, median_minutes=0.5,
                           median_input_tokens=None, **{"pass": 0})]
        html = build_html(rows, {"ALG-001": "Algorithm", "ALG-002": "Algorithm"})
        self.assertIn("40.0% · 2/5", html)
        self.assertIn("45.0 s", html)
        self.assertIn("2,250.0", html)
        self.assertIn("1/2 cases", html)
        self.assertIn("<td>1</td>", html)
        self.assertIn("observed", html)
        self.assertIn("requested", html)
        self.assertIn("example-client 1.0", html)

    def test_charts_and_configuration_identity(self):
        rows = [
            row(), row("INT-001"), row("FEAT-001"),
            row("INT-001", client_version="2.0", runs=3, **{"pass": 0}),
        ]
        html = build_html(rows, {"ALG-001": "Algorithm", "INT-001": "Integration"})
        self.assertEqual(html.count('<th scope="row">observed'), 2)
        self.assertIn("<svg", html)
        self.assertEqual(html.count('class="radar-series"'), 1)
        self.assertIn("<meter", html)
        self.assertIn("0.0% · 0/3", html)
        self.assertIn("Unscored", html)
        self.assertIn("FEAT-001", html)
        self.assertIn("—", html)

    def test_requested_identity_and_radar_labels(self):
        rows = [row(case, client_version=str(version))
                for version in range(1, 8) for case in ("A", "B", "C")]
        rows.append(row("A", model=None, client_version="1"))
        html = build_html(rows)
        self.assertIn("Requested model unrecorded", html)
        self.assertIn("example-client 7 · C", html)
        self.assertIn("stroke-dasharray:6 3", html)

    def test_unscored_and_zero_usage(self):
        html = build_html([
            row(scored=0, **{"pass": 0}),
            row("FEAT-001", median_minutes=0, median_input_tokens=0, median_output_tokens=0),
        ])
        self.assertIn("66.7% · 2/3", html)
        self.assertIn("0.0 s", html)
        self.assertIn("<td>0.0 <small>1/1 cases</small></td>", html)
        self.assertNotIn("<svg", html)
        self.assertIn("No results", build_html(load_results("no runs\n")))
        self.assertEqual(load_results("[]"), [])

    def test_tokens_include_failed_attempts_and_require_both_medians(self):
        html = build_html([
            row(median_input_tokens=100, median_output_tokens=50),
            row("ALG-002", median_input_tokens=100, median_output_tokens=50, **{"pass": 0}),
            row("INT-001", median_input_tokens=None, **{"pass": 3}),
        ])
        self.assertIn("55.6% · 5/9", html)
        self.assertIn("<td>450.0 <small>2/3 cases</small></td>", html)

    def test_blank_identity_fields_from_bench_report(self):
        record = {
            "agent": {"name": " ", "info": {"model": ""}, "sandbox": {"client": " ", "client_version": " "}},
        }
        rows = summarize([
            {"case_id": "ALG-001", "agent": " ", "complete": True, "status": "pass", "record": record},
        ])
        html = build_html(rows)
        self.assertIn("100.0% · 1/1", html)
        self.assertIn("Unknown model", html)
        self.assertIn("Unnamed agent", html)

    def test_validates_invalid_or_duplicate_rows(self):
        for rows in ([row(scored=True)], [row(runs=2)], [row(**{"pass": 4})],
                     [row(median_minutes=-1)], [row(median_output_tokens=1.5)],
                     [row(median_minutes=float("inf"))], [row(), row()], [42], {}):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                build_html(rows)
        for source in ("{", "[NaN]", "[null]", '{"runs":[]}'):
            with self.subTest(source=source), self.assertRaises(ValueError):
                load_results(source)

    def test_escapes_labels_and_discards_unrelated_fields(self):
        payload = '<img src="https://example.invalid/data" onerror="boom">'
        html = build_html([row(category=payload, response_model=payload, argv=["private-argv"])],
                          note=payload)
        self.assertIn("&lt;img", html)
        for forbidden in ("<img", "<script", "<link", "private-argv"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, html)

    def test_write_failure_preserves_previous_report(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "report.html"
            output.write_bytes(b"previous")
            with patch("scripts.build_dashboard.Path.replace", side_effect=OSError("output unavailable")):
                with self.assertRaises(OSError):
                    _write_report(output, b"new")
            self.assertEqual(output.read_bytes(), b"previous")
            self.assertEqual(list(output.parent.iterdir()), [output])

    def test_cli_and_reproducible_sample(self):
        fixture = ROOT / "docs" / "dashboard-sample.json"
        with TemporaryDirectory() as directory:
            output = Path(directory) / "report.html"
            command = [
                sys.executable, str(ROOT / "scripts" / "build_dashboard.py"),
                "--input", str(fixture), "--catalog", str(ROOT / "cases" / "catalog.json"),
                "--out", str(output), "--note", "Illustrative data for two example configurations.",
            ]
            subprocess.run(command, cwd=directory, check=True, capture_output=True)
            self.assertEqual(output.read_bytes(), fixture.with_suffix(".html").read_bytes())
            bad = Path(directory) / "invalid.json"
            bad.write_text(json.dumps([row(scored=-1)]), encoding="utf-8")
            command[3] = str(bad)
            previous = output.read_bytes()
            result = subprocess.run(command, cwd=directory, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"scored", result.stderr)
            self.assertEqual(output.read_bytes(), previous)
            command[3] = str(output)
            result = subprocess.run(command, cwd=directory, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"input", result.stderr)
            self.assertEqual(output.read_bytes(), previous)


class LocalPipelineTests(RunnerCase):
    def verify_cmd(self):
        # 採点側で候補の実装を実行し、3入力の結果を記録する。
        grader = """
import argparse
import json
import runpy
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--workspace", type=Path)
parser.add_argument("--out", type=Path)
args, _ = parser.parse_known_args()
square = runpy.run_path(str(args.workspace / "src/pkg/src/solution.py"))["square"]
examples = [(-3, 9), (0, 0), (10, 100)]
failures = sum(square(x) != expected for x, expected in examples)
status = "task_fail" if failures else "pass"
record = {"status": status, "phase": "test", "counts": {"tests": len(examples), "failures": failures}}
args.out.write_text(json.dumps(record), encoding="utf-8")
raise SystemExit(bool(failures))
"""
        return json.dumps([sys.executable, "-c", grader])

    def test_outputs_from_two_locally_graded_controls(self):
        make_tar(self.bundle, {
            "TASK.md": "Implement square(x).\n",
            "src/pkg/src/solution.py": "def square(x):\n    return x + x\n",
        })
        self.write_catalog()
        controls = (
            ("fixed", "from pathlib import Path; Path('src/pkg/src/solution.py').write_text("
                      "'def square(x):\\n    return x * x\\n')", 0, 0),
            ("baseline", "pass", 1, 2),
        )
        for name, command, code, failures in controls:
            agent = self.tmp / f"{name}.json"
            agent.write_text(json.dumps({
                "name": name, "argv": [sys.executable, "-c", command], "info": {"model": name},
            }), encoding="utf-8")
            self.assertEqual(self.cli(agent=agent, run_id=name), code, self.err)
            self.assertEqual(self.record()["verify"]["counts"], {"tests": 3, "failures": failures})

        report = subprocess.run(
            [sys.executable, "-m", "bench.report", "--runs-dir", str(self.runs), "--format", "json"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
        html = build_html(load_results(report.stdout))
        self.assertIn("100.0% · 1/1", html)
        self.assertIn("0.0% · 0/1", html)
        self.assertIn("— <small>0/1 cases</small>", html)
