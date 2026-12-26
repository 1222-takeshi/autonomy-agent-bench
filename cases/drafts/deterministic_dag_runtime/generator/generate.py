"""合成有限 DAG ワークロードの決定的生成。期待出力を含まない。"""
import argparse
import json
import sys

VERSION = "1.0.0"


class Rng:
    def __init__(self, seed):
        self.state = seed & 0xffffffff

    def next(self):
        self.state = (1664525*self.state + 1013904223) & 0xffffffff
        return self.state


def _one_scenario(rng):
    topics = [{"id": t, "capacity": 2+rng.next()%3,
               "overflow_policy": ["drop_oldest", "drop_newest"][rng.next()%2]}
              for t in ("a", "b")]
    nodes = [{"id": n, "base_priority": priority, "execution_cost_ns": 2+rng.next()%7,
              "deadline_ns": 8, "inputs": inputs, "sync_mode": mode, "sync_slop_ns": 2,
              "barrier_start_ns": 0, "barrier_step_ns": 1}
             for n, priority, inputs, mode in [("source", 1, ["a"], "watermark"),
                ("join", 9, ["a", "b"], "window"), ("clock", 4, [], "watermark")]]
    publishers = [{"id": "p"+str(i), "topic": ["a", "b"][i%2], "arrival_ns": i*2,
                   "t_ns": (i//2)*4, "actions": ([{"kind": "resubscribe", "node_id": "join"}]
                                                          if i == 8 else [])}
                  for i in range(24)]
    return {"topics": topics, "nodes": nodes, "edges": [["source", "join"]],
            "publishers": publishers,
            "timers": [{"node_id": "clock", "start_ns": 0, "period_ns": 11, "count": 5}]}


def generate(seed):
    rng = Rng(seed)
    return [_one_scenario(rng) for _ in range(4)]


def render(seed):
    return json.dumps({"generator_version": VERSION, "seed": seed,
                       "scenarios": generate(seed)}, sort_keys=True,
                      separators=(",", ":"), allow_nan=False) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--output")
    args = parser.parse_args()
    text = render(args.seed)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
