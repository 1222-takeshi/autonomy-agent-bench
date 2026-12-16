import argparse
import json
import random
import sys

VERSION = "1.0.0"


def generate(seed):
    rng = random.Random(seed)
    left_top = rng.uniform(5, 5.8)
    right_bottom = rng.uniform(3.2, 4)
    return {
        "bounds": [0, 0, 12, 9],
        "obstacles": [[3, 0, 4.5, left_top], [7.5, right_bottom, 9, 9]],
        "start": [1, rng.uniform(3.5, 4.5)], "goal": [11, rng.uniform(4.5, 5.5)],
        "step_m": 1.1, "iterations": 1500, "goal_bias": 0.15, "seed": rng.getrandbits(32),
    }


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
    _write(json.dumps(generate(seed), sort_keys=True, allow_nan=False) + "\n", args.output)


if __name__ == "__main__":
    main()
