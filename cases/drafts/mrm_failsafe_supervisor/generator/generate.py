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
    config = {"start_ns": 0, "initial_speed": 5.0, "channels": [
        {"id": "camera", "timeout_ns": 1000, "weight": 1, "critical": False,
         "last_heartbeat_ns": 0, "degraded": False, "speed_cap": 2.0},
        {"id": "lidar", "timeout_ns": 1000, "weight": 2, "critical": True,
         "last_heartbeat_ns": 0, "degraded": False, "speed_cap": 1.0}],
        "quorum_weight": 2, "fault_confirm_ns": 10, "recover_confirm_ns": 20,
        "emergency_after_ns": 50, "v_stop_eps": 0.01, "stop_hold_ns": 30,
        "nominal_cap": 10.0, "degraded_cap": 4.0, "comfort_cap": 1.0, "emergency_cap": 0.2,
        "clear_token_mode": "sha256", "clear_token": hashlib.sha256(b"practice").hexdigest()}
    channel = "lidar" if rng.next()%2 else "camera"
    offset = rng.next()%5
    events = [{"kind": "fault_report", "t_ns": offset, "channel": channel, "degraded": True},
              {"kind": "heartbeat", "t_ns": offset+5, "channel": "camera"},
              {"kind": "tick", "t_ns": offset+10},
              {"kind": "snapshot_checkpoint", "t_ns": offset+15},
              {"kind": "ego_speed", "t_ns": offset+20, "speed": 0.0},
              {"kind": "tick", "t_ns": offset+50},
              {"kind": "fault_report", "t_ns": offset+51, "channel": channel, "degraded": False},
              {"kind": "tick", "t_ns": offset+71},
              {"kind": "clear_request", "t_ns": offset+72, "token": "practice"}]
    return {"config": config, "events": events}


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
