import argparse
import json
import math
import random
import sys

VERSION = "1.0.0"
NOISE_STD_M = 0.01


def _rotation(yaw, pitch, roll):
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    return [
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ]


def generate(seed):
    """Return paired points only; the sampled transform is not written out."""
    rng = random.Random(seed)
    rotation = _rotation(rng.uniform(-math.pi, math.pi),
                         rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))
    translation = [rng.uniform(-2.0, 2.0) for _ in range(3)]
    sensor, base = [], []
    for _ in range(rng.randint(12, 20)):
        point = [rng.uniform(2.0, 8.0), rng.uniform(-4.0, 4.0),
                 rng.uniform(-1.0, 2.0)]
        moved = [sum(r * p for r, p in zip(row, point)) + t
                 for row, t in zip(rotation, translation)]
        sensor.append([round(value, 6) for value in point])
        base.append([round(value + rng.gauss(0.0, NOISE_STD_M), 6)
                     for value in moved])
    return {"sensor_points_m": sensor, "base_points_m": base}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=f"Deterministic synthetic generator, version {VERSION}.")
    parser.add_argument("--seed", type=int, required=True, help="integer seed")
    parser.add_argument("--output", help="write to this file instead of stdout")
    args = parser.parse_args(argv)
    text = json.dumps(generate(args.seed), sort_keys=True, allow_nan=False) + "\n"
    if args.output is None:
        sys.stdout.write(text)
        return
    with open(args.output, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


if __name__ == "__main__":
    main()
