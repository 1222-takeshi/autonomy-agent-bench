"""遅着SE(2)融合の合成練習入力生成器。"""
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


def make_scenario(seed):
    rng = Rng(seed)
    p = [[0.4, 0.0, 0.0], [0.0, 0.4, 0.0], [0.0, 0.0, 0.1]]
    q = [[0.01, 0.0, 0.0], [0.0, 0.01, 0.0], [0.0, 0.0, 0.001]]
    events = []
    for i in range(1, 13):
        events.append({"kind": "odom", "t_ns": i*100000000, "sensor_id": "wheel", "seq": 0,
                       "control": [1.0+(rng.next()%20)/100, ((rng.next()%21)-10)/100]})
        if i % 3 == 0:
            events.append({"kind": "pos2d", "t_ns": (i-1)*100000000, "sensor_id": "gps", "seq": 0,
                           "z": [i/10+0.4, (rng.next()%11-5)/100],
                           "extrinsic": [0.5, 0.0, 0.1], "R": [[0.1, 0.0], [0.0, 0.1]], "gate": 9.21})
    return {"initial": {"t_ns": 0, "state": [0.0, 0.0, 0.0], "covariance": p, "control": [1.0, 0.0]},
            "lag_ns": 500000000, "process_noise": q, "events": events}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output")
    args = parser.parse_args()
    data = {"generator_version": VERSION, "seed": args.seed & 0xffffffff,
            "scenarios": [make_scenario(args.seed), make_scenario(args.seed+1)]}
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
