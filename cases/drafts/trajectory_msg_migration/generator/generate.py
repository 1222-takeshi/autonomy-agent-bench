"""Deterministic public trajectory inputs; version 0.1.0."""
import argparse
import json
import random
import sys
from pathlib import Path
VERSION = '0.1.0'

def generate(seed):
    r = random.Random(seed)
    points = []
    for i in range(7):
        points.append({'x': round(i * 1.25, 6), 'y': round(r.uniform(-0.5, 0.5), 6), 'yaw': round(0.2 * i - 3.0, 6), 'velocity_mps': round((-1 if i == 4 else 1) * r.uniform(0.3, 2.0), 6), 'time_from_start_ns': i * 250000000, 'is_stop_point': i == 6})
    return {'generator_version': VERSION, 'seed': seed, 'frame_id': 'map', 'epoch_ns': 1700000000123456789 + seed, 'sample_step_ns': 125000000, 'points': points}

def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--output')
    a = p.parse_args(argv)
    text = json.dumps(generate(a.seed), sort_keys=True, indent=2) + '\n'
    if a.output:
        Path(a.output).write_text(text, encoding='utf-8', newline='')
    else:
        sys.stdout.write(text)
if __name__ == '__main__':
    main()
