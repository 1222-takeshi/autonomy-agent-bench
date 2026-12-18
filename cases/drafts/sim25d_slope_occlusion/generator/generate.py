"""Seeded generator for sim25d_slope_occlusion scenes (synthetic terrain).

Usage: python3 -B generator/generate.py --seed N [--output FILE]
Ground truth is not written here; the grader computes it outside the public repository.
"""
import argparse
import json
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

    def pick(self, items):
        return items[self.below(len(items))]


def _terrain(rng, rows, cols):
    """Coarse random relief, bilinear upsampled, snapped to 0.25 m, plus walls."""
    gr, gc = 4, 4
    coarse = [[rng.below(49) / 4.0 for _ in range(gc + 1)] for _ in range(gr + 1)]
    grid = []
    for r in range(rows):
        fr = r * gr / max(rows - 1, 1)
        r0 = min(int(fr), gr - 1)
        tr = fr - r0
        row = []
        for c in range(cols):
            fc = c * gc / max(cols - 1, 1)
            c0 = min(int(fc), gc - 1)
            tc = fc - c0
            top = coarse[r0][c0] * (1 - tc) + coarse[r0][c0 + 1] * tc
            bot = coarse[r0 + 1][c0] * (1 - tc) + coarse[r0 + 1][c0 + 1] * tc
            row.append(round((top * (1 - tr) + bot * tr) * 4) / 4.0)
        grid.append(row)
    for _ in range(3):  # thin walls to guarantee occluders
        r, c = rng.below(rows), rng.below(cols)
        length, height = 2 + rng.below(5), 4 + rng.below(9)
        horizontal = rng.below(2) == 0
        for i in range(length):
            rr, cc = (r, c + i) if horizontal else (r + i, c)
            if rr < rows and cc < cols:
                grid[rr][cc] = float(height)
    return grid


def generate(seed):
    rng = Rng(seed)
    rows, cols = 12 + rng.below(21), 12 + rng.below(21)
    cell = rng.pick([0.5, 1.0, 2.0])
    queries = []
    for _ in range(6):
        queries.append({
            "observer_rc": [rng.below(rows), rng.below(cols)],
            "observer_height_m": rng.pick([0.0, 1.5, 1.75, 2.0]),
            "target_height_m": rng.pick([0.0, 0.5, 1.0]),
            "max_range_m": rng.pick([6.0, 10.0, 20.0, 40.0]),
        })
    return {
        "generator_version": VERSION,
        "seed": seed,
        "cell_size_m": cell,
        "heights_m": _terrain(rng, rows, cols),
        "queries": queries,
    }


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
