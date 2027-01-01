"""正確性を必須条件とする、CPU・レイテンシ・RSS予算の決定的な採点。

API: evaluate(metrics, budgets)。時間の単位は秒、RSSはKiB。
calibrated_cpu_ratio は cpu_time_s / calibration_time_s。予算には同一入力で
計測した参照実装のCPU時間 / 校正プローブCPU時間に許容倍率を掛けて指定する。
プローブ・候補は同じ環境で個別プロセスとして測り、CPU時間とRSSを収集する。
終了コード: 合格0、不合格1、入力不正2、出力書き込み失敗3（JSONは標準出力へ退避）。
ホスト負荷によるwall時間の変動を直接採点しない。測定の真正性は呼出側の責務。
"""
import argparse
import json
import math
import sys
from pathlib import Path

MEASUREMENTS = frozenset(("cpu_time_s", "calibration_time_s", "p95_s", "p99_s",
                          "max_s", "peak_rss_kib"))
BUDGETS = MEASUREMENTS - {"calibration_time_s"} | {"calibrated_cpu_ratio"}


def _positive(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value) and value > 0
    except (OverflowError, ValueError):
        return False


def evaluate(metrics, budgets):
    """JSON互換の verdict を返す。不正値は採点せず invalid_metric にする。

    上限と同値は合格。未知フィールド・欠損・bool数値・非有限値を拒否する。
    correctness は厳密なboolで必須。correctness=Falseは性能にかかわらず不合格。
    """
    verdict = {"schema_version": 1, "status": "invalid_metric", "metrics": {}, "reasons": []}
    reasons = verdict["reasons"]
    if not isinstance(metrics, dict) or not isinstance(budgets, dict):
        reasons.append("metrics and budgets must be objects")
        return verdict
    if type(metrics.get("correctness")) is not bool:
        reasons.append("correctness must be a boolean")
    if not budgets:
        reasons.append("at least one budget is required")
    for label, data, allowed in (("metrics", metrics, MEASUREMENTS | {"correctness"}),
                                  ("budgets", budgets, BUDGETS)):
        for name, value in data.items():
            if name not in allowed:
                reasons.append(f"{label}: unknown field {name}")
            elif name != "correctness" and not _positive(value):
                verdict["metrics"][name] = {"status": "invalid_metric", "reason":
                                               f"{label}.{name} must be finite and positive"}
                reasons.append(f"{label}.{name} must be finite and positive")
    if reasons:
        return verdict
    values = {name: value for name, value in metrics.items() if name != "correctness"}
    if "calibrated_cpu_ratio" in budgets:
        if "cpu_time_s" not in values or "calibration_time_s" not in values:
            reasons.append("calibrated_cpu_ratio requires CPU and calibration times")
        else:
            ratio = values["cpu_time_s"] / values["calibration_time_s"]
            if not _positive(ratio):
                reasons.append("calibrated_cpu_ratio must be finite and positive")
            else:
                values["calibrated_cpu_ratio"] = ratio
    ordered = [values[name] for name in ("p95_s", "p99_s", "max_s") if name in values]
    if ordered != sorted(ordered):
        reasons.append("latency percentiles must satisfy p95_s <= p99_s <= max_s")
    for name, limit in sorted(budgets.items()):
        if name not in values:
            reasons.append(f"missing measurement: {name}")
            verdict["metrics"][name] = {"status": "invalid_metric", "reason": "missing measurement"}
        else:
            value = values[name]
            passed = value <= limit
            verdict["metrics"][name] = {"status": "pass" if passed else "fail",
                                          "value": value, "limit": limit,
                                          "reason": "within budget" if passed else "budget exceeded"}
    if reasons:
        return verdict
    verdict["metrics"]["correctness"] = {"status": "pass" if metrics["correctness"] else "fail",
                                           "reason": "correctness passed" if metrics["correctness"]
                                           else "correctness gate failed"}
    verdict["status"] = "pass" if all(item["status"] == "pass" for item in verdict["metrics"].values()) else "fail"
    verdict["reasons"] = [f"{name}: {item['reason']}" for name, item in verdict["metrics"].items()
                          if item["status"] != "pass"]
    return verdict


def _unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate JSON field: " + name)
        result[name] = value
    return result


def _reject_constant(value):
    raise ValueError("non-finite JSON constant: " + value)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metrics", required=True, type=Path)
    parser.add_argument("--budgets", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        documents = [json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object,
                                parse_constant=_reject_constant) for path in (args.metrics, args.budgets)]
        result = evaluate(*documents)
    except (OSError, ValueError, RecursionError) as error:
        result = {"schema_version": 1, "status": "invalid_metric", "metrics": {}, "reasons": [str(error)]}
    text = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.out is not None:
        try:
            args.out.write_text(text, encoding="utf-8")
        except OSError as error:
            print(text, end="")
            print("could not write --out: " + str(error), file=sys.stderr)
            return 3
    else:
        print(text, end="")
    return {"pass": 0, "fail": 1, "invalid_metric": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
