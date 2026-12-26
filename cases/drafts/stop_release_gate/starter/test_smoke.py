"""公開smoke: importとinterface形状のみ。"""
from gate import run

result = run({"hold_ns": 1, "timeout_ns": 10,
              "events": [{"t_ns": 0, "epoch": 0, "kind": "tick"}]})
assert isinstance(result, list) and set(result[0]) == {"t_ns", "epoch", "state"}
