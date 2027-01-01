"""決定的な合成入力。期待出力を含まない。"""
import argparse
import json
from pathlib import Path

VERSION = "1.0.0"


class Rng:
    """32bit LCG。seedは下位32bitで初期化する。"""

    def __init__(self, seed):
        self.state = seed & 0xffffffff

    def take(self, n):
        self.state = (1664525 * self.state + 1013904223) & 0xffffffff
        return self.state % n


def generate(seed):
    rng = Rng(seed)
    scenarios = []
    for _ in range(6):
        base = 1700000000000000000 + rng.take(100)
        records = [{"t_ns": base + i*10**8, "seq": 0, "x_m": i + rng.take(5)/4}
                   for i in range(1, 10)]
        records[3], records[4] = records[4], records[3]
        records.insert(6, dict(records[2], seq=1, x_m=-2))
        scenarios.append({"initial": {"t_ns": base, "x_m": 0, "v_mps": 1},
                          "lag_ns": 400000000, "alpha": 0.5, "beta": 0.25,
                          "measurements": records})
    return scenarios


def render(seed):
    return json.dumps({"generator_version": VERSION, "seed": seed,
                       "scenarios": generate(seed)}, sort_keys=True,
                      separators=(",", ":"), allow_nan=False) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = render(args.seed)
    if args.output is None:
        print(output, end="")
    else:
        args.output.write_bytes(output.encode("utf-8"))
