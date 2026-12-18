import argparse
import json
import random
import sys

VERSION = "1.0.0"


def generate(seed):
    rng = random.Random(seed)
    return {
        "state": [rng.uniform(0.25, 0.65), rng.uniform(0.05, 0.15)],
        "speed_mps": 1.0, "wheelbase_m": rng.uniform(1.4, 2.4),
        "dt_s": 0.2, "horizon_steps": rng.randint(5, 8),
        "q": [3, 1], "q_final": [6, 2], "r": 0.8, "max_steer_rad": 0.7,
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
