"""決定論的な合成練習入力。正解出力は含まない。"""
import argparse
import hashlib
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
    lane = rng.next()%3
    x = 3.0+(rng.next()%10)/10
    return {"lanes": 3, "lane_width": 2.0, "dt": 1.0, "horizon": 5,
            "speed_grid": [0.0, 1.0, 2.0], "s_resolution": 0.5, "s_max": 40, "goal_s": 8.0,
            "a_min": -1.0, "a_max": 1.0, "v_min_lc": 0.5, "cooldown_steps": 1,
            "a_lat_max": 10.0, "target_lane": 1, "ego_radius": 0.25, "margin": 0.05,
            "start": {"s_idx": 0, "lane": 1, "v_idx": 1, "lc_cooldown": 0},
            "obstacles": [{"id": "crossing", "radius": 0.3, "priority": True,
                           "trajectory": [{"t": 0.0, "x": x, "y": lane*2.0},
                                          {"t": 2.0, "x": x, "y": 4.0-lane*2.0},
                                          {"t": 5.0, "x": x+1.0, "y": 4.0-lane*2.0}]}],
            "zones": [{"s_min": x-0.1, "s_max": x+0.1, "headway": 0.2, "obstacle_ids": ["crossing"]}]}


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
