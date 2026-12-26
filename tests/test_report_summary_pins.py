"""Pins how bench.report splits rows and fills the cells of its summary.

These are the choices that change a reported number without raising: which
field names the client, which runs may borrow a client version, when two
response models share a row, how medians are rounded, how zeros are shown and
how the filters match. Every input is a synthetic ``run.json`` in a temporary
directory; no model, container or network is involved. Cells are looked up by
header name so that adding a column does not move them.
"""
import json
import unittest

from test_report import ReportTestCase, make_record

SCORED = ("pass", "task_fail", "invalid_submission")


class PinCase(ReportTestCase):
    def add(self, run_id, status="pass", case="A", agent="alpha", seconds=60,
            sandbox=None, info=None, usage_value=None):
        record = make_record(case, run_id, agent, status, seconds, usage_value)
        if sandbox is not None:
            record["agent"]["sandbox"] = sandbox
        if info is not None:
            record["agent"]["info"] = info
        self.put(case, run_id, record)

    def only_row(self, case="A", agent="alpha"):
        return self.row(case, agent)

    def cells(self):
        """Markdown data rows as dicts keyed by header name."""
        code, out, err = self.run_main("--runs-dir", str(self.runs))
        self.assertEqual(code, 0, err)
        table = [line for line in out.splitlines() if line.startswith("|")]
        split = [[cell.strip() for cell in line.strip("|").split("|")] for line in table]
        return [dict(zip(split[0], values)) for values in split[2:]]


class ClientSourceTests(PinCase):
    def test_client_is_read_from_agent_info_when_the_sandbox_has_none(self):
        self.add("r1", info={"client": "codex"})
        self.assertEqual(self.only_row()["client"], "codex")

    def test_client_is_read_from_usage_as_the_last_resort(self):
        self.add("r1", usage_value={"client": "opencode"})
        self.assertEqual(self.only_row()["client"], "opencode")

    def test_sandbox_client_wins_over_info_and_usage(self):
        self.add("r1", sandbox={"client": "codex"}, info={"client": "opencode"},
                 usage_value={"client": "claude-code"})
        self.assertEqual(self.only_row()["client"], "codex")

    def test_info_client_wins_over_usage(self):
        self.add("r1", info={"client": "opencode"}, usage_value={"client": "claude-code"})
        self.assertEqual(self.only_row()["client"], "opencode")

    def test_empty_or_non_str_client_falls_through_to_the_next_source(self):
        for index, bad in enumerate(("", 5, None, ["codex"])):
            with self.subTest(client=bad):
                case = "c%d" % index
                self.add("r1", case=case, sandbox={"client": bad},
                         usage_value={"client": "opencode"})
                self.assertEqual(self.only_row(case)["client"], "opencode")


class ClientVersionTests(PinCase):
    def add_versioned(self, run_id, status="pass", version="1.0", client="codex", **kwargs):
        sandbox = {"client": client}
        if version is not None:
            sandbox["client_version"] = version
        self.add(run_id, status, sandbox=sandbox, **kwargs)

    def rows_of(self, case="A", agent="alpha", client="codex"):
        return [(row["client_version"], row["runs"], row["infra_error"]) for row in self.rows()
                if (row["case_id"], row["agent"], row["client"]) == (case, agent, client)]

    def test_scored_run_without_a_version_is_not_moved_into_the_only_version(self):
        for status in SCORED:
            with self.subTest(status=status):
                self.add_versioned("r1", case=status)
                self.add_versioned("r2", status, version=None, case=status)
                self.assertEqual(self.rows_of(status), [(None, 1, 0), ("1.0", 1, 0)])

    def test_incomplete_run_without_a_version_is_not_moved(self):
        self.add_versioned("r1")
        self.add_versioned("r2", "unknown-status", version=None)
        rows = [(row["client_version"], row["runs"], row["incomplete"]) for row in self.rows()]
        self.assertEqual(rows, [(None, 1, 1), ("1.0", 1, 0)])

    def test_version_is_not_borrowed_from_another_case_agent_or_client(self):
        others = {"case": {"case": "other"}, "agent": {"agent": "beta"},
                  "client": {"client": "opencode"}}
        for dimension, other in others.items():
            with self.subTest(differs_in=dimension):
                case = "target_" + dimension
                self.add_versioned("r1", "infra_error", version=None, case=case)
                self.add_versioned("r2", **{"case": case, **other})
                self.assertEqual(self.rows_of(case), [(None, 1, 1)])

    def test_other_configurations_do_not_block_borrowing_the_own_version(self):
        self.add_versioned("r1", "infra_error", version=None)
        self.add_versioned("r2", version="1.0")
        self.add_versioned("r3", version="2.0", case="other")
        self.add_versioned("r4", version="3.0", agent="beta")
        self.add_versioned("r5", version="4.0", client="opencode")
        self.assertEqual(self.rows_of(), [("1.0", 2, 1)])

    def test_version_is_not_borrowed_when_the_configuration_has_several(self):
        self.add_versioned("r1", version="1.0")
        self.add_versioned("r2", version="2.0")
        self.add_versioned("r3", "infra_error", version=None)
        self.assertEqual(self.rows_of(), [(None, 1, 1), ("1.0", 1, 0), ("2.0", 1, 0)])

    def test_non_str_client_version_is_reported_as_unrecorded(self):
        for index, bad in enumerate((174, 1.5, ["1.0"], {"v": "1.0"})):
            with self.subTest(version=bad):
                case = "v%d" % index
                self.add_versioned("r1", version=bad, case=case)
                self.assertIsNone(self.only_row(case)["client_version"])
        self.assertEqual({row["client"] for row in self.cells()}, {"codex"})


class ResponseModelTests(PinCase):
    def test_blank_or_non_str_response_model_joins_the_unrecorded_row(self):
        for index, sandbox in enumerate(({"response_model": ""}, {"response_model": "  \t"},
                                         {"response_model": None}, {"response_model": 5}, {})):
            self.add("r%d" % index, sandbox=sandbox)
        row = self.only_row()
        self.assertEqual((row["response_model"], row["runs"]), (None, 5))

    def test_response_models_differing_only_in_case_stay_separate(self):
        self.add("r1", sandbox={"response_model": "Served"})
        self.add("r2", "task_fail", sandbox={"response_model": "served"})
        self.assertEqual([(row["response_model"], row["pass"], row["scored"]) for row in self.rows()],
                         [("Served", 1, 1), ("served", 0, 1)])


class RequestedModelTests(PinCase):
    def test_launcher_model_wins_over_the_model_the_agent_reports(self):
        self.add("r1", sandbox={"model": "launched"}, info={"model": "self-reported"})
        self.assertEqual(self.only_row()["model"], "launched")


class TokenRoundingTests(PinCase):
    def test_half_token_median_uses_round_not_truncation_or_ceiling(self):
        keys = ("output_tokens", "input_tokens", "cache_read_input_tokens", "tool_calls")
        for case, low, expected in (("up", 3, 4), ("down", 4, 4)):
            with self.subTest(median=low + 0.5):
                self.add("r1", case=case, usage_value={key: low for key in keys})
                self.add("r2", case=case, usage_value={key: low + 1 for key in keys})
                row = self.only_row(case)
                for key in keys:
                    self.assertEqual(row["median_" + key], expected, key)


class CellTests(PinCase):
    def test_no_passes_is_shown_as_a_zero_rate_not_a_dash(self):
        for index, status in enumerate(("task_fail", "task_fail", "invalid_submission")):
            self.add("r%d" % index, status)
        (cells,) = self.cells()
        self.assertEqual((cells["pass"], cells["pass rate"]), ("0", "0/3 (0%)"))

    def test_zero_median_duration_is_shown_as_zero_not_a_dash(self):
        self.add("r1", seconds=0)
        (cells,) = self.cells()
        self.assertEqual(cells["median min"], "0.0")

    def test_half_percent_pass_rate_is_rounded_to_even(self):
        for index in range(8):
            self.add("r%d" % index, "pass" if index == 0 else "task_fail")
        (cells,) = self.cells()
        self.assertEqual(cells["pass rate"], "1/8 (12%)")


class FilterTests(PinCase):
    def filtered(self, *argv):
        code, out, err = self.run_main("--runs-dir", str(self.runs), "--format", "json", *argv)
        self.assertEqual(code, 0, err)
        if out == "no runs\n":
            return []
        return [(row["case_id"], row["agent"]) for row in json.loads(out)]

    def test_case_and_agent_filters_match_the_whole_name(self):
        self.add("r1", case="ALG-001", agent="alpha")
        self.add("r1", case="ALG-001-v2", agent="alpha-128k")
        self.assertEqual(self.filtered("--case", "ALG-001"), [("ALG-001", "alpha")])
        self.assertEqual(self.filtered("--agent", "alpha"), [("ALG-001", "alpha")])
        self.assertEqual(self.filtered("--case", "ALG"), [])
        self.assertEqual(self.filtered("--agent", "128k"), [])
        self.assertEqual(self.filtered("--case", "001"), [])
        self.assertEqual(self.filtered("--case", "alg-001"), [])
        self.assertEqual(self.filtered("--agent", "ALPHA"), [])


if __name__ == "__main__":
    unittest.main()
