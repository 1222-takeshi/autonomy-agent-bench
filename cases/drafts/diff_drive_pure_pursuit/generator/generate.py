"""Seeded scenario generator for diff_drive_pure_pursuit.

Scenarios are plain JSON-able dicts: poses are [x, y, theta] (m, m, rad), paths
are lists of [x, y] (m). Same seed + same VERSION => byte-identical output.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

VERSION = "1"
EDGE_NAMES = ("reverse_start", "short_path", "duplicate_points", "start_at_goal")


def _smoothstep_path(length: float, amplitude: float, n: int) -> list[list[float]]:
    pts = []
    for i in range(n):
        s = i / (n - 1)
        pts.append([round(length * s, 6), round(amplitude * (3 * s * s - 2 * s ** 3), 6)])
    return pts


def make_scenario(seed: int) -> dict:
    """S-curve with a seeded amplitude, length and off-path start."""
    rng = random.Random(f"ddpp-{VERSION}-{seed}")
    length = round(rng.uniform(10.0, 14.0), 3)
    amplitude = round(rng.choice((-1.0, 1.0)) * rng.uniform(1.0, 2.5), 3)
    path = _smoothstep_path(length, amplitude, 97)
    offset = round(rng.choice((-1.0, 1.0)) * rng.uniform(0.25, 0.55), 3)
    heading = round(rng.uniform(-0.3, 0.3), 3)
    return {"name": f"s_curve_seed_{seed}", "generator_version": VERSION, "seed": seed,
            "path": path, "start": [0.0, offset, heading], "lookahead": 1.0,
            "speed": 1.2, "max_omega": 1.5, "goal_tolerance": 0.35}


def make_edge(name: str, seed: int = 0) -> dict:
    rng = random.Random(f"ddpp-edge-{VERSION}-{name}-{seed}")
    base = {"name": name, "generator_version": VERSION, "seed": seed, "lookahead": 1.0,
            "speed": 1.2, "max_omega": 1.5, "goal_tolerance": 0.35}
    if name == "reverse_start":  # robot faces away from the path direction
        base.update(path=[[round(10.0 * i / 20, 6), 0.0] for i in range(21)],
                    start=[0.0, round(rng.uniform(-0.3, 0.3), 3), round(math.pi - rng.uniform(0.0, 0.4), 3)])
    elif name == "short_path":  # total length shorter than the lookahead
        base.update(path=[[0.0, 0.0], [round(rng.uniform(0.7, 0.9), 3), 0.0]], start=[0.0, 0.0, 0.0])
    elif name == "duplicate_points":  # zero-length segments inside the path
        pts = [[2.0 * i, round(0.3 * i, 3)] for i in range(7)]
        path = []
        for p in pts:
            path += [p, list(p)]
        base.update(path=path, start=[0.0, 0.0, 0.0])
    elif name == "start_at_goal":
        base.update(path=[[0.0, 0.0], [4.0, 0.0]], start=[round(4.0 - rng.uniform(0.0, 0.3), 3), 0.0, 0.0])
    else:
        raise ValueError(name)
    return base


def sample_files() -> dict[str, bytes]:
    """Public practice samples: relative path -> bytes."""
    out = {}
    for seed in (0, 1):
        out[f"practice_seed_{seed}.json"] = (json.dumps(make_scenario(seed), indent=1) + "\n").encode()
    return out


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
    parser.add_argument("--edge", choices=EDGE_NAMES, help="emit a named edge scenario")
    args = parser.parse_args(argv)
    seed = _resolve_seed(parser, args, 0)
    scenario = make_edge(args.edge, seed) if args.edge else make_scenario(seed)
    _write(json.dumps(scenario, indent=1) + "\n", args.output)


if __name__ == "__main__":
    main()
