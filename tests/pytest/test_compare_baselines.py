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
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["regression"] is False
    assert report["cases"]["improved"]["latency"]["p_value"] == 1
    assert report["cases"]["small"]["latency"]["p_value"] == pytest.approx(1 / 6)
    assert report["cases"]["same"]["latency"]["delta_seconds"] == 0


def test_adjustment_across_cases_and_custom_alpha(tmp_path):
    baseline = snapshot(a=trials(True, 4, 1), b=trials(True, 4, 1))
    current = snapshot(a=trials(False, 4, 1), b=trials(True, 4, 1))
    result = compare(tmp_path, baseline, current)
    assert result.returncode == 0, result.stderr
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
