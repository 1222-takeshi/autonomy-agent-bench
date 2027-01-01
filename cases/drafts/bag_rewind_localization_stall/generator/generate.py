"""Deterministic input-only scenarios for bag_rewind_localization_stall."""
import argparse
import json
import random
import sys
from pathlib import Path
VERSION = '0.1.0'

def generate(seed):
    r = random.Random(seed)
    base = 1000000000 + r.randrange(1000) * 1000000
    return {'schema_version': '1', 'generator_version': VERSION, 'seed': seed, 'observations': [{'stamp_ns': base, 'position_m': 1.0}, {'stamp_ns': base + 10, 'position_m': 1.1}, {'stamp_ns': base - 5, 'position_m': r.choice([0.8, 0.9])}, {'stamp_ns': base + 3, 'position_m': 1.3}], 'tf_watermarks': [base + 2, base + 10], 'worker_threads': 2}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--output')
    a = p.parse_args()
    text = json.dumps(generate(a.seed), sort_keys=True, indent=2) + '\n'
    if a.output:
        Path(a.output).write_text(text, encoding='utf-8', newline='')
    else:
        sys.stdout.write(text)
if __name__ == '__main__':
    main()
