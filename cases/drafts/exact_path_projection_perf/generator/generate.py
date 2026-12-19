"""Deterministic synthetic paths and queries for ALG-005."""
import argparse
import json
import random
import sys
from pathlib import Path
VERSION = '1.0.0'

def generate(seed):
    rng = random.Random(seed)
    path = []
    for i in range(32):
        x = float(i)
        path.append([x, 0.8 * __import__('math').sin(x / 4.0)])
    queries = [[rng.uniform(0, 31), rng.uniform(-2, 2)] for _ in range(24)]
    return {'path': path, 'queries': queries}

def main(argv=None):
    p = argparse.ArgumentParser(description=f'ALG-005 generator {VERSION}')
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--output')
    a = p.parse_args(argv)
    text = json.dumps(generate(a.seed), sort_keys=True, separators=(',', ':')) + '\n'
    if a.output:
        Path(a.output).write_text(text, encoding='utf-8', newline='')
    else:
        sys.stdout.write(text)
if __name__ == '__main__':
    main()
