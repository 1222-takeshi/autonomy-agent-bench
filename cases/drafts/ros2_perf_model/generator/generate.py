"""Seeded generator for ros2_perf_model pipeline specs (synthetic).

Usage: python3 -B generator/generate.py --seed N [--output FILE]
Expected metrics are not written here; the grader computes them outside the public repository.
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

    def between(self, lo, hi):
        return lo + self.below(hi - lo + 1)


def _spec(rng, overload):
    sources = [{"topic": "src0", "period_us": rng.between(40, 120)}]
    if rng.below(3) == 0:
        sources.append({"topic": "src1", "period_us": rng.between(60, 200)})
    topics = [s["topic"] for s in sources]
    callbacks = []
    for i in range(rng.between(2, 5)):
        cost = rng.between(5, 60) if not overload else rng.between(25, 110)
        out = f"t{i}" if rng.below(4) else None
        callbacks.append({
            "name": f"cb{i}", "topic": topics[rng.below(len(topics))],
            "depth": rng.between(1, 4), "cost_us": cost, "publishes": out,
        })
        if out:
            topics.append(out)
    return {"duration_us": rng.between(1500, 3000), "sources": sources, "callbacks": callbacks}


def generate(seed):
    rng = Rng(seed)
    return {"generator_version": VERSION, "seed": seed,
            "specs": [_spec(rng, overload=(i % 2 == 1)) for i in range(8)]}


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
