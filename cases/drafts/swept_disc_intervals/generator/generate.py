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
        base = 1700000000000000000 + rng.take(1000)
        height = rng.take(5)-2
        scenarios.append({"a": [[base, -5, height], [base+10**9, 5, height], [base+2*10**9, -5, height]],
                          "b": [[base, 0, 0], [base+500000000, 0, 0], [base+2*10**9, 0, 0]],
                          "radius_a_m": 1, "radius_b_m": rng.take(5)/4})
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
