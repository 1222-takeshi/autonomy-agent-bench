"""Seeded scenario generator for hybrid_astar_parking.

Scenarios are JSON-able dicts: grid rows are indexed from y=0 upward with 0
(free) and 1 (blocked) cells; poses are [x, y, theta] in metres and radians.
Same seed + same VERSION => byte-identical output.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

VERSION = "1"
EDGE_NAMES = ("start_at_goal", "heading_wrap", "blocked_goal", "start_collision",
              "outside_bounds", "no_route", "budget_zero")

CELL_SIZE = 0.5
GOAL_HEADING = round(math.pi / 2.0, 6)
VEHICLE = {
    "vehicle_length_m": 1.6,
    "vehicle_width_m": 0.8,
    "wheelbase_m": 1.2,
    "step_m": 0.5,
    "steering_angles_rad": [-0.5, 0.0, 0.5],
    "goal_tolerance_m": 0.35,
    "goal_heading_tolerance_rad": 0.2,
    "max_expansions": 3000,
}


def make_scenario(seed: int) -> dict:
    """Parking lot split by a seeded wall with a four-row gap."""
    rng = random.Random(f"hap-{VERSION}-{seed}")
    cols, rows = 20, 14
    wall_col = 9 + rng.randint(0, 2)
    gap_start = rng.randint(2, 8)
    grid = [[0] * cols for _ in range(rows)]
    for r in range(rows):
        if not (gap_start <= r < gap_start + 4):
            grid[r][wall_col] = 1
    goal = [8.5, round(5.2 + rng.uniform(0.0, 0.4), 3), GOAL_HEADING]
    scenario = {
        "name": f"parking_seed_{seed}",
        "generator_version": VERSION,
        "seed": seed,
        "grid": grid,
        "cell_size_m": CELL_SIZE,
        "start": [1.0, 1.0, 0.0],
        "goal": goal,
    }
    scenario.update(VEHICLE)
    return scenario


def _edge_scenario(name: str, seed: int, rows: int, cols: int,
                   start: list[float], goal: list[float], grid=None,
                   **overrides) -> dict:
    scenario = {
        "name": name,
        "generator_version": VERSION,
        "seed": seed,
        "grid": grid if grid is not None else [[0] * cols for _ in range(rows)],
        "cell_size_m": CELL_SIZE,
        "start": start,
        "goal": goal,
    }
    scenario.update(VEHICLE)
    scenario.update(overrides)
    return scenario


def make_edge(name: str, seed: int = 0) -> dict:
    rng = random.Random(f"hap-edge-{VERSION}-{name}-{seed}")
    if name == "start_at_goal":  # offset start already inside goal tolerances
        offset = round(rng.uniform(0.0, 0.25), 3)
        return _edge_scenario(name, seed, 10, 12, [3.0 + offset, 3.0, 0.2],
                              [3.0, 3.0, 0.2])
    if name == "heading_wrap":  # headings match across the +/-pi boundary
        return _edge_scenario(name, seed, 10, 12,
                              [3.0, 3.0, round(-math.pi + 0.05, 6)],
                              [3.0, 3.0, round(math.pi - 0.05, 6)])
    # The next three yield a path if the named footprint check is skipped.
    if name == "blocked_goal":  # goal footprint collides; nearby poses are free
        grid = [[0] * 12 for _ in range(10)]
        grid[6][7] = 1
        return _edge_scenario(name, seed, 10, 12, [2.18, 3.0, 0.0],
                              [3.0, 3.0, 0.0], grid=grid)
    if name == "start_collision":  # start is within tolerance but collides
        grid = [[0] * 12 for _ in range(10)]
        grid[6][2] = 1
        return _edge_scenario(name, seed, 10, 12, [2.0, 3.0, 0.0],
                              [2.33, 3.0, 0.0], grid=grid)
    if name == "outside_bounds":  # goal footprint protrudes; nearby poses fit
        return _edge_scenario(name, seed, 8, 10, [3.68, 3.0, 0.0],
                              [4.3, 3.0, 0.0])
    if name == "no_route":
        grid = [[0] * 20 for _ in range(14)]
        for r in range(14):
            grid[r][10] = 1
        return _edge_scenario(name, seed, 14, 20, [1.0, 1.0, 0.0],
                              [8.5, 5.5, GOAL_HEADING], grid=grid)
    if name == "budget_zero":
        return _edge_scenario(name, seed, 10, 12, [1.0, 1.0, 0.0],
                              [4.0, 3.0, 0.0], max_expansions=0)
    raise ValueError(name)


def sample_files() -> dict[str, bytes]:
    """Public practice samples: relative path -> bytes."""
    return {f"practice_seed_{s}.json": (json.dumps(make_scenario(s), indent=1, sort_keys=True) + "\n").encode()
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
    _write(json.dumps(scenario, indent=1, sort_keys=True) + "\n", args.output)


if __name__ == "__main__":
    main()
