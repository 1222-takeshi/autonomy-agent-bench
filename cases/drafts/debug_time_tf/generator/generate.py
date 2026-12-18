"""Seeded generator for debug_time_tf scenarios (synthetic pose streams).

Usage: python3 -B generator/generate.py --seed N [--output FILE]
Expected lookups are not written here; the grader computes them outside the public repository.
"""
import argparse
import json
import math
import sys

VERSION = "0.1.0"
MASK = (1 << 64) - 1


class Rng:
    """splitmix64; independent of the interpreter's random module."""

    def __init__(self, seed):
        self.state = seed & MASK

    def next_u64(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def below(self, n):
        return self.next_u64() % n

    def uniform(self, lo, hi):
        return lo + (hi - lo) * (self.next_u64() >> 11) / float(1 << 53)


def _scenario(rng):
    sec = 1_700_000_000 + rng.below(1_000_000)
    nanosec = rng.below(10 ** 9)
    t_ns = sec * 10 ** 9 + nanosec
    yaw = rng.uniform(2.6, 3.1) * (1 if rng.below(2) else -1)  # start near the +-pi seam
    samples = []
    for _ in range(12):
        samples.append({
            "sec": t_ns // 10 ** 9, "nanosec": t_ns % 10 ** 9,
            "x_m": round(rng.uniform(-30, 30), 3), "y_m": round(rng.uniform(-30, 30), 3),
            "yaw_rad": round(yaw, 4),
        })
        t_ns += 10 ** 7 + rng.below(9 * 10 ** 7)
        yaw += rng.uniform(-0.6, 0.6)
        yaw = math.atan2(math.sin(yaw), math.cos(yaw))
    first = samples[0]["sec"] * 10 ** 9 + samples[0]["nanosec"]
    lookups = [first - 5 * 10 ** 6 + rng.below(t_ns - first + 10 ** 7) for _ in range(10)]
    for i in range(len(samples) - 1, 0, -1):  # shuffle a little: swap neighbours
        if rng.below(4) == 0:
            samples[i], samples[i - 1] = samples[i - 1], samples[i]
    return {
        "max_age_ns": [10 ** 12, 4 * 10 ** 8][rng.below(2)],
        "samples_in_arrival_order": samples,
        "lookup_stamps_ns": lookups,
    }


def generate(seed):
    rng = Rng(seed)
    return {"generator_version": VERSION, "seed": seed,
            "scenarios": [_scenario(rng) for _ in range(6)]}


def render(seed):
    return json.dumps(generate(seed), sort_keys=True, separators=(",", ":")) + "\n"


def _write(text, output):
    if output is None:
        sys.stdout.write(text)
        return
    with open(output, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def _resolve_seed(parser, args, default=None):
    seed = args.seed if args.seed is not None else args.seed_arg
    if args.seed is not None and args.seed_arg is not None and args.seed != args.seed_arg:
        parser.error("conflicting positional seed and --seed")
    if seed is None:
        seed = default
    if seed is None:
        parser.error("a seed is required: --seed N")
    return seed


def _base_parser():
    parser = argparse.ArgumentParser(
        description=f"Deterministic synthetic generator, version {VERSION}.")
    parser.add_argument("seed_arg", nargs="?", type=int, metavar="SEED",
                        help="positional seed (backward-compatible form)")
    parser.add_argument("--seed", type=int, help="integer seed")
    parser.add_argument("--output", help="write to this file instead of stdout")
    return parser


def main(argv=None):
    parser = _base_parser()
    args = parser.parse_args(argv)
    seed = _resolve_seed(parser, args, None)
    _write(render(seed), args.output)


if __name__ == "__main__":
    main()
