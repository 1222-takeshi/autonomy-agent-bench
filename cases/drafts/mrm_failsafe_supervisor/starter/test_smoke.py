"""公開smokeはimportと戻り値の形だけを確認する。"""
import hashlib
from watchdog import evaluate
from latch import advance, speed_cap
from supervisor import run


def main():
    cfg = {"start_ns": 0, "initial_speed": 2.0, "channels": [
        {"id": "lidar", "timeout_ns": 100, "weight": 1, "critical": True,
         "last_heartbeat_ns": 0, "degraded": False, "speed_cap": 1.0}],
        "quorum_weight": 1, "fault_confirm_ns": 0, "recover_confirm_ns": 10,
        "emergency_after_ns": 100, "v_stop_eps": 0.01, "stop_hold_ns": 20,
        "nominal_cap": 5.0, "degraded_cap": 3.0, "comfort_cap": 1.0, "emergency_cap": 0.2,
        "clear_token_mode": "sha256", "clear_token": hashlib.sha256(b"practice").hexdigest()}
    channels, active, level = evaluate(cfg, {}, 0, 0)
    assert isinstance(channels, dict) and isinstance(active, list) and isinstance(level, str)
    mem, accepted = advance(cfg, {"state": "NOMINAL", "critical": [], "mrm_since_ns": None,
                                 "stop_since_ns": None, "consumed_tokens": []}, channels, active, level, 0, 2.0)
    assert isinstance(mem, dict) and type(accepted) is bool
    assert isinstance(speed_cap(cfg, mem, active), (int, float))
    out = run({"config": cfg, "events": [{"kind": "tick", "t_ns": 0}]})
    assert isinstance(out["trace"], list) and isinstance(out["snapshot"], dict)


if __name__ == "__main__":
    main()
