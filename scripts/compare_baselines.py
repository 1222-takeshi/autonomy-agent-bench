"""採点済みの実行結果から、ローカルでスナップショットを作成・比較する。"""

import argparse
import functools
import hashlib
import itertools
import json
import math
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.report import SCORED_STATUSES, _client_identity, _info_of, load_runs

SCHEMA_VERSION = 1
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
PERMUTATIONS = 9_999
CONDITION_FIELDS = (
    "agent", "model", "response_model", "client", "client_version", "image", "bundle_sha256",
    "grader_tests_sha256", "package", "limits", "scoring_version",
)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def valid_identifier(value):
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def validate_snapshot(data):
    if not isinstance(data, dict) or set(data) != {"schema_version", "comparison_id", "cases"}:
        raise ValueError("expected schema_version, comparison_id and cases")
    if type(data["schema_version"]) not in (int, float) or data["schema_version"] != SCHEMA_VERSION:
        raise ValueError("unsupported schema_version")
    if not valid_identifier(data["comparison_id"]):
        raise ValueError("invalid comparison_id")
    cases = data["cases"]
    if not isinstance(cases, dict) or not cases:
        raise ValueError("cases must be a nonempty object")
    for case, trials in cases.items():
        if not valid_identifier(case):
            raise ValueError("invalid case ID")
        if not isinstance(trials, list) or not trials:
            raise ValueError(f"{case}: expected a nonempty trial array")
        for index, trial in enumerate(trials):
            if (not isinstance(trial, dict) or set(trial) != {"passed", "duration_seconds"}
                    or type(trial["passed"]) is not bool):
                raise ValueError(f"{case} trial {index + 1}: expected passed and duration_seconds")
            duration = trial["duration_seconds"]
            if type(duration) not in (int, float) or not 0 <= duration <= sys.float_info.max:
                raise ValueError(f"{case} trial {index + 1}: invalid duration_seconds")
    return data


def read_snapshot(path, label):
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except (OSError, ValueError, RecursionError):
        raise ValueError(f"{label}: could not read unique-key UTF-8 JSON") from None
    try:
        return validate_snapshot(data)
    except ValueError as exc:
        raise ValueError(f"{label}: {exc}") from None


def read_scoring_version(run_dir, verify):
    # run.json の要約には版がないので、ハッシュで結び付いた verify.json から読む。
    path = run_dir / "verify.json"
    try:
        if path.is_symlink() or not path.is_file():
            raise ValueError
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != verify["record_sha256"]:
            raise ValueError
        # 版の記録がない verify.json は版 1（docs/verify.md）。
        return json.loads(content.decode("utf-8")).get("scoring_version", 1)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise ValueError("a graded run's verify.json is missing or does not match run.json") from None


def response_models(record):
    # 1 試行内で応答モデルが割れると sandbox の欄は null になるため、生成応答の記録も読む。
    responses = _info_of(record, "usage", "egress_responses")
    models = [_info_of(record, "agent", "sandbox", "response_model")]
    if isinstance(responses, list):
        models += [item.get("response_model") for item in responses
                   if isinstance(item, dict) and "kind" not in item]
    return [model for model in models if isinstance(model, str) and model.strip()]


def run_conditions(run_dir, record):
    client, client_version = _client_identity(record)
    conditions = {key: [record.get(key)] for key in
                  ("image", "bundle_sha256", "grader_tests_sha256", "package", "limits")}
    conditions.update({
        "agent": [record["agent"]["name"]],
        "model": [_info_of(record, "agent", "sandbox", "model")
                  or _info_of(record, "agent", "info", "model")],
        "client": [client],
        "client_version": [client_version],
        # 打ち切られた試行には実応答モデルや採点記録がないため、未記録は違いと扱わない。
        "response_model": response_models(record),
        "scoring_version": [],
    })
    if record.get("verify") is not None:
        conditions["scoring_version"] = [read_scoring_version(run_dir, record["verify"])]
    return conditions


def reject_mixed_conditions(cases):
    mixed = []
    for case, runs in sorted(cases.items()):
        fields = [field for field in CONDITION_FIELDS
                  if len({json.dumps(value, sort_keys=True) for run in runs for value in run[field]}) > 1]
        if fields:
            mixed.append(f"{case} ({', '.join(fields)})")
    if mixed:
        raise ValueError("mixed run conditions: " + "; ".join(mixed))


def snapshot_runs(root, comparison_id):
    if not root.is_dir():
        raise ValueError("runs directory does not exist")
    cases = {}
    conditions = {}
    for run in load_runs(root):
        case = run["case_id"]
        record = run["record"]
        if (run["status"] not in SCORED_STATUSES or record.get("case_id") != case
                or record.get("run_id") != run["run_id"]):
            raise ValueError("runs directory contains an unscored, incomplete or mismatched record")
        cases.setdefault(case, []).append({
            "passed": run["status"] == "pass",
            "duration_seconds": record.get("duration_seconds"),
        })
        conditions.setdefault(case, []).append(run_conditions(root / case / run["run_id"], record))
    snapshot = validate_snapshot(
        {"schema_version": SCHEMA_VERSION, "comparison_id": comparison_id, "cases": cases})
    reject_mixed_conditions(conditions)
    return snapshot


def fisher_upper_tail(old_pass, old_size, new_pass, new_size):
    # 帰無仮説の下では、合格の総数を固定した旧試行の合格数は超幾何分布に従う。
    passes = old_pass + new_pass
    weight = math.comb(old_size, old_pass) * math.comb(new_size, new_pass)
    tail = weight
    for old in range(old_pass + 1, min(old_size, passes) + 1):
        new = passes - old
        weight = weight * (old_size - old + 1) * (new + 1) // (old * (new_size - new))
        tail += weight
    return tail / math.comb(old_size + new_size, passes)


def latency_test(old, new):
    # 同値は平均順位とし、順位を 2 倍して置換時の丸め誤差を避ける。
    pooled = sorted([(value, False) for value in old] + [(value, True) for value in new])
    ranks = []
    new_rank_sum = 0
    for _, group in itertools.groupby(pooled, key=lambda item: item[0]):
        labels = [is_new for _, is_new in group]
        rank = 2 * len(ranks) + len(labels) + 1
        ranks.extend([rank] * len(labels))
        new_rank_sum += rank * sum(labels)
    size = min(len(old), len(new))
    pairs = len(old) * len(new)
    probability_slower = (new_rank_sum - len(new) * (len(new) + 1)) / (2 * pairs)
    if ranks[0] == ranks[-1]:
        return 1.0, probability_slower, "exact"

    # 小さい方の群を抽出する。旧群を使う場合は下側確率を符号反転で求める。
    threshold = new_rank_sum
    if len(new) > len(old):
        threshold -= len(ranks) * (len(ranks) + 1)
        ranks = [-rank for rank in ranks]
    allocations = math.comb(len(ranks), size)
    if allocations <= PERMUTATIONS:
        extreme = sum(sum(group) >= threshold for group in itertools.combinations(ranks, size))
        return extreme / allocations, probability_slower, "exact"

    rng = random.Random(0)
    extreme = sum(sum(rng.sample(ranks, size)) >= threshold for _ in range(PERMUTATIONS))
    return (extreme + 1) / (PERMUTATIONS + 1), probability_slower, "monte_carlo"


@functools.lru_cache(maxsize=None)
def min_p_values(old_size, new_size):
    """試行数で決まる、合格率と所要時間の検定が到達できる最小 p 値を返す。"""
    pass_rate = 1 / math.comb(old_size + new_size, new_size)
    # 抽出法の下限は標本数で変わるため、完全に分離した標本を同じ検定にかけて求める。
    return pass_rate, latency_test([0] * old_size, [1] * new_size)[0]


def median_seconds(values):
    values = sorted(values)
    low = values[(len(values) - 1) // 2]
    high = values[len(values) // 2]
    if low == high:
        return low
    return float(low) + (float(high) - float(low)) / 2


def compare(baseline, current, alpha):
    if baseline["comparison_id"] != current["comparison_id"]:
        raise ValueError("comparison_id differs between snapshots")
    if baseline["cases"].keys() != current["cases"].keys():
        raise ValueError("case sets differ between snapshots")
    cases = {}
    tests = []
    for case, old in sorted(baseline["cases"].items()):
        new = current["cases"][case]
        old_pass = sum(trial["passed"] for trial in old)
        new_pass = sum(trial["passed"] for trial in new)
        old_rate = old_pass / len(old)
        new_rate = new_pass / len(new)
        pass_rate = {
            "baseline_passes": old_pass, "current_passes": new_pass,
            "baseline_trials": len(old), "current_trials": len(new),
            "delta_percentage_points": 100 * (new_rate - old_rate),
            "p_value": fisher_upper_tail(old_pass, len(old), new_pass, len(new)),
        }
        old_values = [trial["duration_seconds"] for trial in old]
        new_values = [trial["duration_seconds"] for trial in new]
        p, probability_slower, method = latency_test(old_values, new_values)
        old_median = median_seconds(old_values)
        new_median = median_seconds(new_values)
        latency = {
            "baseline_median_seconds": old_median, "current_median_seconds": new_median,
            "delta_seconds": new_median - old_median, "probability_slower": probability_slower,
            "p_value": p, "permutation_method": method,
        }
        cases[case] = {"pass_rate": pass_rate, "latency": latency}
        pass_floor, latency_floor = min_p_values(len(old), len(new))
        tests.extend([(pass_rate, new_rate < old_rate, pass_floor),
                      (latency, probability_slower > 0.5, latency_floor)])

    # Holm 補正では順位ごとの補正値を累積最大値で単調にする。
    adjusted = 0.0
    for rank, (metric, worse, floor) in enumerate(sorted(tests, key=lambda test: test[0]["p_value"])):
        adjusted = max(adjusted, min(1.0, metric["p_value"] * (len(tests) - rank)))
        metric["adjusted_p_value"] = adjusted
        metric["regression"] = worse and adjusted <= alpha
        # その検定だけが悪化した場合の補正倍率（検定数）でも alpha に届くか。
        metric["detectable"] = floor * len(tests) <= alpha
    return {
        "schema_version": SCHEMA_VERSION, "comparison_id": baseline["comparison_id"],
        "alpha": alpha, "cases": cases, "regression": any(metric["regression"] for metric, _, _ in tests),
        "detectable": all(metric["detectable"] for metric, _, _ in tests),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, nargs="?", help="baseline snapshot JSON")
    parser.add_argument("current", type=Path, nargs="?", help="current snapshot JSON")
    parser.add_argument("--alpha", type=float, help="family-wise significance level (default 0.05)")
    parser.add_argument("--snapshot", type=Path, metavar="RUNS_DIR", help="export a snapshot to stdout")
    parser.add_argument("--comparison-id", help="shared condition identifier for snapshot exports")
    args = parser.parse_args()
    try:
        if args.snapshot is not None:
            if args.baseline or args.current or args.alpha is not None or not args.comparison_id:
                parser.error("--snapshot requires --comparison-id and takes no comparison arguments")
            output = snapshot_runs(args.snapshot, args.comparison_id)
            print(json.dumps(output, indent=2, allow_nan=False))
            return 0
        if args.baseline is None or args.current is None or args.comparison_id is not None:
            parser.error("provide BASELINE and CURRENT or use --snapshot with --comparison-id")
        alpha = 0.05 if args.alpha is None else args.alpha
        if not 0 < alpha < 1:
            parser.error("--alpha must be between 0 and 1 (exclusive)")
        output = compare(read_snapshot(args.baseline, "baseline"), read_snapshot(args.current, "current"), alpha)
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "could not read run records")
    print(json.dumps(output, indent=2, allow_nan=False))
    if not output["detectable"]:
        names = ", ".join(case for case, metrics in output["cases"].items()
                          if not all(metric["detectable"] for metric in metrics.values()))
        print(f"warning: too few trials to detect a regression: {names}", file=sys.stderr)
    if output["regression"]:
        return 1
    return 0 if output["detectable"] else 2


if __name__ == "__main__":
    sys.exit(main())
