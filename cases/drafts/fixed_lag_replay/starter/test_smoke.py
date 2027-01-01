"""公開smoke: importとinterface形状のみ。"""
from tracker import run

result = run({"initial": {"t_ns": 0, "x_m": 0, "v_mps": 0}, "lag_ns": 1,
              "alpha": 0.5, "beta": 0.25, "measurements": [{"t_ns": 1, "seq": 0, "x_m": 0}]})
assert isinstance(result, list) and set(result[0]) == {"t_ns", "x_m", "v_mps", "retained_ns"}
