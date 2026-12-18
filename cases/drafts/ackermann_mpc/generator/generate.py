"""Seeded scenario generator for ackermann_mpc.

Scenarios are JSON-able dicts: poses [x, y, theta] (m, m, rad), path [[x, y]...]
(m), obstacles [[x, y, radius]...] (m). Same seed + VERSION => identical output.
"""
from __future__ import annotations

import argparse
import json
import random
import sys

VERSION = "1"
EDGE_NAMES = ("start_offset", "start_at_goal", "near_path_obstacle", "tight_slalom")
VEHICLE = {"wheelbase": 2.6, "dt": 0.05, "horizon": 16, "max_speed": 3.0, "max_steer": 0.55,
           "max_steer_rate": 1.2, "goal_tolerance": 0.35, "robot_radius": 0.35}


def _line(length: float, n: int) -> list[list[float]]:
    return [[round(length * i / (n - 1), 6), 0.0] for i in range(n)]


def make_scenario(seed: int) -> dict:
    """Two-obstacle slalom along a straight reference path."""
    rng = random.Random(f"mpc-{VERSION}-{seed}")
    side = rng.choice((-1.0, 1.0))
    obstacles = [
        [round(rng.uniform(4.5, 5.5), 3), round(side * rng.uniform(0.45, 0.70), 3), round(rng.uniform(0.35, 0.50), 3)],
        [round(rng.uniform(9.5, 10.5), 3), round(-side * rng.uniform(0.45, 0.70), 3), round(rng.uniform(0.35, 0.50), 3)],
    ]
    return {"name": f"slalom_seed_{seed}", "generator_version": VERSION, "seed": seed,
            "vehicle": dict(VEHICLE), "path": _line(16.0, 41), "obstacles": obstacles,
            "start": [0.0, 0.0, 0.0]}


def make_edge(name: str, seed: int = 0) -> dict:
    rng = random.Random(f"mpc-edge-{VERSION}-{name}-{seed}")
    scn = {"name": name, "generator_version": VERSION, "seed": seed, "vehicle": dict(VEHICLE),
           "path": _line(14.0, 36), "obstacles": [], "start": [0.0, 0.0, 0.0]}
    if name == "start_offset":  # off the path and misaligned
        scn["start"] = [0.0, round(rng.choice((-1, 1)) * rng.uniform(0.6, 0.9), 3), round(rng.uniform(-0.3, 0.3), 3)]
    elif name == "start_at_goal":
        scn["start"] = [round(14.0 - rng.uniform(0.0, 0.25), 3), 0.0, 0.0]
    elif name == "near_path_obstacle":  # obstacle partly blocking the path
        scn["obstacles"] = [[round(rng.uniform(6.0, 7.0), 3),
                             round(rng.choice((-1, 1)) * rng.uniform(0.25, 0.40), 3), 0.45]]
    elif name == "tight_slalom":
        side = rng.choice((-1.0, 1.0))
        scn["obstacles"] = [[4.0, side * 0.55, 0.45], [7.5, -side * 0.55, 0.45], [11.0, side * 0.55, 0.45]]
    else:
        raise ValueError(name)
    return scn


def sample_files() -> dict[str, bytes]:
    return {f"practice_seed_{s}.json": (json.dumps(make_scenario(s), indent=1) + "\n").encode()
            for s in (0, 1)}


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
