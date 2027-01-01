"""合成弧長経路と線分障害物の決定的生成。期待出力を含まない。"""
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
    return {"initial_pose": [0.0, 0.0, 0.0], "initial_trailer_heading_rad": 0.0,
            "vehicle": {"d_hitch_m": 0.4, "L_trailer_m": 2.8, "tractor_length_m": 2.2,
                        "trailer_length_m": 2.6, "r_tractor_m": 0.7, "r_trailer_m": 0.8,
                        "max_articulation_rad": 1.1},
            "path": [{"ds_m": 0.5+(rng.next()%100)/100,
                      "kappa": ((rng.next()%61)-30)/100,
                      "v_max_mps": 1+(rng.next()%30)/10} for _ in range(12)],
            "rk4_substeps": 4, "min_clearance_m": 0.1,
            "obstacles": [[[2.0, 3.0], [7.0, 3.0]], [[-4.0, -2.0], [6.0, -2.0]],
                          [[9.0, -1.0], [9.0, 5.0]]],
            "limits": {"a_lat_max": 1.5, "a_max": 1.0, "d_max": 1.5, "j_max": 1.2,
                       "eps": 1e-9, "v_start": 0.0, "v_end": 0.0}}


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
