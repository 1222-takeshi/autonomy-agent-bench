"""Seeded scenario generator for stanley_control.

Scenarios are JSON-able dicts: the start pose is [x, y, theta] of the rear axle
(m, m, rad) and the path is a list of [x, y] (m). Same seed + same VERSION =>
byte-identical output.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

VERSION = "1"
EDGE_NAMES = ("heading_error", "short_path", "duplicate_points", "start_at_goal")
PARAMS = {"wheelbase": 2.6, "gain": 1.0, "softening": 0.5, "speed": 2.0,
          "max_steer": 0.55, "goal_tolerance": 0.35}


def _s_curve(length: float, amplitude: float, n: int = 61) -> list[list[float]]:
    return [[round(length * s, 6), round(amplitude * s * s * (3 - 2 * s), 6)]
            for s in (i / (n - 1) for i in range(n))]


def make_scenario(seed: int) -> dict:
    """S-curve with a seeded length and amplitude and an off-path start."""
    rng = random.Random(f"stanley-{VERSION}-{seed}")
    length = round(rng.uniform(25.0, 35.0), 3)
    amplitude = round(rng.choice((-1.0, 1.0)) * rng.uniform(2.0, 4.0), 3)
    offset = round(rng.choice((-1.0, 1.0)) * rng.uniform(0.4, 0.8), 3)
    heading = round(rng.uniform(-0.2, 0.2), 3)
    return {"name": f"s_curve_seed_{seed}", "generator_version": VERSION, "seed": seed,
            "params": dict(PARAMS), "path": _s_curve(length, amplitude),
            "start": [0.0, offset, heading]}


def make_edge(name: str, seed: int = 0) -> dict:
    rng = random.Random(f"stanley-edge-{VERSION}-{name}-{seed}")
    scenario = {"name": name, "generator_version": VERSION, "seed": seed,
                "params": dict(PARAMS), "start": [0.0, 0.0, 0.0]}
    if name == "heading_error":  # strongly misaligned with a straight path
        heading = round(rng.choice((-1.0, 1.0)) * rng.uniform(0.9, 1.3), 3)
        scenario.update(path=[[0.0, 0.0], [30.0, 0.0]], start=[0.0, 0.0, heading])
    elif name == "short_path":  # total length shorter than the wheelbase
        scenario.update(path=[[0.0, 0.0], [round(rng.uniform(1.2, 2.0), 3), 0.0]])
    elif name == "duplicate_points":  # zero-length segments inside the path
        scenario.update(path=[[float(2 * i), round(0.15 * i, 3)] for i in range(9) for _ in (0, 1)])
    elif name == "start_at_goal":
        x = round(8.0 - rng.uniform(0.0, 0.3), 3)
        scenario.update(path=[[0.0, 0.0], [8.0, 0.0]], start=[x, 0.0, 0.0])
    else:
        raise ValueError(name)
    return scenario


def render(scenario: dict) -> str:
    if not all(math.isfinite(v) for point in scenario["path"] for v in point):
        raise ValueError("non-finite path")
    return json.dumps(scenario, separators=(",", ":")) + "\n"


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
