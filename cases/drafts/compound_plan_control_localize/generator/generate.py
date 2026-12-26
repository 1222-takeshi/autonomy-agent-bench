"""Seeded scenario generator for compound_plan_control_localize.

A scenario holds the navigator `config` and the `seed` that drives the simulator
disturbances. Same seed + same VERSION => byte-identical output.
"""
from __future__ import annotations

import argparse
import json
import random
import sys

VERSION = "1"
EDGE_NAMES = ("start_at_goal", "unreachable_goal", "sparse_landmarks", "narrow_gap")


def _walls(rng: random.Random, gap: float) -> list[list[float]]:
    """Two walls with gaps on opposite sides, so the straight line is blocked."""
    obstacles = []
    first_low = rng.random() < 0.5
    for x, low in ((6.5, first_low), (13.0, not first_low)):
        x0 = round(x + rng.uniform(-0.5, 0.5), 3)
        bottom = round(rng.uniform(0.6, 1.2) if low else rng.uniform(10.8 - gap, 11.4 - gap), 3)
        for y0, y1 in ((0.0, bottom), (round(bottom + gap, 3), 12.0)):
            obstacles.append([x0, y0, round(x0 + 0.5, 3), y1])
    return obstacles


def _landmarks(rng: random.Random, xs: tuple) -> list[list[float]]:
    return [[round(x + rng.uniform(-0.4, 0.4), 3), y] for y in (0.3, 11.7) for x in xs]


def make_scenario(seed: int) -> dict:
    rng = random.Random(f"compound-{VERSION}-{seed}")
    config = {
        "bounds": [0.0, 0.0, 20.0, 12.0],
        "obstacles": _walls(rng, round(rng.uniform(2.0, 2.6), 3)),
        "landmarks": _landmarks(rng, (1.0, 5.0, 10.0, 15.0, 19.0)),
        "start_pose": [1.5, round(rng.uniform(4.5, 7.5), 3), round(rng.uniform(-0.3, 0.3), 3)],
        "goal": [18.5, round(rng.uniform(4.5, 7.5), 3)],
        "goal_tolerance": 0.4, "robot_radius": 0.3, "sensor_range": 8.0,
        "dt": 0.1, "max_steps": 800,
    }
    return {"name": f"slalom_seed_{seed}", "generator_version": VERSION, "seed": seed,
            "config": config}


def make_edge(name: str, seed: int = 0) -> dict:
    if name not in EDGE_NAMES:
        raise ValueError(name)
    scenario = make_scenario(seed)
    scenario["name"] = name
    config = scenario["config"]
    rng = random.Random(f"compound-edge-{VERSION}-{name}-{seed}")
    if name == "start_at_goal":
        config["goal"] = [config["start_pose"][0] + 0.2, config["start_pose"][1]]
    elif name == "unreachable_goal":  # one wall spanning the whole map
        config["obstacles"] = [[9.0, 0.0, 9.5, 12.0]]
    elif name == "sparse_landmarks":
        config["landmarks"] = _landmarks(rng, (4.0, 16.0))
    else:  # narrow_gap: 0.6 m robot through a 1.2 m opening
        config["obstacles"] = _walls(rng, 1.2)
    return scenario


def render(scenario: dict) -> str:
    return json.dumps(scenario, separators=(",", ":"), allow_nan=False) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=f"Deterministic synthetic generator, version {VERSION}.")
    parser.add_argument("--seed", type=int, required=True, help="integer seed")
    parser.add_argument("--edge", choices=EDGE_NAMES, help="emit a named edge scenario")
    parser.add_argument("--output", help="write to this file instead of stdout")
    args = parser.parse_args(argv)
    text = render(make_edge(args.edge, args.seed) if args.edge else make_scenario(args.seed))
    if args.output is None:
        sys.stdout.write(text)
        return
    with open(args.output, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


if __name__ == "__main__":
    main()
