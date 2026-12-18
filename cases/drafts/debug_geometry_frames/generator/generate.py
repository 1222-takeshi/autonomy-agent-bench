"""Seeded generator for debug_geometry_frames scenes (synthetic poses/points).

Usage: python3 -B generator/generate.py --seed N [--output FILE]
Expected outputs are not written here; the grader computes them outside the public repository.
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


def _pose(rng, span_m, tilt_rad):
    return {
        "x": round(rng.uniform(-span_m, span_m), 3),
        "y": round(rng.uniform(-span_m, span_m), 3),
        "z": round(rng.uniform(-span_m, span_m), 3),
        "yaw": round(rng.uniform(-math.pi, math.pi), 4),
        "pitch": round(rng.uniform(-tilt_rad, tilt_rad), 4),
        "roll": round(rng.uniform(-tilt_rad, tilt_rad), 4),
    }


def generate(seed):
    rng = Rng(seed)
    scenes = []
    for _ in range(8):
        scenes.append({
            "body_in_world": _pose(rng, 50.0, 0.5),
            "sensor_in_body": _pose(rng, 2.0, 0.4),
            "points_sensor_m": [[round(rng.uniform(-20, 20), 3) for _ in range(3)]
                                for _ in range(4)],
        })
    return {"generator_version": VERSION, "seed": seed, "scenes": scenes}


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
