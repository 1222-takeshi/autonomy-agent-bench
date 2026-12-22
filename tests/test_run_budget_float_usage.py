import unittest

import bench.run as run


class BudgetExceededFloatUsageTest(unittest.TestCase):
    def test_ac01_finite_float_over_limit_is_exceeded(self):
        limits = {"output_tokens": 128000, "tool_calls": 200}
        self.assertEqual(
            run.budget_exceeded({"output_tokens": 500000.0, "tool_calls": 1e9}, limits),
            ["output_tokens", "tool_calls"],
        )
        self.assertEqual(
            run.budget_exceeded({"output_tokens": 100.0, "tool_calls": 200.5}, limits),
            ["tool_calls"],
        )
        self.assertEqual(
            run.budget_exceeded({"output_tokens_observed": 128000.5, "tool_calls": 10}, limits),
            ["output_tokens"],
        )

    def test_ac02_inf_is_exceeded_without_error(self):
        limits = {"output_tokens": 128000, "tool_calls": 200}
        self.assertEqual(
            run.budget_exceeded({"output_tokens": float("inf"), "tool_calls": 10}, limits),
            ["output_tokens"],
        )
        self.assertEqual(
            run.budget_exceeded({"output_tokens": 10, "tool_calls": float("inf")}, limits),
            ["tool_calls"],
        )
        self.assertEqual(
            run.budget_exceeded({"output_tokens": float("-inf"), "tool_calls": 10}, limits),
            [],
        )

    def test_ac03_float_at_or_below_limit_is_not_exceeded(self):
        limits = {"output_tokens": 128000, "tool_calls": 200}
        self.assertEqual(
            run.budget_exceeded({"output_tokens": 100.5, "tool_calls": 199.9}, limits),
            [],
        )
        self.assertEqual(
            run.budget_exceeded({"output_tokens": 128000.0, "tool_calls": 200.0}, limits),
            [],
        )

    def test_ac04_nan_bool_and_string_are_ignored(self):
        limits = {"output_tokens": 128000, "tool_calls": 200}
        self.assertEqual(
            run.budget_exceeded({"output_tokens": float("nan"), "tool_calls": float("nan")}, limits),
            [],
        )
        self.assertEqual(
            run.budget_exceeded({"output_tokens": True, "tool_calls": False}, {"output_tokens": 0, "tool_calls": 0}),
            [],
        )
        self.assertEqual(
            run.budget_exceeded({"output_tokens": "500000", "tool_calls": "999"}, limits),
            [],
        )

    def test_ac05_int_over_and_at_limit_behavior_preserved(self):
        limits = {"output_tokens": 128000, "tool_calls": 200}
        self.assertEqual(
            run.budget_exceeded({"output_tokens": 128001, "tool_calls": 200}, limits),
            ["output_tokens"],
        )
        self.assertEqual(
            run.budget_exceeded({"output_tokens": 128000, "tool_calls": 200}, limits),
            [],
        )
        # float に変換できない巨大な int も、例外にせず超過にする。
        self.assertEqual(
            run.budget_exceeded({"output_tokens": 10**400, "tool_calls": 200}, limits),
            ["output_tokens"],
        )


if __name__ == "__main__":
    unittest.main()
