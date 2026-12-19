"""event traceとsnapshotの形のみのひな形。"""
from watchdog import evaluate
from latch import advance, speed_cap


def run(data):
    """入力logのtraceと再開可能snapshotを返す。"""
    cfg = data["config"]
    channels, active, level = evaluate(cfg, {}, cfg["start_ns"], cfg["start_ns"])
    memory, _ = advance(cfg, {"state": "NOMINAL"}, channels, active, level, cfg["start_ns"], cfg["initial_speed"])
    speed_cap(cfg, memory, active)
    return {"trace": [], "snapshot": {"version": 1, "last_t_ns": cfg["start_ns"], "latch": memory}}
