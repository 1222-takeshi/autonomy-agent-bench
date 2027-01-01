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
        stop = 3 + rng.take(7)
        events = [{"t_ns": t, "epoch": e, "kind": k} for t, e, k in
                  [(0, 1, "route"), (1, 1, "clear"), (stop, 1, "stopped"),
                   (2, 1, "request"), (stop+4, 1, "tick"), (20, 2, "route"),
                   (21, 1, "clear"), (22, 2, "stopped"), (23, 2, "request"),
                   (24, 2, "clear"), (29, 2, "tick")]]
        scenarios.append({"hold_ns": 5, "timeout_ns": 100, "events": events})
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
