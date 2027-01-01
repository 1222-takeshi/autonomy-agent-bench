"""公開smoke: importとinterface形状のみ。"""
from pipeline import run

data = {"packet": {"version": 1, "base_ns": 0,
        "points": [{"dt_ns": 0, "x_m": 1, "y_m": 0, "yaw_rad": 0, "v_mps": 1}]},
        "query_ns": 0, "ego": [0, 0, 0], "wheelbase_m": 2, "max_steer_rad": 0.5}
result = run(data)
assert set(result) == {"target", "command"}
assert len(result["target"]) == 4 and len(result["command"]) == 2
