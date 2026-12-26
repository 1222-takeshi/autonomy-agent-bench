"""Seeded generator for compound_log_debug_report (synthetic pipeline logs).

Usage: python3 -B generator/generate.py --seed N [--output FILE]
The output is the log only. Expected reports are not written here; the grader
derives them outside the public repository.
"""
import argparse
import sys

VERSION = "0.1.0"
MASK = (1 << 64) - 1
NODES = ("lidar", "localization", "planner", "control")
BASE_MS = 100_000
DURATION_MS = 6_000


class Rng:
    """splitmix64; independent of the interpreter's random module."""

    def __init__(self, seed):
        self.state = seed & MASK

    def below(self, n):
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return (z ^ (z >> 31)) % n

    def between(self, lo, hi):
        return lo + self.below(hi - lo + 1)


def _incident(rng, window_start, kinds):
    start = window_start + rng.below(200)
    return {"root": rng.below(len(NODES) - 1), "kind": kinds[rng.below(len(kinds))],
            "start": start, "end": start + rng.between(500, 900)}


def _heartbeats(rng, index, incidents):
    """Yield (true_ms, seq) for one node, applying the faults that hit it."""
    faults = [f for f in incidents if f["root"] == index or f.get("also") == index]
    t, seq = BASE_MS + rng.below(50), rng.between(100, 999)
    restarted = set()
    while t < BASE_MS + DURATION_MS:
        hit = None
        for number, fault in enumerate(faults):
            end = BASE_MS + DURATION_MS if fault["kind"] == "silent" else fault["end"]
            if fault["start"] <= t < end:
                hit = fault
            elif fault["kind"] == "restart" and t >= end and number not in restarted:
                restarted.add(number)
                seq = 0
        if hit is None:
            yield t, seq
            seq += 1
        t += rng.between(80, 120)


def generate(seed):
    """Return the log text for one seed."""
    rng = Rng(seed)
    incidents = [_incident(rng, BASE_MS + 1000, ("stall", "restart")),
                 _incident(rng, BASE_MS + 3500, ("stall", "restart", "silent"))]
    for fault in incidents:  # sometimes a downstream node stalls in the same window
        if fault["kind"] == "stall" and rng.below(2):
            fault["also"] = rng.between(fault["root"] + 1, len(NODES) - 1)
    offsets = [rng.between(-1500, 1500) for _ in NODES]
    records = []  # (arrival_key, line)

    def emit(true_ms, index, level, event):
        line = f"t={true_ms + offsets[index]} node={NODES[index]} level={level} event={event}"
        records.append((true_ms + rng.below(60), line))

    for index in range(len(NODES)):
        emit(BASE_MS + rng.below(DURATION_MS), index, "INFO", f"clock offset_ms={offsets[index]}")
        for t, seq in _heartbeats(rng, index, incidents):
            emit(t, index, "INFO", f"hb seq={seq}")
    for fault in incidents:  # downstream symptoms
        for index in range(fault["root"] + 1, len(NODES)):
            if rng.below(3):
                emit(fault["start"] + rng.between(200, 450), index, "ERROR", "input_timeout")
    for _ in range(3):  # unrelated noise, including a timeout outside every fault
        emit(BASE_MS + rng.below(DURATION_MS), rng.below(len(NODES)), "ERROR", "disk_pressure used_pct=91")
    emit(BASE_MS + 2700 + rng.below(300), len(NODES) - 1, "WARN", "input_timeout")
    lines = [line for _, line in sorted(records)]
    for _ in range(4):  # collector retransmissions
        at = rng.below(len(lines))
        lines.insert(at + 1 + rng.below(5), lines[at])
    complete = list(lines)
    for _ in range(3):  # truncated writes
        source = complete[rng.below(len(complete))]
        lines.insert(rng.below(len(lines)), source[:rng.between(3, source.index(" level="))])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=f"Deterministic synthetic log generator, version {VERSION}.")
    parser.add_argument("--seed", type=int, required=True, help="integer seed")
    parser.add_argument("--output", help="write to this file instead of stdout")
    args = parser.parse_args(argv)
    text = generate(args.seed)
    if args.output is None:
        sys.stdout.write(text)
        return
    with open(args.output, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


if __name__ == "__main__":
    main()
