"""合成スナップショットで比較 CLI の実時間を測る。"""

import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "compare_baselines.py"
CASES = ("stable", "pass-rate", "latency", "both")


def snapshot(count, normal_passes, reduced_passes, current):
    cases = {}
    for case in CASES:
        pass_count = reduced_passes if current and case in ("pass-rate", "both") else normal_passes
        latency_delta = int(current and case in ("latency", "both"))
        cases[case] = [
            {"passed": i < pass_count, "duration_seconds": 1 + latency_delta + (i % 8) / 8}
            for i in range(count)
        ]
    return {"schema_version": 1, "comparison_id": "synthetic-v1", "cases": cases}


def main():
    for count, normal_passes, reduced_passes, expected_status in ((4, 4, 0, 0), (200, 160, 90, 1)):
        with tempfile.TemporaryDirectory() as directory:
            old = Path(directory) / "baseline.json"
            new = Path(directory) / "current.json"
            old.write_text(json.dumps(snapshot(count, normal_passes, reduced_passes, False)), encoding="utf-8")
            new.write_text(json.dumps(snapshot(count, normal_passes, reduced_passes, True)), encoding="utf-8")
            cmd = [sys.executable, str(SCRIPT), str(old), str(new)]
            elapsed = []
            for _ in range(5):
                start = time.perf_counter_ns()
                result = subprocess.run(cmd, capture_output=True, text=True, check=False)
                elapsed.append((time.perf_counter_ns() - start) / 1e6)
                if result.returncode != expected_status:
                    raise RuntimeError(f"expected exit {expected_status}, got {result.returncode}")
        total = 2 * len(CASES) * count
        print(f"trials_per_case_per_snapshot={count}, total_trials={total}, exit={result.returncode}")
        print("wall_ms =", [round(value, 3) for value in elapsed])
        print(f"median_ms={statistics.median(elapsed):.3f}")
        print(result.stdout.strip())


if __name__ == "__main__":
    main()
