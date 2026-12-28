import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "compare_baselines.py"


def cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True, text=True, check=False,
    )


def trials(passed, count, duration):
    return [{"passed": passed, "duration_seconds": duration} for _ in range(count)]


def snapshot(**cases):
    return {"schema_version": 1, "comparison_id": "suite-v1", "cases": cases}


def compare(tmp_path, baseline, current, *options):
    paths = [tmp_path / name for name in ("baseline.json", "current.json")]
    for path, data in zip(paths, (baseline, current)):
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return cli(*paths, *options)


@pytest.mark.parametrize("metric", ["pass_rate", "latency"])
def test_significant_regression(tmp_path, metric):
    baseline = snapshot(case=trials(True, 4, 1))
    current = snapshot(case=trials(metric != "pass_rate", 4, 2 if metric == "latency" else 1))
    result = compare(tmp_path, baseline, current)
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    outcomes = report["cases"]["case"]
    assert report["regression"] is True
    assert outcomes[metric]["p_value"] == pytest.approx(1 / 70)
    assert outcomes[metric]["adjusted_p_value"] == pytest.approx(2 / 70)
    assert outcomes[metric]["regression"] is True
    other = "latency" if metric == "pass_rate" else "pass_rate"
    assert outcomes[other]["regression"] is False


def test_improvement_and_small_samples_do_not_trigger(tmp_path):
    baseline = snapshot(
        improved=trials(False, 4, 2),
        small=trials(True, 2, 0),
        same=trials(True, 1, 1.7976931348623157e308) * 2,
    )
    current = snapshot(
        improved=trials(True, 4, 1), small=trials(False, 2, 1), same=baseline["cases"]["same"],
    )
    result = compare(tmp_path, baseline, current)
    assert result.returncode == 2, result.stderr
    report = json.loads(result.stdout)
    assert report["regression"] is False
    assert report["cases"]["improved"]["latency"]["p_value"] == 1
    assert report["cases"]["small"]["latency"]["p_value"] == pytest.approx(1 / 6)
    assert report["cases"]["same"]["latency"]["delta_seconds"] == 0


def test_adjustment_across_cases_and_custom_alpha(tmp_path):
    baseline = snapshot(a=trials(True, 4, 1), b=trials(True, 4, 1))
    current = snapshot(a=trials(False, 4, 1), b=trials(True, 4, 1))
    result = compare(tmp_path, baseline, current)
    assert result.returncode == 2, result.stderr
    assert json.loads(result.stdout)["cases"]["a"]["pass_rate"]["adjusted_p_value"] == pytest.approx(4 / 70)
    assert compare(tmp_path, baseline, current, "--alpha", "0.06").returncode == 1


def test_distinct_integer_durations_keep_distinct_ranks(tmp_path):
    baseline = snapshot(case=trials(True, 4, 2**53))
    current = snapshot(case=trials(True, 4, 2**53 + 1))
    result = compare(tmp_path, baseline, current)
    assert result.returncode == 1, result.stderr
    latency = json.loads(result.stdout)["cases"]["case"]["latency"]
    assert latency["p_value"] == pytest.approx(1 / 70)
    assert latency["delta_seconds"] == 1


def test_permutation_is_deterministic_for_reordered_and_unequal_samples(tmp_path):
    baseline = snapshot(case=trials(True, 19, 0) + trials(True, 1, 1))
    current = snapshot(case=trials(True, 21, 2) + trials(True, 1, 1))
    first = compare(tmp_path, baseline, current)
    baseline["cases"]["case"].reverse()
    current["cases"]["case"].reverse()
    second = compare(tmp_path, baseline, current)
    assert first.returncode == second.returncode == 1, (first.stderr, second.stderr)
    assert first.stdout == second.stdout
    latency = json.loads(first.stdout)["cases"]["case"]["latency"]
    assert latency["p_value"] == 0.0001
    assert latency["delta_seconds"] == 2


@pytest.mark.parametrize("invalid", [
    snapshot(case=[]),
    snapshot(case=trials(1, 1, 1)),
    snapshot(case=trials(True, 1, True)),
    snapshot(case=trials(True, 1, -1)),
    snapshot(case=trials(True, 1, float("nan"))),
    snapshot(case=trials(True, 1, 10**400)),
    snapshot(case=[{"passed": True}]),
    '{"schema_version": 1, "schema_version": 1}',
    '{"schema_version": 1, "comparison_id": "suite-v1", "cases":',
    {**snapshot(case=trials(True, 1, 1)), "schema_version": True},
    {**snapshot(case=trials(True, 1, 1)), "schema_version": 2},
    {**snapshot(case=trials(True, 1, 1)), "comparison_id": "suite-v2"},
    snapshot(other=trials(True, 1, 1)),
])
def test_invalid_or_incomparable_input(tmp_path, invalid):
    result = compare(tmp_path, snapshot(case=trials(True, 1, 1)), invalid)
    assert result.returncode == 2
    assert result.stdout == ""
    assert "error:" in result.stderr


def test_rejects_invalid_alpha_and_missing_file(tmp_path):
    sample = snapshot(case=trials(True, 1, 1))
    alpha = compare(tmp_path, sample, sample, "--alpha", "nan")
    missing = cli(tmp_path / "missing", tmp_path / "current.json")
    assert alpha.returncode == missing.returncode == 2
    assert "error: --alpha" in alpha.stderr
    assert "error: baseline" in missing.stderr


def test_snapshot_from_runner_records(tmp_path):
    for run_id, status, duration in [("sample-1", "pass", 1.25), ("sample-2", "task_fail", 2)]:
        run = tmp_path / "ALG-001" / run_id
        run.mkdir(parents=True)
        record = {
            "schema_version": 1, "status": status, "duration_seconds": duration,
            "case_id": "ALG-001", "run_id": run_id, "agent": {"name": "synthetic"}, "graded": True,
        }
        (run / "run.json").write_text(json.dumps(record), encoding="utf-8")
    result = cli("--snapshot", tmp_path, "--comparison-id", "suite-v1")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == snapshot(
        **{"ALG-001": trials(True, 1, 1.25) + trials(False, 1, 2)},
    )
    (tmp_path / "ALG-001" / "incomplete").mkdir()
    result = cli("--snapshot", tmp_path, "--comparison-id", "suite-v1")
    assert result.returncode == 2
    assert result.stdout == ""


def suite(case_count, passed, count, duration):
    return snapshot(**{f"c{index}": trials(passed, count, duration) for index in range(case_count)})


@pytest.mark.parametrize(("case_count", "count", "status"), [
    (4, 3, 2), (4, 4, 2), (4, 5, 1),
    (1, 3, 2), (1, 4, 1),
    (6, 5, 1), (7, 5, 2), (7, 6, 1),
])
def test_total_failure_is_never_reported_as_no_regression(tmp_path, case_count, count, status):
    result = compare(tmp_path, suite(case_count, True, count, 1), suite(case_count, False, count, 100))
    assert result.returncode == status, result.stdout[:200]
    report = json.loads(result.stdout)
    assert report["detectable"] is (status == 1)
    assert report["regression"] is (status == 1)
    for outcomes in report["cases"].values():
        assert outcomes["pass_rate"]["detectable"] is (status == 1)
        assert outcomes["latency"]["detectable"] is (status == 1)
    assert ("warning:" in result.stderr) is (status == 2)


def test_five_trials_of_an_unchanged_suite_report_no_regression(tmp_path):
    sample = suite(4, True, 5, 1)
    result = compare(tmp_path, sample, sample)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert json.loads(result.stdout)["detectable"] is True


def test_detected_regression_takes_priority_over_an_undetectable_case(tmp_path):
    baseline = snapshot(large=trials(True, 20, 1), small=trials(True, 2, 1))
    current = snapshot(large=trials(False, 20, 1), small=trials(True, 2, 1))
    result = compare(tmp_path, baseline, current)
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    assert report["detectable"] is False
    assert report["cases"]["large"]["pass_rate"]["detectable"] is True
    assert report["cases"]["small"]["pass_rate"]["detectable"] is False
    assert result.stderr.strip().endswith(": small")


@pytest.mark.parametrize(("old_size", "new_size"), [(3, 20), (20, 3)])
def test_detectability_uses_both_sample_sizes(tmp_path, old_size, new_size):
    baseline = snapshot(**{f"c{i}": trials(True, old_size, 1) for i in range(4)})
    current = snapshot(**{f"c{i}": trials(True, new_size, 1) for i in range(4)})
    result = compare(tmp_path, baseline, current)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["detectable"] is True


def test_monte_carlo_detectability_uses_the_reachable_p_value(tmp_path):
    # 11 対 11 は抽出法になり、下限（完全に分離した標本の p 値）が 0.0001 を超える。
    fast = snapshot(case=trials(True, 11, 1))
    slow = snapshot(case=trials(True, 11, 2))
    separated = json.loads(compare(tmp_path, fast, slow).stdout)["cases"]["case"]["latency"]
    assert separated["permutation_method"] == "monte_carlo"
    assert separated["p_value"] > 0.0001
    floor = 2 * separated["p_value"]
    for alpha, expected in ((floor, True), (floor * 0.999, False)):
        result = compare(tmp_path, fast, fast, "--alpha", repr(alpha))
        latency = json.loads(result.stdout)["cases"]["case"]["latency"]
        assert latency["detectable"] is expected, alpha
