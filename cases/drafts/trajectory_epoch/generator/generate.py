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
    out = []
    for _ in range(6):
        sec = 1700000000 + rng.take(100)
        ns = rng.take(1000)
        points = [{"time_from_start": {"sec": 0, "nanosec": i*100 + 1},
                   "pose": [i, rng.take(9)-4, (3 if i % 2 == 0 else -3)],
                   "speed_mps": rng.take(7)-4} for i in range(4)]
        out.append({"packet": {"version": 2, "header": {"sec": sec, "nanosec": ns,
                    "frame_id": "odom"}, "map_from_odom": [2, -3, 1.5], "points": points},
                    "query_ns": sec*10**9 + ns + 151, "ego": [0, 0, 0.5],
                    "wheelbase_m": 2.7, "max_steer_rad": 0.6})
    return out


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
